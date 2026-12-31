from __future__ import annotations

import json
from datetime import datetime, timedelta
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import parse_json
from app.core.time import as_utc, utcnow
from app.models.entities import Notification, NotificationDelivery, Reminder, ToolConnection, User
from app.services.audit import audit


async def dispatch_delivery(db: AsyncSession, delivery: NotificationDelivery) -> None:
    """Attempt a single delivery. In-app always succeeds; WhatsApp requires a verified connection."""
    notification = await db.get(Notification, delivery.notification_id)
    if notification is None:
        delivery.status = "skipped"
        delivery.last_error = "Notification no longer exists"
        return
    delivery.attempts += 1
    try:
        if delivery.channel == "in_app":
            delivery.status = "sent"
            delivery.sent_at = utcnow()
            delivery.external_id = notification.id
            return
        if delivery.channel == "whatsapp":
            conn_result = await db.execute(
                select(ToolConnection).where(
                    ToolConnection.user_id == notification.user_id,
                    ToolConnection.provider == "whatsapp",
                )
            )
            connection = conn_result.scalar_one_or_none()
            meta = parse_json(connection.metadata_json, {}) if connection else {}
            if not connection or connection.status != "connected" or not meta.get("phone_number_id"):
                raise RuntimeError("WhatsApp is not connected")
            from app.integrations.whatsapp import send_text_message

            destination = meta.get("notification_to_number") or settings.whatsapp_notification_to
            if not destination:
                raise RuntimeError("No destination WhatsApp number configured for notifications")
            creds = parse_json(connection.credentials, {})
            result = await send_text_message(meta["phone_number_id"], destination, notification.body, creds.get("access_token"))
            delivery.external_id = result.get("messages", [{}])[0].get("id")
            delivery.status = "sent"
            delivery.sent_at = utcnow()
            return
        if delivery.channel == "web_push":
            # Web push requires configured VAPID keys; skipped cleanly otherwise.
            raise RuntimeError("Web push is not configured on this deployment")
        raise RuntimeError(f"Unsupported channel: {delivery.channel}")
    except Exception as exc:  # noqa: BLE001 - recorded for retry and surfaced in UI
        delivery.last_error = str(exc)[:500]
        if delivery.attempts >= delivery.max_attempts:
            delivery.status = "failed"
            delivery.next_attempt_at = None
            if notification.reminder_id:
                reminder = await db.get(Reminder, notification.reminder_id)
                if reminder:
                    reminder.last_error = f"{delivery.channel}: {delivery.last_error}"
        else:
            delivery.status = "pending"
            delay = 2 ** (delivery.attempts - 1)
            delivery.next_attempt_at = utcnow() + timedelta(minutes=delay)
        await audit(
            db,
            "notification.delivery_failed",
            user_id=notification.user_id,
            resource_type="notification_delivery",
            resource_id=delivery.id,
            status="failed",
            details={"channel": delivery.channel, "attempt": delivery.attempts},
            error=delivery.last_error,
        )


async def process_due_deliveries(db: AsyncSession) -> int:
    now = utcnow()
    rows = await db.execute(
        select(NotificationDelivery).where(
            NotificationDelivery.status == "pending",
            (NotificationDelivery.next_attempt_at.is_(None)) | (NotificationDelivery.next_attempt_at <= now),
        ).limit(50)
    )
    deliveries = rows.scalars().all()
    for delivery in deliveries:
        await dispatch_delivery(db, delivery)
    if deliveries:
        await db.commit()
    return len(deliveries)


async def create_notification(
    db: AsyncSession,
    user_id: str,
    title: str,
    body: str,
    channels: list[str] | None = None,
    category: str = "reminder",
    reminder_id: str | None = None,
    dedupe_key: str | None = None,
    action_url: str | None = None,
    commit: bool = True,
) -> Notification:
    if dedupe_key:
        existing = await db.execute(select(Notification).where(Notification.dedupe_key == dedupe_key))
        found = existing.scalar_one_or_none()
        if found:
            return found
    notification = Notification(
        user_id=user_id,
        title=title,
        body=body,
        category=category,
        reminder_id=reminder_id,
        dedupe_key=dedupe_key,
        action_url=action_url,
    )
    db.add(notification)
    await db.flush()
    user = await db.get(User, user_id)
    prefs = parse_json(user.notification_preferences, {"in_app": True}) if user else {"in_app": True}
    channel_list = channels or ["in_app"]
    for channel in channel_list:
        if channel == "whatsapp" and not prefs.get("whatsapp", False):
            continue
        db.add(NotificationDelivery(notification_id=notification.id, channel=channel))
    if commit:
        await db.commit()
    return notification
