from __future__ import annotations

import json
from datetime import datetime
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import asc, desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.security import get_current_user, parse_json
from app.core.time import as_utc
from app.db.session import get_db
from app.models.entities import (
    ApprovalRequest, AuditLog, Conversation, JobExecution, Memory, Message,
    Notification, NotificationDelivery, Reminder, Schedule, Task, TaskCategory, ToolConnection, User,
)
from app.schemas.api import (
    ApprovalDecisionIn, CategoryIn, CategoryOut, ConversationIn, MemoryIn, MemoryUpdate,
    MessageIn, NotificationOut, ReminderIn, ReminderOut, ReminderUpdate, SnoozeIn, ScheduleIn, ScheduleOut,
    ScheduleUpdate, TaskIn, TaskOut, TaskUpdate,
)
from app.services.approval_engine import resolve_approval
from app.services.audit import audit
from app.services.core import (
    cancel_reminder, compute_upcoming, create_reminder, create_schedule, create_task,
    dashboard_stats, expire_approvals, snooze_reminder, update_task,
)
from app.scheduler.engine import cancel_jobs_for_target, schedule_reminder_job
from app.agents.orchestrator import process_message

router = APIRouter()


# ---------- Dashboard ----------
@router.get("/dashboard")
async def dashboard(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await dashboard_stats(db, user.id)


# ---------- Categories ----------
@router.get("/categories", response_model=list[CategoryOut])
async def list_categories(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return (await db.execute(select(TaskCategory).where(TaskCategory.user_id == user.id).order_by(TaskCategory.name))).scalars().all()


@router.post("/categories", response_model=CategoryOut, status_code=201)
async def create_category(data: CategoryIn, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    cat = TaskCategory(user_id=user.id, **data.model_dump())
    db.add(cat)
    await audit(db, "category.create", user.id, "category", None, details=data.model_dump())
    await db.commit()
    return cat


# ---------- Tasks ----------
@router.get("/tasks", response_model=list[TaskOut])
async def list_tasks(
    status: str | None = None, priority: str | None = None, category: str | None = None,
    q: str | None = None, sort: str = "due_at", limit: int = Query(default=100, le=500),
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    stmt = select(Task).where(Task.user_id == user.id)
    if status and status != "all":
        stmt = stmt.where(Task.status == status)
    if priority and priority != "all":
        stmt = stmt.where(Task.priority == priority)
    if category and category != "all":
        stmt = stmt.where(Task.category == category)
    if q:
        stmt = stmt.where(Task.title.ilike(f"%{q}%"))
    stmt = stmt.order_by(desc(Task.created_at) if sort == "newest" else asc(Task.due_at)).limit(limit)
    return (await db.execute(stmt)).scalars().all()


@router.post("/tasks", response_model=TaskOut, status_code=201)
async def add_task(data: TaskIn, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await create_task(db, user.id, data.model_dump())


@router.get("/tasks/{task_id}", response_model=TaskOut)
async def get_task(task_id: str, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    task = await db.get(Task, task_id)
    if not task or task.user_id != user.id:
        raise HTTPException(404, "Task not found")
    return task


@router.patch("/tasks/{task_id}", response_model=TaskOut)
async def patch_task(task_id: str, data: TaskUpdate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    task = await db.get(Task, task_id)
    if not task or task.user_id != user.id:
        raise HTTPException(404, "Task not found")
    return await update_task(db, task, data.model_dump(exclude_unset=True))


@router.delete("/tasks/{task_id}", status_code=204)
async def remove_task(task_id: str, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    task = await db.get(Task, task_id)
    if not task or task.user_id != user.id:
        raise HTTPException(404, "Task not found")
    await audit(db, "task.delete", user.id, "task", task.id)
    await db.delete(task)
    await db.commit()


# ---------- Schedules / Calendar ----------
@router.get("/schedules", response_model=list[ScheduleOut])
async def list_schedules(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return (await db.execute(select(Schedule).where(Schedule.user_id == user.id, Schedule.status == "active").order_by(asc(Schedule.start_at)))).scalars().all()


@router.post("/schedules", response_model=ScheduleOut, status_code=201)
async def add_schedule(data: ScheduleIn, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await create_schedule(db, user.id, data.model_dump())


@router.patch("/schedules/{schedule_id}", response_model=ScheduleOut)
async def patch_schedule(schedule_id: str, data: ScheduleUpdate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    s = await db.get(Schedule, schedule_id)
    if not s or s.user_id != user.id:
        raise HTTPException(404, "Schedule not found")
    changes = data.model_dump(exclude_unset=True)
    start = changes.get("start_at") or s.start_at
    end = changes.get("end_at") or s.end_at
    if end <= start:
        raise HTTPException(400, "end_at must be after start_at")
    for key, value in changes.items():
        if value is not None:
            setattr(s, key, value if key not in ("start_at", "end_at") else as_utc(value))
    await audit(db, "schedule.update", user.id, "schedule", s.id, details=list(changes.keys()))
    await db.commit()
    await db.refresh(s)
    return s


@router.delete("/schedules/{schedule_id}", status_code=204)
async def delete_schedule(schedule_id: str, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    s = await db.get(Schedule, schedule_id)
    if not s or s.user_id != user.id:
        raise HTTPException(404, "Schedule not found")
    s.status = "cancelled"
    await audit(db, "schedule.cancel", user.id, "schedule", s.id)
    await db.commit()


# ---------- Reminders ----------
def reminder_out(r: Reminder, upcoming: list[datetime] | None = None) -> dict:
    out = ReminderOut.model_validate(r).model_dump()
    out["upcoming"] = [d.isoformat() for d in (upcoming if upcoming is not None else [])]
    return out


@router.get("/reminders")
async def list_reminders(
    status: str | None = None, q: str | None = None,
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    await expire_approvals(db, user.id)
    stmt = select(Reminder).where(Reminder.user_id == user.id).order_by(asc(Reminder.due_at))
    if status and status != "all":
        stmt = stmt.where(Reminder.status == status)
    if q:
        stmt = stmt.where(Reminder.title.ilike(f"%{q}%"))
    rows = (await db.execute(stmt)).scalars().all()
    return [reminder_out(r, await compute_upcoming(r)) for r in rows]


@router.post("/reminders")
async def add_reminder(data: ReminderIn, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    r = await create_reminder(db, user.id, data.model_dump())
    return reminder_out(r, await compute_upcoming(r))


@router.patch("/reminders/{reminder_id}")
async def patch_reminder(reminder_id: str, data: ReminderUpdate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    r = await db.get(Reminder, reminder_id)
    if not r or r.user_id != user.id:
        raise HTTPException(404, "Reminder not found")
    changes = data.model_dump(exclude_unset=True)
    if "due_at" in changes and changes["due_at"]:
        await cancel_jobs_for_target(db, r.id)
        from app.core.time import as_utc
        r.due_at = as_utc(changes["due_at"])
        r.original_due_at = r.due_at
        await schedule_reminder_job(db, r, commit=False)
    for key in ("title", "message", "recurrence", "status"):
        if changes.get(key) is not None:
            setattr(r, key, changes[key])
    await audit(db, "reminder.update", user.id, "reminder", r.id, details=list(changes.keys()))
    await db.commit()
    await db.refresh(r)
    return reminder_out(r, await compute_upcoming(r))


@router.post("/reminders/{reminder_id}/snooze")
async def snooze(reminder_id: str, data: SnoozeIn, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    r = await db.get(Reminder, reminder_id)
    if not r or r.user_id != user.id:
        raise HTTPException(404, "Reminder not found")
    r = await snooze_reminder(db, r, data.minutes)
    return reminder_out(r, await compute_upcoming(r))


@router.delete("/reminders/{reminder_id}", status_code=204)
async def remove_reminder(reminder_id: str, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    r = await db.get(Reminder, reminder_id)
    if not r or r.user_id != user.id:
        raise HTTPException(404, "Reminder not found")
    await cancel_reminder(db, r)


@router.get("/reminders/{reminder_id}/history")
async def reminder_history(reminder_id: str, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(JobExecution).where(JobExecution.target_id == reminder_id, JobExecution.user_id == user.id).order_by(desc(JobExecution.created_at)))).scalars().all()
    return [{"id": x.id, "status": x.status, "scheduled_for": x.scheduled_for, "executed_at": x.executed_at, "attempts": x.attempts, "error": x.error, "result": x.result} for x in rows]


# ---------- Conversations ----------
@router.get("/conversations")
async def list_conversations(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(Conversation).where(Conversation.user_id == user.id).order_by(desc(Conversation.updated_at)))).scalars().all()
    return [{"id": c.id, "title": c.title, "channel": c.channel, "status": c.status, "created_at": c.created_at, "updated_at": c.updated_at} for c in rows]


@router.post("/conversations", status_code=201)
async def add_conversation(data: ConversationIn, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    c = Conversation(user_id=user.id, **data.model_dump())
    db.add(c)
    await db.commit()
    return {"id": c.id, "title": c.title, "channel": c.channel, "created_at": c.created_at}


@router.get("/conversations/{conversation_id}")
async def get_conversation(conversation_id: str, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    c = await db.get(Conversation, conversation_id)
    if not c or c.user_id != user.id:
        raise HTTPException(404, "Conversation not found")
    msgs = (await db.execute(select(Message).where(Message.conversation_id == c.id).order_by(Message.created_at))).scalars().all()
    return {
        "id": c.id, "title": c.title, "channel": c.channel, "created_at": c.created_at,
        "messages": [{"id": m.id, "role": m.role, "content": m.content, "channel": m.channel, "tool_calls": parse_json(m.tool_calls, []), "provider": m.provider, "created_at": m.created_at} for m in msgs],
    }


@router.delete("/conversations/{conversation_id}", status_code=204)
async def delete_conversation(conversation_id: str, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    c = await db.get(Conversation, conversation_id)
    if not c or c.user_id != user.id:
        raise HTTPException(404, "Conversation not found")
    await db.delete(c)
    await db.commit()


@router.post("/conversations/{conversation_id}/messages")
async def post_message(conversation_id: str, data: MessageIn, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await process_message(db, user.id, data.content, data.channel, conversation_id)


@router.post("/chat")
async def chat(data: MessageIn, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await process_message(db, user.id, data.content, data.channel)


# ---------- Approvals ----------
@router.get("/approvals")
async def list_approvals(status: str | None = None, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    await expire_approvals(db, user.id)
    stmt = select(ApprovalRequest).where(ApprovalRequest.user_id == user.id).order_by(desc(ApprovalRequest.created_at))
    if status and status != "all":
        stmt = stmt.where(ApprovalRequest.status == status)
    rows = (await db.execute(stmt)).scalars().all()
    return [{"id": a.id, "action_type": a.action_type, "summary": a.summary, "payload": parse_json(a.payload, {}), "risk_category": a.risk_category, "status": a.status, "conversation_id": a.conversation_id, "created_at": a.created_at, "expires_at": a.expires_at, "resolved_at": a.resolved_at, "result": a.result} for a in rows]


@router.post("/approvals/{approval_id}/{decision}")
async def decide(approval_id: str, decision: str, data: ApprovalDecisionIn | None = None, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    approval = await db.get(ApprovalRequest, approval_id)
    if not approval:
        raise HTTPException(404, "Approval not found")
    return await resolve_approval(db, approval, decision, user.id, data.edited_payload if data else None)


# ---------- Notifications ----------
@router.get("/notifications")
async def list_notifications(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(Notification).options(selectinload(Notification.deliveries)).where(Notification.user_id == user.id).order_by(desc(Notification.created_at)).limit(100))).scalars().all()
    out = []
    for n in rows:
        fields = {name: getattr(n, name) for name in NotificationOut.model_fields if name != "deliveries"}
        fields["deliveries"] = [{"id": x.id, "channel": x.channel, "status": x.status, "attempts": x.attempts, "last_error": x.last_error, "sent_at": x.sent_at} for x in n.deliveries]
        d = NotificationOut.model_validate(fields).model_dump()
        out.append(d)
    return out


@router.post("/notifications/{notification_id}/read")
async def mark_read(notification_id: str, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    n = await db.get(Notification, notification_id)
    if not n or n.user_id != user.id:
        raise HTTPException(404, "Notification not found")
    n.is_read = True
    await db.commit()
    return {"id": n.id, "is_read": True}


@router.post("/notifications/read-all")
async def mark_all_read(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(Notification).where(Notification.user_id == user.id, Notification.is_read == False))).scalars().all()  # noqa: E712
    for n in rows:
        n.is_read = True
    await db.commit()
    return {"updated": len(rows)}


# ---------- Memory ----------
@router.get("/memories")
async def list_memories(q: str | None = None, memory_type: str | None = None, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    from app.services.core import search_memories
    rows = await search_memories(db, user.id, q, memory_type)
    return [{"id": m.id, "title": m.title, "content": m.content, "memory_type": m.memory_type, "importance": m.importance, "temporary": m.temporary, "source": m.source, "tags": parse_json(m.tags, []), "created_at": m.created_at, "updated_at": m.updated_at} for m in rows]


@router.post("/memories", status_code=201)
async def add_memory(data: MemoryIn, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    m = Memory(user_id=user.id, **data.model_dump(exclude={"tags"}), tags=json.dumps(data.tags))
    db.add(m)
    await audit(db, "memory.create", user.id, "memory", m.id, details={"title": m.title})
    await db.commit()
    return {"id": m.id, "title": m.title, "content": m.content, "memory_type": m.memory_type, "importance": m.importance, "temporary": m.temporary, "source": m.source, "tags": data.tags, "created_at": m.created_at, "updated_at": m.updated_at}


@router.patch("/memories/{memory_id}")
async def patch_memory(memory_id: str, data: MemoryUpdate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    m = await db.get(Memory, memory_id)
    if not m or m.user_id != user.id:
        raise HTTPException(404, "Memory not found")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(m, key, json.dumps(value) if key == "tags" else value)
    await audit(db, "memory.update", user.id, "memory", m.id)
    await db.commit()
    return {"id": m.id, "title": m.title, "content": m.content, "memory_type": m.memory_type, "importance": m.importance, "temporary": m.temporary, "tags": parse_json(m.tags, [])}


@router.delete("/memories/{memory_id}", status_code=204)
async def remove_memory(memory_id: str, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    m = await db.get(Memory, memory_id)
    if not m or m.user_id != user.id:
        raise HTTPException(404, "Memory not found")
    await audit(db, "memory.delete", user.id, "memory", m.id)
    await db.delete(m)
    await db.commit()


# ---------- Activity & Search ----------
@router.get("/activity")
async def activity(limit: int = Query(default=100, le=500), user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(AuditLog).where(AuditLog.user_id == user.id).order_by(desc(AuditLog.created_at)).limit(limit))).scalars().all()
    return [{"id": x.id, "action": x.action, "resource_type": x.resource_type, "resource_id": x.resource_id, "channel": x.channel, "status": x.status, "details": parse_json(x.details, None), "error": x.error, "created_at": x.created_at} for x in rows]


@router.get("/search")
async def global_search(q: str = Query(min_length=1), user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    term = f"%{q}%"
    tasks = (await db.execute(select(Task).where(Task.user_id == user.id, Task.title.ilike(term)).limit(10))).scalars().all()
    reminders = (await db.execute(select(Reminder).where(Reminder.user_id == user.id, Reminder.title.ilike(term)).limit(10))).scalars().all()
    schedules = (await db.execute(select(Schedule).where(Schedule.user_id == user.id, Schedule.title.ilike(term)).limit(10))).scalars().all()
    memories = (await db.execute(select(Memory).where(Memory.user_id == user.id, (Memory.title.ilike(term) | Memory.content.ilike(term))).limit(10))).scalars().all()
    conversations = (await db.execute(select(Conversation).where(Conversation.user_id == user.id, Conversation.title.ilike(term)).limit(10))).scalars().all()
    return {
        "tasks": [{"id": t.id, "title": t.title, "status": t.status, "href": "/tasks"} for t in tasks],
        "reminders": [{"id": r.id, "title": r.title, "status": r.status, "href": "/reminders"} for r in reminders],
        "events": [{"id": s.id, "title": s.title, "start_at": s.start_at, "href": "/calendar"} for s in schedules],
        "memories": [{"id": m.id, "title": m.title, "memory_type": m.memory_type, "href": "/memory"} for m in memories],
        "conversations": [{"id": c.id, "title": c.title, "href": f"/ai"} for c in conversations],
    }
