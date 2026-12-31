from __future__ import annotations

import json
from datetime import datetime, timedelta
import asyncio
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.triggers.date import DateTrigger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.time import ensure_utc, next_occurrence, utcnow
from app.models.entities import JobExecution, NotificationDelivery, Reminder
from app.notifications.delivery import create_notification, process_due_deliveries
from app.services.audit import audit

scheduler = AsyncIOScheduler(timezone="UTC")
_configured = False
_loop = None


def configure_scheduler() -> None:
    global _configured, scheduler, _loop
    current_loop = asyncio.get_running_loop()
    if _configured and _loop is current_loop:
        return
    if scheduler.running:
        try:
            scheduler.shutdown(wait=False)
        except Exception:
            pass
    scheduler = AsyncIOScheduler(timezone="UTC")
    scheduler.add_jobstore(SQLAlchemyJobStore(url=settings.sync_database_url), alias="default")
    scheduler.configure(job_defaults={"max_instances": 1, "coalesce": True, "misfire_grace_time": 3600})
    _configured = True
    _loop = current_loop


def start_scheduler() -> None:
    configure_scheduler()
    if not scheduler.running:
        scheduler.start()
        scheduler.add_job(
            recovery_tick,
            trigger="interval",
            seconds=30,
            id="kanso_recovery_tick",
            replace_existing=True,
        )


def stop_scheduler() -> None:
    global _configured, _loop
    if scheduler.running:
        try:
            scheduler.shutdown(wait=False)
        except Exception:
            pass
    _configured = False
    _loop = None


def job_id(reminder_id: str, due_at: datetime) -> str:
    return f"reminder:{reminder_id}:{int(due_at.timestamp())}"


async def schedule_reminder_job(db: AsyncSession, reminder: Reminder, commit: bool = False) -> JobExecution:
    configure_scheduler()
    key = f"reminder:{reminder.id}:{int(reminder.due_at.timestamp())}"
    existing = (await db.execute(select(JobExecution).where(JobExecution.idempotency_key == key))).scalar_one_or_none()
    if existing and existing.status in ("pending", "running", "succeeded"):
        return existing
    execution = JobExecution(
        job_type="reminder_dispatch",
        target_id=reminder.id,
        user_id=reminder.user_id,
        scheduled_for=reminder.due_at,
        status="pending",
        idempotency_key=key,
    )
    db.add(execution)
    await db.flush()
    if not scheduler.running:
        scheduler.start()
    scheduler.add_job(
        execute_reminder_job,
        trigger=DateTrigger(run_date=reminder.due_at, timezone="UTC"),
        args=[execution.id],
        id=f"job:{execution.id}",
        replace_existing=True,
    )
    if commit:
        await db.commit()
    return execution


async def cancel_jobs_for_target(db: AsyncSession, target_id: str) -> None:
    rows = (await db.execute(select(JobExecution).where(JobExecution.target_id == target_id, JobExecution.status == "pending"))).scalars().all()
    for row in rows:
        row.status = "skipped"
        if scheduler.running and scheduler.get_job(f"job:{row.id}"):
            scheduler.remove_job(f"job:{row.id}")


async def execute_reminder_job(execution_id: str) -> None:
    from app.db.session import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        execution = await db.get(JobExecution, execution_id)
        if execution is None or execution.status != "pending":
            return
        execution.status = "running"
        execution.attempts += 1
        execution.executed_at = utcnow()
        await db.commit()
        reminder = await db.get(Reminder, execution.target_id) if execution.target_id else None
        if reminder is None or reminder.status != "pending":
            execution.status = "skipped"
            execution.result = "Reminder cancelled or missing"
            await db.commit()
            return
        try:
            # Enforce exact due time: skip stale/duplicate trigger for an earlier occurrence.
            if ensure_utc(execution.scheduled_for) != ensure_utc(reminder.due_at):
                execution.status = "skipped"
                execution.result = "Superseded by rescheduled reminder"
                await db.commit()
                return
            channels = ["in_app"]
            from app.core.security import parse_json
            from app.models.entities import User
            user = await db.get(User, reminder.user_id)
            prefs = parse_json(user.notification_preferences, {}) if user else {}
            if prefs.get("whatsapp"):
                channels.append("whatsapp")
            notif = await create_notification(
                db,
                user_id=reminder.user_id,
                title=reminder.title,
                body=reminder.message or reminder.title,
                channels=channels,
                category="reminder",
                reminder_id=reminder.id,
                dedupe_key=f"reminder:{reminder.id}:{int(reminder.due_at.timestamp())}",
                action_url=f"/reminders?reminder={reminder.id}",
                commit=False,
            )
            await process_due_deliveries(db)
            deliveries = (await db.execute(select(NotificationDelivery).where(NotificationDelivery.notification_id == notif.id))).scalars().all()
            if not deliveries or all(d.status == "failed" for d in deliveries):
                raise RuntimeError("All notification deliveries failed")
            execution.status = "succeeded"
            execution.result = json.dumps({"notification_id": notif.id, "channels": [d.status for d in deliveries]})
            if reminder.recurrence not in ("none", "", None):
                nxt = next_occurrence(reminder.due_at, reminder.original_due_at, reminder.recurrence, reminder.timezone)
                if nxt:
                    reminder.due_at = nxt
                    await schedule_reminder_job(db, reminder, commit=False)
                else:
                    reminder.status = "sent"
            else:
                reminder.status = "sent"
            await audit(db, "reminder.dispatch", reminder.user_id, "reminder", reminder.id, details={"notification_id": notif.id})
        except Exception as exc:  # noqa: BLE001
            execution.last_error = None
            execution.error = str(exc)[:1000]
            if execution.attempts < execution.max_attempts:
                execution.status = "pending"
                execution.next_attempt_at = utcnow() + timedelta(minutes=2 ** (execution.attempts - 1))
                scheduler.add_job(
                    execute_reminder_job,
                    trigger=DateTrigger(run_date=execution.next_attempt_at, timezone="UTC"),
                    args=[execution.id],
                    id=f"job:{execution.id}",
                    replace_existing=True,
                )
            else:
                execution.status = "failed"
                reminder.last_error = execution.error
            await audit(db, "reminder.dispatch_failed", reminder.user_id, "reminder", reminder.id, status="failed", error=execution.error)
        await db.commit()


async def recovery_tick() -> None:
    """Recover missed jobs, process notification retries and expire approvals independently of user sessions."""
    from app.db.session import AsyncSessionLocal
    from app.services.core import expire_approvals

    async with AsyncSessionLocal() as db:
        now = utcnow()
        cutoff = (now - timedelta(minutes=2)).replace(tzinfo=None)
        missed = (await db.execute(
            select(JobExecution).where(JobExecution.status == "pending", JobExecution.scheduled_for <= cutoff).limit(50)
        )).scalars().all()
        for execution in missed:
            if execution.next_attempt_at and execution.next_attempt_at > now:
                continue
            if scheduler.running and scheduler.get_job(f"job:{execution.id}"):
                continue
            await execute_reminder_job(execution.id)
        await process_due_deliveries(db)
        await expire_approvals(db)
