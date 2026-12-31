from sqlalchemy import select

from app.agents.providers import OpenAIProvider, get_user_provider
from app.db.session import AsyncSessionLocal
from app.models.entities import ToolConnection


async def test_connect_select_and_disconnect_ai_provider(client, auth, monkeypatch):
    async def fake_models(provider, key):
        assert provider == "groq"
        assert key == "test-provider-secret"
        return [{"id": "example-chat", "name": "Example chat"}]

    monkeypatch.setattr("app.api.ai_connections.discover_models", fake_models)
    response = await client.post("/api/ai-providers/groq/connect", headers=auth, json={"api_key": "test-provider-secret"})
    assert response.status_code == 200
    assert "test-provider-secret" not in response.text
    response = await client.post("/api/ai-providers/groq/select", headers=auth, json={"model": "example-chat"})
    assert response.status_code == 200
    me = (await client.get("/api/auth/me", headers=auth)).json()
    async with AsyncSessionLocal() as db:
        row = (await db.execute(select(ToolConnection).where(ToolConnection.user_id == me["id"], ToolConnection.provider == "ai:groq"))).scalar_one()
        assert "test-provider-secret" not in row.credentials
        provider = await get_user_provider(db, me["id"])
        assert provider.name == "groq"
        assert provider.model == "example-chat"
    listed = await client.get("/api/ai-providers", headers=auth)
    assert "test-provider-secret" not in listed.text
    assert next(item for item in listed.json() if item["id"] == "groq")["active"]
    async def fake_complete(self, messages, tools=True):
        assert self.model == "example-chat"
        assert self.name == "groq"
        return {"content": "Connected model replied.", "tool_calls": [], "provider": "groq:example-chat", "tokens": None}

    monkeypatch.setattr(OpenAIProvider, "complete", fake_complete)
    chat = await client.post("/api/chat", headers=auth, json={"content": "Hello"})
    assert chat.status_code == 200
    assert chat.json()["message"]["content"] == "Connected model replied."
    assert chat.json()["development_mode"] is False
    assert (await client.delete("/api/ai-providers/groq", headers=auth)).status_code == 200


async def test_reject_unknown_provider(client, auth):
    response = await client.post("/api/ai-providers/unknown/connect", headers=auth, json={"api_key": "example"})
    assert response.status_code == 400


async def test_reject_malformed_provider_key(client, auth):
    response = await client.post("/api/ai-providers/groq/connect", headers=auth, json={"api_key": "bad\nkey"})
    assert response.status_code == 400


def test_production_key_file_persists(tmp_path, monkeypatch):
    from app.core.config import settings
    from app.integrations.ai_providers import encrypt_key, decrypt_key
    key_file = tmp_path / "credentials" / "ai.key"
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "ai_credentials_encryption_key", "")
    monkeypatch.setattr(settings, "ai_credentials_key_file", str(key_file))
    encrypted = encrypt_key("sample-secret")
    assert key_file.is_file()
    assert decrypt_key(encrypted) == "sample-secret"
    assert "sample-secret" not in encrypted
