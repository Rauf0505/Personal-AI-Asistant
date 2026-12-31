"""Explicit development seed. NEVER run in production."""
from __future__ import annotations

import asyncio
import json
from datetime import timedelta

from app.core.config import settings
from app.core.security import hash_password
from app.core.time import as_utc, utcnow
from app.db.session import AsyncSessionLocal, init_db
from app.models.entities import (
    ApprovalRequest, Memory, Notification, OwnerSlot, Reminder, Schedule, Task, TaskCategory, ToolConnection, User,
)
from app.scheduler.engine import schedule_reminder_job, start_scheduler, stop_scheduler
from app.tools.registry import payload_hash


async def seed() -> None:
    if settings.environment == "production":
        raise RuntimeError("Refusing to seed development data in production")
    await init_db()
    start_scheduler()
    async with AsyncSessionLocal() as db:
        from sqlalchemy import select
        existing = (await db.execute(select(User).limit(1))).scalar_one_or_none()
        if existing:
            print("Development seed already present")
            stop_scheduler()
            return
        user = User(email="private@kanso.local", password_hash=hash_password("devpassword123"), full_name="Private User", onboarded=True)
        if not await db.get(OwnerSlot, 1):
            db.add(OwnerSlot(id=1))
        db.add(user)
        await db.flush()
        cats = {}
        for name, color in [("Work", "#9B4500"), ("Personal", "#735B38"), ("Health", "#BA1D1D"), ("Finance", "#735B38")]:
            c = TaskCategory(user_id=user.id, name=name, color=color)
            db.add(c)
            cats[name] = c
        await db.flush()
        now = utcnow()
        tasks = [
            Task(user_id=user.id, title="Call the client about Q4 proposal", description="Review pricing before the call", priority="high", category_id=cats["Work"].id, category="Work", due_at=now + timedelta(hours=5), source="seed"),
            Task(user_id=user.id, title="Review daily tasks", priority="medium", category_id=cats["Work"].id, category="Work", due_at=now + timedelta(days=1), recurrence="daily", source="seed"),
            Task(user_id=user.id, title="Prepare meeting notes", priority="medium", category_id=cats["Work"].id, category="Work", due_at=now + timedelta(days=2), source="seed"),
            Task(user_id=user.id, title="Evening walk", priority="low", category_id=cats["Health"].id, category="Health", due_at=now + timedelta(hours=8), source="seed"),
            Task(user_id=user.id, title="Complete expense report", priority="urgent", category_id=cats["Finance"].id, category="Finance", due_at=now - timedelta(hours=3), status="todo", source="seed"),
            Task(user_id=user.id, title="Confirm flight details", priority="medium", category_id=cats["Personal"].id, category="Personal", status="completed", completed_at=now - timedelta(days=1), source="seed"),
        ]
        for t in tasks:
            db.add(t)
        await db.flush()
        db.add(Schedule(user_id=user.id, task_id=tasks[0].id, title="Client call", start_at=now + timedelta(hours=5), end_at=now + timedelta(hours=6), location="Google Meet", source="local"))
        db.add(Schedule(user_id=user.id, title="Weekly planning", start_at=now + timedelta(days=2), end_at=now + timedelta(days=2, hours=1), source="local"))
        r1 = Reminder(user_id=user.id, task_id=tasks[0].id, title="Call the client", message="Call the client about Q4 proposal", due_at=now + timedelta(hours=4), original_due_at=now + timedelta(hours=4), status="pending", idempotency_key="seed-client-call")
        r2 = Reminder(user_id=user.id, task_id=tasks[1].id, title="Review my tasks", message="Daily review of tasks", due_at=as_utc(now.replace(hour=20, minute=0, second=0, microsecond=0).replace(tzinfo=None) + timedelta(days=1)), original_due_at=as_utc(now.replace(hour=20, minute=0, second=0, microsecond=0).replace(tzinfo=None) + timedelta(days=1)), recurrence="daily", status="pending", idempotency_key="seed-daily-review")
        db.add_all([r1, r2])
        await db.flush()
        await schedule_reminder_job(db, r1, commit=False)
        await schedule_reminder_job(db, r2, commit=False)
        payload = {"to": "client@example.com", "subject": "Q4 proposal follow-up", "body": "Hello, following up on our Q4 proposal."}
        approval = ApprovalRequest(
            user_id=user.id, action_type="send_email", summary="Send email to client@example.com — Q4 proposal follow-up",
            payload=json.dumps(payload, sort_keys=True), payload_hash=payload_hash("send_email", payload),
            risk_category="external", status="pending", expires_at=now + timedelta(days=1),
        )
        db.add(approval)
        db.add_all([
            Memory(user_id=user.id, title="Preferred meeting window", content="User prefers meetings between 10:00 and 16:00 PKT.", memory_type="preferences", importance=0.9, source="seed"),
            Memory(user_id=user.id, title="Primary client", content="Q4 proposal is with the primary enterprise client.", memory_type="projects", importance=0.7, source="seed"),
            Notification(user_id=user.id, title="Welcome to Kanso AI", body="Your private assistant is ready. Approvals are required before external actions.", category="system"),
        ])
        for name, status in [("google_calendar", "disconnected"), ("gmail", "disconnected"), ("whatsapp", "disconnected")]:
            db.add(ToolConnection(user_id=user.id, provider=name, status=status))
        await db.commit()
        print("Seeded development user: private@kanso.local / devpassword123")
    stop_scheduler()


if __name__ == "__main__":
    asyncio.run(seed())
