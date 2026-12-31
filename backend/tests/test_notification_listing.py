from app.db.session import AsyncSessionLocal
from app.models.entities import Notification, NotificationDelivery


async def test_notifications_include_delivery_history(client, auth):
    user = (await client.get("/api/auth/me", headers=auth)).json()
    async with AsyncSessionLocal() as db:
        notification = Notification(user_id=user["id"], title="Reminder", body="Check in")
        db.add(notification)
        await db.flush()
        db.add(NotificationDelivery(notification_id=notification.id, channel="in_app", status="sent", attempts=1))
        await db.commit()

    response = await client.get("/api/notifications", headers=auth)
    assert response.status_code == 200
    assert response.json()[0]["deliveries"][0]["channel"] == "in_app"
