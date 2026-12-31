from __future__ import annotations

import hashlib
import json
from datetime import timedelta
from typing import Any, Callable
from pydantic import BaseModel, ValidationError, create_model
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.time import as_utc, utcnow
from app.models.entities import (
    ApprovalRequest, Memory, Notification, Reminder, Schedule, Task, ToolConnection,
)
from app.notifications.delivery import create_notification
from app.services.audit import audit
from app.services.core import (
    create_reminder, create_schedule, create_task, get_or_create_conversation,
    snooze_reminder, update_task,
)


class ToolContext:
    def __init__(self, db: AsyncSession, user_id: str, channel: str = "web", conversation_id: str | None = None):
        self.db = db
        self.user_id = user_id
        self.channel = channel
        self.conversation_id = conversation_id


class ToolDefinition:
    def __init__(self, name: str, description: str, fields: dict[str, tuple[Any, Any]], handler: Callable, risk: str = "safe", approval_required: bool = False, summary: str | None = None):
        self.name = name
        self.description = description
        self.fields = fields
        self.handler = handler
        self.risk = risk
        self.approval_required = approval_required
        self.summary = summary
        self.schema = create_model(f"{name}_Input", **fields)

    def validate(self, arguments: dict[str, Any]) -> dict[str, Any]:
        try:
            return self.schema(**arguments).model_dump(exclude_none=True)
        except ValidationError as exc:
            raise ValueError(f"Invalid arguments for {self.name}: {exc}") from exc

    def openai_schema(self) -> dict[str, Any]:
        props: dict[str, Any] = {}
        required: list[str] = []
        for field_name, (annotation, default) in self.fields.items():
            props[field_name] = {"type": "string", "description": field_name.replace("_", " ")}
            if default is ...:
                required.append(field_name)
        return {
            "type": "function",
            "function": {"name": self.name, "description": self.description, "parameters": {"type": "object", "properties": props, "required": required}},
        }


def payload_hash(action_type: str, payload: dict[str, Any]) -> str:
    canonical = json.dumps({"action": action_type, "payload": payload}, sort_keys=True, default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()


def _t(a: Any = ...):
    """Field helper: type annotation + default."""
    return (a, ...)


def _opt(a: Any, default: Any = None):
    return (a | None, default)


# ---------------- Handlers ----------------
async def h_create_task(ctx: ToolContext, **kw) -> dict:
    task = await create_task(ctx.db, ctx.user_id, kw)
    return {"id": task.id, "title": task.title, "due_at": task.due_at.isoformat() if task.due_at else None, "status": task.status}


async def h_get_tasks(ctx: ToolContext, **kw) -> dict:
    rows = (await ctx.db.execute(select(Task).where(Task.user_id == ctx.user_id).order_by(Task.due_at))).scalars().all()
    items = [
        {"id": t.id, "title": t.title, "status": t.status, "priority": t.priority, "due_at": t.due_at.isoformat() if t.due_at else None}
        for t in rows
        if not kw.get("status") or t.status == kw["status"]
    ]
    if kw.get("query"):
        items = [i for i in items if kw["query"].lower() in i["title"].lower()]
    return {"tasks": items[: kw.get("limit", 25)]}


async def h_get_task(ctx: ToolContext, **kw) -> dict:
    task = await ctx.db.get(Task, kw["task_id"])
    if not task or task.user_id != ctx.user_id:
        raise ValueError("Task not found")
    return {"id": task.id, "title": task.title, "status": task.status, "priority": task.priority, "due_at": task.due_at.isoformat() if task.due_at else None, "description": task.description}


async def h_update_task(ctx: ToolContext, **kw) -> dict:
    task = await ctx.db.get(Task, kw["task_id"])
    if not task or task.user_id != ctx.user_id:
        raise ValueError("Task not found")
    await update_task(ctx.db, task, {k: v for k, v in kw.items() if k != "task_id"})
    return {"id": task.id, "title": task.title, "status": task.status}


async def h_complete_task(ctx: ToolContext, **kw) -> dict:
    task = await ctx.db.get(Task, kw["task_id"])
    if not task or task.user_id != ctx.user_id:
        raise ValueError("Task not found")
    await update_task(ctx.db, task, {"status": "completed"})
    return {"id": task.id, "title": task.title, "status": "completed"}


async def h_delete_task(ctx: ToolContext, **kw) -> dict:
    task = await ctx.db.get(Task, kw["task_id"])
    if not task or task.user_id != ctx.user_id:
        raise ValueError("Task not found")
    await audit(ctx.db, "task.delete", ctx.user_id, "task", task.id, channel=ctx.channel)
    await ctx.db.delete(task)
    await ctx.db.commit()
    return {"id": kw["task_id"], "deleted": True}


async def h_create_schedule(ctx: ToolContext, **kw) -> dict:
    s = await create_schedule(ctx.db, ctx.user_id, kw)
    return {"id": s.id, "title": s.title, "start_at": s.start_at.isoformat(), "end_at": s.end_at.isoformat()}


async def h_get_schedules(ctx: ToolContext, **kw) -> dict:
    rows = (await ctx.db.execute(select(Schedule).where(Schedule.user_id == ctx.user_id).order_by(Schedule.start_at))).scalars().all()
    return {"schedules": [{"id": s.id, "title": s.title, "start_at": s.start_at.isoformat(), "end_at": s.end_at.isoformat(), "location": s.location} for s in rows[: kw.get("limit", 25)]]}


async def h_update_schedule(ctx: ToolContext, **kw) -> dict:
    s = await ctx.db.get(Schedule, kw["schedule_id"])
    if not s or s.user_id != ctx.user_id:
        raise ValueError("Schedule not found")
    for key in ("title", "location", "recurrence", "status"):
        if kw.get(key) is not None:
            setattr(s, key, kw[key])
    if kw.get("start_at"):
        s.start_at = as_utc(kw["start_at"])
    if kw.get("end_at"):
        s.end_at = as_utc(kw["end_at"])
    await audit(ctx.db, "schedule.update", ctx.user_id, "schedule", s.id, channel=ctx.channel)
    await ctx.db.commit()
    return {"id": s.id, "title": s.title, "start_at": s.start_at.isoformat()}


async def h_cancel_schedule(ctx: ToolContext, **kw) -> dict:
    s = await ctx.db.get(Schedule, kw["schedule_id"])
    if not s or s.user_id != ctx.user_id:
        raise ValueError("Schedule not found")
    s.status = "cancelled"
    await audit(ctx.db, "schedule.cancel", ctx.user_id, "schedule", s.id, channel=ctx.channel)
    await ctx.db.commit()
    return {"id": s.id, "status": "cancelled"}


async def h_create_reminder(ctx: ToolContext, **kw) -> dict:
    r = await create_reminder(ctx.db, ctx.user_id, kw)
    return {"id": r.id, "title": r.title, "due_at": r.due_at.isoformat(), "recurrence": r.recurrence, "status": r.status}


async def h_get_reminders(ctx: ToolContext, **kw) -> dict:
    rows = (await ctx.db.execute(select(Reminder).where(Reminder.user_id == ctx.user_id).order_by(Reminder.due_at))).scalars().all()
    return {"reminders": [{"id": r.id, "title": r.title, "due_at": r.due_at.isoformat(), "recurrence": r.recurrence, "status": r.status} for r in rows[: kw.get("limit", 25)]]}


async def h_update_reminder(ctx: ToolContext, **kw) -> dict:
    from app.scheduler.engine import cancel_jobs_for_target, schedule_reminder_job
    r = await ctx.db.get(Reminder, kw["reminder_id"])
    if not r or r.user_id != ctx.user_id:
        raise ValueError("Reminder not found")
    for key in ("title", "message", "recurrence"):
        if kw.get(key) is not None:
            setattr(r, key, kw[key])
    if kw.get("due_at"):
        await cancel_jobs_for_target(ctx.db, r.id)
        r.due_at = as_utc(kw["due_at"])
        await schedule_reminder_job(ctx.db, r, commit=False)
    await audit(ctx.db, "reminder.update", ctx.user_id, "reminder", r.id, channel=ctx.channel)
    await ctx.db.commit()
    return {"id": r.id, "title": r.title, "due_at": r.due_at.isoformat()}


async def h_snooze_reminder(ctx: ToolContext, **kw) -> dict:
    r = await ctx.db.get(Reminder, kw["reminder_id"])
    if not r or r.user_id != ctx.user_id:
        raise ValueError("Reminder not found")
    r = await snooze_reminder(ctx.db, r, kw.get("minutes", 15))
    return {"id": r.id, "due_at": r.due_at.isoformat(), "status": r.status}


async def h_cancel_reminder(ctx: ToolContext, **kw) -> dict:
    from app.services.core import cancel_reminder
    r = await ctx.db.get(Reminder, kw["reminder_id"])
    if not r or r.user_id != ctx.user_id:
        raise ValueError("Reminder not found")
    await cancel_reminder(ctx.db, r)
    return {"id": r.id, "status": "cancelled"}


async def h_get_calendar_events(ctx: ToolContext, **kw) -> dict:
    rows = (await ctx.db.execute(select(Schedule).where(Schedule.user_id == ctx.user_id, Schedule.status == "active").order_by(Schedule.start_at))).scalars().all()
    return {"events": [{"id": s.id, "title": s.title, "start_at": s.start_at.isoformat(), "end_at": s.end_at.isoformat(), "source": s.source} for s in rows[: kw.get("limit", 50)]]}


async def h_create_calendar_event(ctx: ToolContext, **kw) -> dict:
    return await h_create_schedule(ctx, **kw)


async def h_update_calendar_event(ctx: ToolContext, **kw) -> dict:
    return await h_update_schedule(ctx, **{k: v for k, v in kw.items() if k != "event_id"} | {"schedule_id": kw["event_id"]})


async def h_delete_calendar_event(ctx: ToolContext, **kw) -> dict:
    return await h_cancel_schedule(ctx, **{"schedule_id": kw["event_id"]})


async def h_save_memory(ctx: ToolContext, **kw) -> dict:
    m = Memory(user_id=ctx.user_id, title=kw["title"], content=kw["content"], memory_type=kw.get("memory_type", "personal_context"), importance=kw.get("importance", 0.5), temporary=kw.get("temporary", False), source=ctx.channel, tags=json.dumps(kw.get("tags", [])))
    ctx.db.add(m)
    await audit(ctx.db, "memory.create", ctx.user_id, "memory", m.id, channel=ctx.channel)
    await ctx.db.commit()
    return {"id": m.id, "title": m.title, "memory_type": m.memory_type}


async def h_search_memory(ctx: ToolContext, **kw) -> dict:
    from app.services.core import search_memories
    rows = await search_memories(ctx.db, ctx.user_id, kw.get("query"), kw.get("memory_type"), kw.get("limit", 20))
    return {"memories": [{"id": m.id, "title": m.title, "content": m.content, "memory_type": m.memory_type} for m in rows]}


async def h_update_memory(ctx: ToolContext, **kw) -> dict:
    m = await ctx.db.get(Memory, kw["memory_id"])
    if not m or m.user_id != ctx.user_id:
        raise ValueError("Memory not found")
    for key in ("title", "content", "memory_type", "importance", "temporary"):
        if kw.get(key) is not None:
            setattr(m, key, kw[key])
    await audit(ctx.db, "memory.update", ctx.user_id, "memory", m.id, channel=ctx.channel)
    await ctx.db.commit()
    return {"id": m.id, "title": m.title}


async def h_delete_memory(ctx: ToolContext, **kw) -> dict:
    m = await ctx.db.get(Memory, kw["memory_id"])
    if not m or m.user_id != ctx.user_id:
        raise ValueError("Memory not found")
    await audit(ctx.db, "memory.delete", ctx.user_id, "memory", m.id, channel=ctx.channel)
    await ctx.db.delete(m)
    await ctx.db.commit()
    return {"id": kw["memory_id"], "deleted": True}


async def h_prepare_email(ctx: ToolContext, **kw) -> dict:
    body = kw.get("body", "")
    draft = f"To: {kw['to']}\nSubject: {kw['subject']}\n\n{body}"
    await create_notification(ctx.db, ctx.user_id, "Email draft prepared", draft[:400], category="draft", action_url="/approvals")
    await audit(ctx.db, "email.prepare", ctx.user_id, "draft", None, channel=ctx.channel, details={"to": kw["to"], "subject": kw["subject"]})
    return {"draft": draft, "status": "drafted", "note": "No email was sent. Approval is required to send."}


async def h_send_email(ctx: ToolContext, **kw) -> dict:
    from app.integrations.google import send_gmail_message
    return await send_gmail_message(ctx.db, ctx.user_id, kw["to"], kw["subject"], kw.get("body", ""))


async def h_send_whatsapp_message(ctx: ToolContext, **kw) -> dict:
    from app.integrations.whatsapp import send_text_message
    conn = (await ctx.db.execute(select(ToolConnection).where(ToolConnection.user_id == ctx.user_id, ToolConnection.provider == "whatsapp"))).scalar_one_or_none()
    meta = json.loads(conn.metadata_json or "{}") if conn and conn.metadata_json else {}
    if not conn or conn.status != "connected" or not meta.get("phone_number_id"):
        raise RuntimeError("WhatsApp is not connected")
    creds = json.loads(conn.credentials or "{}") if conn.credentials else {}
    return await send_text_message(meta["phone_number_id"], kw["to"], kw["body"], creds.get("access_token"))


async def h_deliver_notification(ctx: ToolContext, **kw) -> dict:
    n = await create_notification(ctx.db, ctx.user_id, kw["title"], kw.get("body", kw["title"]), category=kw.get("category", "message"))
    return {"id": n.id, "status": "created"}


async def h_search_web(ctx: ToolContext, **kw) -> dict:
    return {"results": [], "note": "Web search provider is not configured. Set SEARCH_API_KEY/SEARCH_PROVIDER to enable."}


async def h_search_documents(ctx: ToolContext, **kw) -> dict:
    return await h_search_memory(ctx, query=kw.get("query"), memory_type="document_knowledge")


async def h_get_current_datetime(ctx: ToolContext, **kw) -> dict:
    from app.core.time import to_local
    from app.models.entities import User
    user = await ctx.db.get(User, ctx.user_id)
    tz = user.timezone if user else "Asia/Karachi"
    now = to_local(utcnow(), tz)
    return {"iso": now.isoformat() if now else None, "timezone": tz, "weekday": now.strftime("%A") if now else None}


async def h_generate_daily_briefing(ctx: ToolContext, **kw) -> dict:
    from app.services.core import dashboard_stats
    stats = await dashboard_stats(ctx.db, ctx.user_id)
    lines = [f"Daily briefing for {to_local(utcnow(), 'Asia/Karachi').strftime('%A, %d %B')}.",
             f"{stats['stats']['open_tasks']} open tasks, {stats['stats']['pending_reminders']} pending reminders, {stats['stats']['pending_approvals']} approvals waiting."]
    lines.extend(stats["insights"])
    text = " ".join(lines)
    await create_notification(ctx.db, ctx.user_id, "Daily briefing", text, category="briefing")
    return {"briefing": text, "stats": stats["stats"]}


def build_registry() -> dict[str, ToolDefinition]:
    from datetime import datetime
    reg: dict[str, ToolDefinition] = {}
    def add(name, desc, fields, handler, risk="safe", approval=False, summary=None):
        reg[name] = ToolDefinition(name, desc, fields, handler, risk, approval, summary)

    add("create_task", "Create a new task", {"title": _t(str), "description": _opt(str), "due_at": _opt(datetime), "priority": _opt(str), "category": _opt(str), "recurrence": _opt(str), "estimated_minutes": _opt(int)}, h_create_task)
    add("get_tasks", "List user tasks", {"status": _opt(str), "query": _opt(str), "limit": _opt(int, 25)}, h_get_tasks)
    add("get_task", "Get one task by id", {"task_id": _t(str)}, h_get_task)
    add("update_task", "Update a task", {"task_id": _t(str), "title": _opt(str), "description": _opt(str), "status": _opt(str), "priority": _opt(str), "due_at": _opt(datetime)}, h_update_task)
    add("complete_task", "Mark a task completed", {"task_id": _t(str)}, h_complete_task)
    add("delete_task", "Delete a task permanently", {"task_id": _t(str)}, h_delete_task, risk="destructive", approval=True, summary="Delete task {task_id}")

    add("create_schedule", "Create a calendar schedule", {"title": _t(str), "start_at": _t(datetime), "end_at": _t(datetime), "description": _opt(str), "location": _opt(str), "recurrence": _opt(str)}, h_create_schedule)
    add("get_schedules", "List schedules", {"limit": _opt(int, 25)}, h_get_schedules)
    add("update_schedule", "Update a schedule", {"schedule_id": _t(str), "title": _opt(str), "start_at": _opt(datetime), "end_at": _opt(datetime), "location": _opt(str), "status": _opt(str)}, h_update_schedule)
    add("cancel_schedule", "Cancel a schedule", {"schedule_id": _t(str)}, h_cancel_schedule)

    add("create_reminder", "Create a one-time or recurring reminder", {"title": _t(str), "due_at": _t(datetime), "message": _opt(str), "task_id": _opt(str), "recurrence": _opt(str), "idempotency_key": _opt(str)}, h_create_reminder)
    add("get_reminders", "List reminders", {"limit": _opt(int, 25)}, h_get_reminders)
    add("update_reminder", "Update a reminder", {"reminder_id": _t(str), "title": _opt(str), "due_at": _opt(datetime), "message": _opt(str), "recurrence": _opt(str)}, h_update_reminder)
    add("snooze_reminder", "Snooze a reminder", {"reminder_id": _t(str), "minutes": _opt(int, 15)}, h_snooze_reminder)
    add("cancel_reminder", "Cancel a reminder", {"reminder_id": _t(str)}, h_cancel_reminder)

    add("get_calendar_events", "Get calendar events", {"limit": _opt(int, 50)}, h_get_calendar_events)
    add("create_calendar_event", "Create calendar event", {"title": _t(str), "start_at": _t(datetime), "end_at": _t(datetime), "location": _opt(str), "description": _opt(str)}, h_create_calendar_event)
    add("update_calendar_event", "Update calendar event", {"event_id": _t(str), "title": _opt(str), "start_at": _opt(datetime), "end_at": _opt(datetime), "location": _opt(str)}, h_update_calendar_event)
    add("delete_calendar_event", "Delete calendar event", {"event_id": _t(str)}, h_delete_calendar_event, risk="destructive", approval=True, summary="Delete calendar event {event_id}")

    add("save_memory", "Save a personal memory", {"title": _t(str), "content": _t(str), "memory_type": _opt(str), "importance": _opt(float), "temporary": _opt(bool), "tags": _opt(list)}, h_save_memory)
    add("search_memory", "Search personal memories", {"query": _opt(str), "memory_type": _opt(str), "limit": _opt(int, 20)}, h_search_memory)
    add("update_memory", "Update a memory", {"memory_id": _t(str), "title": _opt(str), "content": _opt(str), "importance": _opt(float)}, h_update_memory)
    add("delete_memory", "Delete a memory", {"memory_id": _t(str)}, h_delete_memory, risk="destructive", approval=True, summary="Delete memory {memory_id}")

    add("prepare_email", "Draft an email without sending", {"to": _t(str), "subject": _t(str), "body": _opt(str)}, h_prepare_email)
    add("send_email", "Send an email externally", {"to": _t(str), "subject": _t(str), "body": _t(str)}, h_send_email, risk="external", approval=True, summary="Send email to {to} — {subject}")
    add("send_whatsapp_message", "Send a WhatsApp message to another person", {"to": _t(str), "body": _t(str)}, h_send_whatsapp_message, risk="external", approval=True, summary="Send WhatsApp message to {to}")
    add("deliver_notification", "Deliver an in-app notification", {"title": _t(str), "body": _opt(str), "category": _opt(str)}, h_deliver_notification)

    add("search_web", "Search the web", {"query": _t(str)}, h_search_web)
    add("search_documents", "Search document knowledge", {"query": _t(str)}, h_search_documents)
    add("get_current_datetime", "Get current local date/time", {}, h_get_current_datetime)
    add("generate_daily_briefing", "Generate and deliver a daily briefing", {}, h_generate_daily_briefing)
    return reg


REGISTRY = build_registry()


async def execute_tool(ctx: ToolContext, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Validate arguments, enforce approval, execute and audit a tool call.

    Returns either {'status': 'executed', 'result': ...} or
    {'status': 'approval_required', 'approval': ...}.
    """
    tool = REGISTRY.get(name)
    if not tool:
        raise ValueError(f"Unknown tool: {name}")
    validated = tool.validate(arguments)
    digest = payload_hash(name, validated)
    if tool.approval_required:
        pending = (await ctx.db.execute(
            select(ApprovalRequest).where(
                ApprovalRequest.user_id == ctx.user_id,
                ApprovalRequest.action_type == name,
                ApprovalRequest.payload_hash == digest,
                ApprovalRequest.status == "pending",
            )
        )).scalar_one_or_none()
        if pending:
            approval = pending
        else:
            summary = (tool.summary or name).format(**validated)
            approval = ApprovalRequest(
                user_id=ctx.user_id,
                conversation_id=ctx.conversation_id,
                action_type=name,
                payload=json.dumps(validated, sort_keys=True, default=str),
                payload_hash=digest,
                summary=summary[:400],
                risk_category=tool.risk,
                expires_at=utcnow() + timedelta(hours=24),
            )
            ctx.db.add(approval)
            await audit(ctx.db, "approval.request", ctx.user_id, "approval", approval.id, channel=ctx.channel, details={"action_type": name, "payload_hash": digest})
            await ctx.db.commit()
            await ctx.db.refresh(approval)
        await create_notification(ctx.db, ctx.user_id, "Approval required", approval.summary, category="approval", action_url="/approvals", dedupe_key=f"approval:{approval.id}")
        return {
            "status": "approval_required",
            "approval": {
                "id": approval.id, "action_type": approval.action_type, "summary": approval.summary,
                "payload": json.loads(approval.payload), "payload_hash": approval.payload_hash,
                "risk_category": approval.risk_category,
                "expires_at": approval.expires_at.isoformat(), "status": approval.status,
            },
        }
    try:
        result = await tool.handler(ctx, **validated)
        await audit(ctx.db, f"tool.{name}", ctx.user_id, "tool", None, channel=ctx.channel, details={"arguments": validated, "result": result})
        await ctx.db.commit()
        return {"status": "executed", "tool": name, "result": result}
    except Exception as exc:  # noqa: BLE001
        await audit(ctx.db, f"tool.{name}", ctx.user_id, "tool", None, channel=ctx.channel, status="failed", details={"arguments": validated}, error=str(exc))
        await ctx.db.commit()
        return {"status": "error", "tool": name, "error": str(exc)}
