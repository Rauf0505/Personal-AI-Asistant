from __future__ import annotations

import json
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.time import ensure_utc, utcnow
from app.models.entities import ApprovalRequest
from app.services.audit import audit
from app.tools.registry import REGISTRY, ToolContext, execute_tool, payload_hash


async def resolve_approval(
    db: AsyncSession,
    approval: ApprovalRequest,
    decision: str,
    user_id: str,
    edited_payload: dict | None = None,
    channel: str = "web",
) -> dict:
    if approval.user_id != user_id:
        raise HTTPException(404, "Approval not found")
    if approval.status != "pending":
        raise HTTPException(409, f"Approval is already {approval.status}")
    if ensure_utc(approval.expires_at) <= utcnow():
        approval.status = "expired"
        approval.resolved_at = utcnow()
        await db.commit()
        raise HTTPException(410, "Approval has expired")

    if decision == "reject":
        approval.status = "rejected"
        approval.resolved_at = utcnow()
        approval.result = "Rejected by user"
        await audit(db, "approval.reject", user_id, "approval", approval.id, channel=channel, details={"action_type": approval.action_type})
        await db.commit()
        return {"id": approval.id, "status": "rejected"}

    if decision == "edit":
        if edited_payload is None:
            raise HTTPException(400, "edited_payload is required")
        tool = REGISTRY.get(approval.action_type)
        if not tool:
            raise HTTPException(400, "Unknown action type")
        validated = tool.validate(edited_payload)
        approval.payload = json.dumps(validated, sort_keys=True, default=str)
        approval.payload_hash = payload_hash(approval.action_type, validated)
        approval.summary = (tool.summary or approval.action_type).format(**validated)[:400]
        await audit(db, "approval.edit", user_id, "approval", approval.id, channel=channel, details={"new_payload": validated})
        await db.commit()
        return {"id": approval.id, "status": "pending", "summary": approval.summary, "payload": validated}

    if decision != "approve":
        raise HTTPException(400, "Invalid decision")

    # Revalidate exact payload hash and execute the original tool with the exact payload.
    current_payload = json.loads(approval.payload)
    if payload_hash(approval.action_type, current_payload) != approval.payload_hash:
        raise HTTPException(409, "Approval payload was altered; refusing execution")
    tool = REGISTRY.get(approval.action_type)
    if not tool or not tool.approval_required:
        raise HTTPException(400, "Action is not an approvable tool")
    ctx = ToolContext(db, user_id, channel=channel, conversation_id=approval.conversation_id)
    try:
        output = await tool.handler(ctx, **tool.validate(current_payload))
        approval.status = "executed"
        approval.result = json.dumps(output, default=str)
    except Exception as exc:  # noqa: BLE001
        approval.status = "failed"
        approval.result = str(exc)[:1000]
        await audit(db, "approval.execute_failed", user_id, "approval", approval.id, channel=channel, error=str(exc))
        await db.commit()
        raise HTTPException(502, f"Approved action failed: {exc}") from exc
    approval.resolved_at = utcnow()
    await audit(db, "approval.execute", user_id, "approval", approval.id, channel=channel, details={"action_type": approval.action_type, "result": output})
    await db.commit()
    return {"id": approval.id, "status": "executed", "result": output}
