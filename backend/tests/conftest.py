import os
import tempfile
from pathlib import Path

os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{Path(tempfile.gettempdir()) / 'kanso_test.db'}"
os.environ["SYNC_DATABASE_URL"] = f"sqlite:///{Path(tempfile.gettempdir()) / 'kanso_test.db'}"
os.environ["AI_PROVIDER"] = "development"
os.environ["AI_API_KEY"] = ""

import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from app.main import app  # noqa: E402
from app.db.session import init_db, async_engine  # noqa: E402
from app.core.config import settings  # noqa: E402

settings.ai_api_key = ""


@pytest.fixture
async def client():
    db_file = Path(tempfile.gettempdir()) / "kanso_test.db"
    if db_file.exists():
        db_file.unlink()
    await init_db()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    await async_engine.dispose()


@pytest.fixture
async def auth(client):
    res = await client.post("/api/auth/register", json={"email": "test@kanso.local", "password": "password123", "full_name": "Test User"})
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
