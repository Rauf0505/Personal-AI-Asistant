from __future__ import annotations

import json
from typing import Any
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import AuditLog


async def audit(
    db: AsyncSession,
    action: str,
    user_id: str | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    channel: str = "web",
    status: str = "success",
    details: Any = None,
    error: str | None = None,
    commit: bool = False,
) -> AuditLog:
    entry = AuditLog(
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        channel=channel,
        status=status,
        details=json.dumps(details, default=str) if details is not None else None,
        error=error,
    )
    db.add(entry)
    if commit:
        await db.commit()
    else:
        await db.flush()
    return entry
