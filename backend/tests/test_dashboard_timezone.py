from datetime import datetime, timezone

from app.db.session import AsyncSessionLocal
from app.models.entities import Task


async def test_today_uses_owner_timezone(client, auth, monkeypatch):
    monkeypatch.setattr("app.services.core.utcnow", lambda: datetime(2026, 1, 1, 22, tzinfo=timezone.utc))
    user = (await client.get("/api/auth/me", headers=auth)).json()
    async with AsyncSessionLocal() as db:
        db.add_all([
            Task(user_id=user["id"], title="Local tomorrow", due_at=datetime(2026, 1, 1, 23, tzinfo=timezone.utc)),
            Task(user_id=user["id"], title="Local yesterday", due_at=datetime(2026, 1, 1, 1, tzinfo=timezone.utc)),
        ])
        await db.commit()
    response = await client.get("/api/dashboard", headers=auth)
    assert response.status_code == 200
    assert [task["title"] for task in response.json()["today_tasks"]] == ["Local tomorrow"]
