from __future__ import annotations

import json
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from sqlalchemy import and_, asc, desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException

from app.core.time import as_utc, ensure_utc, next_occurrence, recurrence_occurrences, utcnow
from app.core.security import parse_json
from app.models.entities import (
    ApprovalRequest, Conversation, Memory, Message, Notification, NotificationDelivery,
    Reminder, Schedule, Task, TaskCategory, ToolConnection, User,
)
from app.notifications.delivery import create_notification
from app.services.audit import audit


# ---------- Tasks ----------
async def create_task(db: AsyncSession, user_id: str, data: dict, commit: bool = True) -> Task:
    due = as_utc(data.get("due_at"))
    task = Task(
        user_id=user_id,
        title=data["title"],
        description=data.get("description"),
        status=data.get("status", "todo"),
        priority=data.get("priority", "medium"),
        category_id=data.get("category_id"),
        category=data.get("category"),
        due_at=due,
        recurrence=data.get("recurrence", "none"),
        estimated_minutes=data.get("estimated_minutes"),
        source=data.get("source", "web"),
    )
    if task.status == "completed":
        task.completed_at = utcnow()
    db.add(task)
    await db.flush()
    if data.get("create_deadline_schedule", True) and due:
        db.add(Schedule(
            user_id=user_id,
            task_id=task.id,
            title=f"Due: {task.title}",
            start_at=due,
            end_at=due + timedelta(minutes=task.estimated_minutes or 30),
            source="task_deadline",
            recurrence=task.recurrence,
        ))
    await audit(db, "task.create", user_id, "task", task.id, details={"title": task.title})
    if commit:
        await db.commit()
        await db.refresh(task)
    return task


async def update_task(db: AsyncSession, task: Task, data: dict, commit: bool = True) -> Task:
    allowed = {"title", "description", "status", "priority", "category_id", "category", "recurrence", "estimated_minutes"}
    for key, value in data.items():
        if value is None or key not in allowed:
            continue
        setattr(task, key, value)
    if "due_at" in data:
        task.due_at = as_utc(data["due_at"])
    if data.get("status") == "completed" and not task.completed_at:
        task.completed_at = utcnow()
    elif data.get("status") and data["status"] != "completed":
        task.completed_at = None
    await audit(db, "task.update", task.user_id, "task", task.id, details=list(data.keys()))
    if commit:
        await db.commit()
        await db.refresh(task)
    return task


# ---------- Schedules ----------
async def create_schedule(db: AsyncSession, user_id: str, data: dict, commit: bool = True) -> Schedule:
    start = as_utc(data["start_at"])
    end = as_utc(data["end_at"])
    assert start and end and end > start
    schedule = Schedule(
        user_id=user_id,
        title=data["title"],
        description=data.get("description"),
        start_at=start,
        end_at=end,
        location=data.get("location"),
        recurrence=data.get("recurrence", "none"),
        task_id=data.get("task_id"),
        source=data.get("source", "local"),
    )
    db.add(schedule)
    await audit(db, "schedule.create", user_id, "schedule", schedule.id, details={"title": schedule.title})
    if commit:
        await db.commit()
        await db.refresh(schedule)
    return schedule


# ---------- Reminders ----------
async def create_reminder(db: AsyncSession, user_id: str, data: dict, commit: bool = True) -> Reminder:
    due = as_utc(data["due_at"])
    if due is None:
        raise HTTPException(400, "due_at is required")
    key = data.get("idempotency_key")
    if key:
        existing = await db.execute(select(Reminder).where(Reminder.idempotency_key == key))
        found = existing.scalar_one_or_none()
        if found:
            return found
    user = await db.get(User, user_id)
    tz = user.timezone if user else "Asia/Karachi"
    reminder = Reminder(
        user_id=user_id,
        task_id=data.get("task_id"),
        title=data["title"],
        message=data.get("message"),
        due_at=due,
        original_due_at=due,
        recurrence=data.get("recurrence", "none"),
        idempotency_key=key,
        timezone=tz,
    )
    db.add(reminder)
    await db.flush()
    await audit(db, "reminder.create", user_id, "reminder", reminder.id, details={"due_at": due.isoformat(), "recurrence": reminder.recurrence})
    from app.scheduler.engine import schedule_reminder_job
    await schedule_reminder_job(db, reminder, commit=False)
    if commit:
        await db.commit()
        await db.refresh(reminder)
    return reminder


async def snooze_reminder(db: AsyncSession, reminder: Reminder, minutes: int) -> Reminder:
    from app.core.time import ensure_utc
    now = utcnow()
    due = ensure_utc(reminder.due_at)
    base = max(now, due)
    reminder.snoozed_from = due.isoformat()
    reminder.due_at = base + timedelta(minutes=minutes)
    reminder.status = "pending"
    reminder.last_error = None
    from app.scheduler.engine import schedule_reminder_job
    await schedule_reminder_job(db, reminder, commit=False)
    await audit(db, "reminder.snooze", reminder.user_id, "reminder", reminder.id, details={"minutes": minutes, "new_due": reminder.due_at.isoformat()})
    await db.commit()
    await db.refresh(reminder)
    return reminder


async def cancel_reminder(db: AsyncSession, reminder: Reminder) -> Reminder:
    reminder.status = "cancelled"
    from app.scheduler.engine import cancel_jobs_for_target
    await cancel_jobs_for_target(db, reminder.id)
    await audit(db, "reminder.cancel", reminder.user_id, "reminder", reminder.id)
    await db.commit()
    return reminder


async def compute_upcoming(reminder: Reminder, limit: int = 5) -> list:
    if reminder.recurrence in ("none", "", None):
        return []
    return recurrence_occurrences(reminder.original_due_at, reminder.recurrence, reminder.timezone, count=limit)


# ---------- Memory ----------
async def search_memories(db: AsyncSession, user_id: str, query: str | None = None, memory_type: str | None = None, limit: int = 50) -> list[Memory]:
    stmt = select(Memory).where(Memory.user_id == user_id)
    if memory_type:
        stmt = stmt.where(Memory.memory_type == memory_type)
    stmt = stmt.order_by(desc(Memory.importance), desc(Memory.updated_at)).limit(limit)
    rows = (await db.execute(stmt)).scalars().all()
    if query:
        q = query.lower()
        rows = [m for m in rows if q in m.title.lower() or q in m.content.lower() or q in m.memory_type.lower()]
    return rows


# ---------- Conversations ----------
async def get_or_create_conversation(db: AsyncSession, user_id: str, conversation_id: str | None = None, channel: str = "web", external_id: str | None = None, title: str = "New conversation") -> Conversation:
    if conversation_id:
        found = await db.get(Conversation, conversation_id)
        if found and found.user_id == user_id:
            return found
    if external_id:
        found = (await db.execute(select(Conversation).where(Conversation.user_id == user_id, Conversation.external_id == external_id))).scalar_one_or_none()
        if found:
            return found
    conv = Conversation(user_id=user_id, title=title, channel=channel, external_id=external_id)
    db.add(conv)
    await db.flush()
    return conv


# ---------- Approvals ----------
async def expire_approvals(db: AsyncSession, user_id: str | None = None) -> int:
    now_naive = utcnow().replace(tzinfo=None)
    stmt = select(ApprovalRequest).where(ApprovalRequest.status == "pending", ApprovalRequest.expires_at <= now_naive)
    if user_id:
        stmt = stmt.where(ApprovalRequest.user_id == user_id)
    rows = (await db.execute(stmt)).scalars().all()
    for row in rows:
        row.status = "expired"
        row.resolved_at = utcnow()
        await audit(db, "approval.expire", row.user_id, "approval", row.id, details={"action_type": row.action_type})
    if rows:
        await db.commit()
    return len(rows)


async def dashboard_stats(db: AsyncSession, user_id: str) -> dict:
    await expire_approvals(db, user_id)
    now = utcnow()
    user = await db.get(User, user_id)
    try:
        timezone = ZoneInfo(user.timezone if user and user.timezone else "Asia/Karachi")
    except ZoneInfoNotFoundError:
        timezone = ZoneInfo("Asia/Karachi")
    local_date = now.astimezone(timezone).date()
    today_start = datetime.combine(local_date, time.min, tzinfo=timezone).astimezone(now.tzinfo)
    today_end = datetime.combine(local_date + timedelta(days=1), time.min, tzinfo=timezone).astimezone(now.tzinfo)
    tasks = (await db.execute(select(Task).where(Task.user_id == user_id).order_by(desc(Task.created_at)))).scalars().all()
    schedules = (await db.execute(select(Schedule).where(Schedule.user_id == user_id, Schedule.status == "active").order_by(asc(Schedule.start_at)))).scalars().all()
    reminders = (await db.execute(select(Reminder).where(Reminder.user_id == user_id).order_by(asc(Reminder.due_at)))).scalars().all()
    approvals = (await db.execute(select(ApprovalRequest).where(ApprovalRequest.user_id == user_id, ApprovalRequest.status == "pending"))).scalars().all()
    notifications = (await db.execute(select(Notification).where(Notification.user_id == user_id, Notification.is_read == False).order_by(desc(Notification.created_at)))).scalars().all()  # noqa: E712
    today_tasks = [t for t in tasks if t.status not in ("completed", "cancelled") and t.due_at and today_start <= ensure_utc(t.due_at) < today_end]
    return {
        "stats": {
            "open_tasks": sum(1 for t in tasks if t.status not in ("completed", "cancelled")),
            "completed_tasks": sum(1 for t in tasks if t.status == "completed"),
            "today_tasks": len(today_tasks),
            "upcoming_events": len([s for s in schedules if ensure_utc(s.start_at) >= now]),
            "pending_reminders": len([r for r in reminders if r.status == "pending"]),
            "pending_approvals": len(approvals),
            "unread_notifications": len(notifications),
            "memories": len((await db.execute(select(Memory).where(Memory.user_id == user_id))).scalars().all()),
        },
        "today_tasks": today_tasks[:6],
        "upcoming_schedule": [s for s in schedules if ensure_utc(s.start_at) >= now][:5],
        "reminders": [r for r in reminders if r.status == "pending"][:5],
        "approvals": approvals[:3],
        "insights": _insights(tasks, reminders, approvals),
    }


def _insights(tasks: list[Task], reminders: list[Reminder], approvals: list[ApprovalRequest]) -> list[str]:
    out = []
    high = [t for t in tasks if t.status not in ("completed", "cancelled") and t.priority in ("high", "urgent")]
    if high:
        out.append(f"{len(high)} high-priority task(s) need attention.")
    if approvals:
        out.append(f"{len(approvals)} action(s) are waiting for your approval.")
    overdue = [t for t in tasks if t.status not in ("completed", "cancelled") and t.due_at and ensure_utc(t.due_at) < utcnow()]
    if overdue:
        out.append(f"{len(overdue)} task(s) are past their deadline.")
    if not out:
        out.append("You are clear. No urgent items require action right now.")
    return out
