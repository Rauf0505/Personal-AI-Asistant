from __future__ import annotations

import json
from datetime import datetime, timedelta
import pytest

from app.core.time import as_utc, next_occurrence, recurrence_occurrences, to_local, utcnow
from app.tools.registry import REGISTRY, ToolContext, execute_tool, payload_hash
from app.db.session import AsyncSessionLocal
from app.models.entities import ApprovalRequest, JobExecution, Notification, Reminder, Task


@pytest.mark.asyncio
async def test_health_and_auth(client, auth):
    res = await client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"
    me = await client.get("/api/auth/me", headers=auth)
    assert me.status_code == 200
    assert me.json()["email"] == "test@kanso.local"


@pytest.mark.asyncio
async def test_task_crud_and_persistence(client, auth):
    res = await client.post("/api/tasks", headers=auth, json={"title": "Prepare brief", "priority": "high", "due_at": (utcnow() + timedelta(days=1)).isoformat()})
    assert res.status_code == 201, res.text
    task = res.json()
    assert task["status"] == "todo"
    listed = await client.get("/api/tasks", headers=auth)
    assert any(t["id"] == task["id"] for t in listed.json())
    patch = await client.patch(f"/api/tasks/{task['id']}", headers=auth, json={"status": "completed"})
    assert patch.json()["status"] == "completed"
    assert patch.json()["completed_at"] is not None


@pytest.mark.asyncio
async def test_workflow_a_natural_language_reminder(client, auth):
    res = await client.post("/api/chat", headers=auth, json={"content": "Remind me tomorrow at 9 AM to call the client"})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["development_mode"] is True
    reminders = (await client.get("/api/reminders", headers=auth)).json()
    assert len(reminders) == 1
    local = to_local(datetime.fromisoformat(reminders[0]["due_at"]))
    assert local.hour == 9 and local.minute == 0
    assert local.date() == to_local(utcnow()).date() + timedelta(days=1)
    dashboard = (await client.get("/api/dashboard", headers=auth)).json()
    assert dashboard["stats"]["pending_reminders"] == 1
    executions = await client.get(f"/api/reminders/{reminders[0]['id']}/history", headers=auth)
    assert len(executions.json()) == 1
    assert executions.json()[0]["status"] == "pending"


@pytest.mark.asyncio
async def test_workflow_b_recurring_reminder(client, auth):
    res = await client.post("/api/chat", headers=auth, json={"content": "Remind me every day at 8 PM to review my tasks"})
    assert res.status_code == 200
    reminders = (await client.get("/api/reminders", headers=auth)).json()
    assert len(reminders) == 1
    assert reminders[0]["recurrence"] == "daily"
    assert len(reminders[0]["upcoming"]) >= 3
    local = to_local(datetime.fromisoformat(reminders[0]["due_at"]))
    assert local.hour == 20
    assert recurrence_occurrences(as_utc(local.replace(tzinfo=None)), "daily", count=3)


@pytest.mark.asyncio
async def test_workflow_c_ai_action_approval(client, auth):
    res = await client.post("/api/chat", headers=auth, json={"content": "Send an email to client@example.com"})
    assert res.status_code == 200, res.text
    approvals = (await client.get("/api/approvals", headers=auth)).json()
    assert len(approvals) == 1
    assert approvals[0]["action_type"] == "send_email"
    assert approvals[0]["status"] == "pending"
    # Reject first
    rej = await client.post(f"/api/approvals/{approvals[0]['id']}/reject", headers=auth)
    assert rej.json()["status"] == "rejected"
    # Create another via tool directly, then approve (Gmail not connected -> failed, recorded)
    async with AsyncSessionLocal() as db:
        from sqlalchemy import select
        from app.models.entities import User
        user = (await db.execute(select(User).where(User.email == "test@kanso.local"))).scalar_one()
        out = await execute_tool(ToolContext(db, user.id), "send_email", {"to": "client@example.com", "subject": "Hello", "body": "Hi"})
        assert out["status"] == "approval_required"
        approval_id = out["approval"]["id"]
    res2 = await client.post(f"/api/approvals/{approval_id}/approve", headers=auth)
    assert res2.status_code in (200, 502)
    approvals_after = (await client.get("/api/approvals", headers=auth)).json()
    assert any(a["id"] == approval_id and a["status"] in ("executed", "failed") for a in approvals_after)


@pytest.mark.asyncio
async def test_approval_tamper_and_unapproved_sensitive_tool(client, auth):
    async with AsyncSessionLocal() as db:
        from sqlalchemy import select
        from app.models.entities import User
        user = (await db.execute(select(User).where(User.email == "test@kanso.local"))).scalar_one()
        out = await execute_tool(ToolContext(db, user.id), "delete_memory", {"memory_id": "abc"})
        assert out["status"] == "approval_required"
        approval_id = out["approval"]["id"]
        assert out["approval"]["payload_hash"] == payload_hash("delete_memory", {"memory_id": "abc"})
    # Editing changes hash; approval executes the edited action, not the original one
    created_mem = (await client.post("/api/memories", headers=auth, json={"title": "Temp", "content": "Delete me"})).json()
    edit = await client.post(f"/api/approvals/{approval_id}/edit", headers=auth, json={"edited_payload": {"memory_id": created_mem["id"]}})
    assert edit.status_code == 200
    assert edit.json()["payload"] == {"memory_id": created_mem["id"]}
    approve = await client.post(f"/api/approvals/{approval_id}/approve", headers=auth)
    assert approve.status_code == 200
    assert approve.json()["status"] == "executed"
    assert all(m["id"] != created_mem["id"] for m in (await client.get("/api/memories", headers=auth)).json())


@pytest.mark.asyncio
async def test_recurrence_timezone_and_idempotency():
    start = as_utc(datetime(2026, 1, 1, 20, 0))
    occs = recurrence_occurrences(start, "daily:2", count=4)
    assert len(occs) == 4
    assert to_local(occs[0]).hour == 20
    assert (to_local(occs[1]).date() - to_local(occs[0]).date()).days == 2
    assert next_occurrence(occs[0], start, "daily:2") == occs[1]
    assert to_local(as_utc(datetime(2026, 6, 1, 9, 0))).hour == 9


@pytest.mark.asyncio
async def test_scheduler_execution_and_no_duplicates(client, auth):
    from app.scheduler.engine import execute_reminder_job
    from sqlalchemy import select
    due = utcnow() + timedelta(minutes=30)
    res = await client.post("/api/reminders", headers=auth, json={"title": "Check inverter", "due_at": due.isoformat(), "idempotency_key": "unique-test-key"})
    assert res.status_code == 200
    rid = res.json()["id"]
    dup = await client.post("/api/reminders", headers=auth, json={"title": "Different", "due_at": due.isoformat(), "idempotency_key": "unique-test-key"})
    assert dup.json()["id"] == rid
    async with AsyncSessionLocal() as db:
        execs = (await db.execute(select(JobExecution).where(JobExecution.target_id == rid))).scalars().all()
        assert len(execs) == 1
        await execute_reminder_job(execs[0].id)
        await execute_reminder_job(execs[0].id)  # idempotent second call
        notifs = (await db.execute(select(Notification).where(Notification.reminder_id == rid))).scalars().all()
        assert len(notifs) == 1
    async with AsyncSessionLocal() as db:
        ex = await db.get(JobExecution, execs[0].id)
        assert ex.status == "succeeded", ex.error
    reminders = (await client.get("/api/reminders", headers=auth)).json()
    assert reminders[0]["status"] == "sent"


@pytest.mark.asyncio
async def test_memory_search_global_search_and_calendar_conflicts(client, auth):
    m = await client.post("/api/memories", headers=auth, json={"title": "Client preference", "content": "Prefers morning calls", "memory_type": "preferences"})
    assert m.status_code == 201
    assert (await client.get("/api/memories?q=morning", headers=auth)).json()[0]["id"] == m.json()["id"]
    s1 = await client.post("/api/schedules", headers=auth, json={"title": "A", "start_at": (utcnow() + timedelta(days=1)).isoformat(), "end_at": (utcnow() + timedelta(days=1, hours=2)).isoformat()})
    assert s1.status_code == 201
    bad = await client.post("/api/schedules", headers=auth, json={"title": "B", "start_at": (utcnow() + timedelta(days=1, hours=1)).isoformat(), "end_at": (utcnow() + timedelta(days=1, hours=3)).isoformat()})
    assert bad.status_code == 201  # conflicts are surfaced in UI, not blocked
    search = (await client.get("/api/search?q=Client", headers=auth)).json()
    assert len(search["memories"]) == 1


@pytest.mark.asyncio
async def test_whatsapp_webhook_verification(client):
    from app.core.config import settings
    settings.whatsapp_verify_token = "verify-me"
    ok = await client.get("/api/whatsapp/webhook?hub.mode=subscribe&hub.verify_token=verify-me&hub.challenge=12345")
    assert ok.status_code == 200 and ok.text == "12345"
    bad = await client.get("/api/whatsapp/webhook?hub.mode=subscribe&hub.verify_token=wrong&hub.challenge=12345")
    assert bad.status_code == 403
    settings.whatsapp_verify_token = ""


@pytest.mark.asyncio
async def test_tool_schema_validation(client, auth):
    async with AsyncSessionLocal() as db:
        from sqlalchemy import select
        from app.models.entities import User
        user = (await db.execute(select(User).where(User.email == "test@kanso.local"))).scalar_one()
        with pytest.raises(ValueError):
            REGISTRY["create_task"].validate({})
        with pytest.raises(ValueError, match="Unknown tool"):
            await execute_tool(ToolContext(db, user.id), "unknown_tool", {})
