import json
import httpx
from uuid import uuid4

from app.integrations import whatsapp_web


async def test_saved_pairing_is_distinct_from_a_live_connection(tmp_path, monkeypatch):
    monkeypatch.setattr(whatsapp_web, "SESSION_ROOT", tmp_path.resolve())
    user_id = str(uuid4())
    path = tmp_path / user_id
    path.mkdir()
    (path / "creds.json").write_text(json.dumps({"registered": True, "me": {"id": "test"}}), encoding="utf-8")
    assert (await whatsapp_web.get_whatsapp_web_status(user_id))["status"] == "saved"
    result = await whatsapp_web.disconnect_whatsapp_web(user_id)
    assert result["status"] == "error"
    assert (path / "creds.json").exists()


async def test_unpaired_session_is_not_reported_as_saved(tmp_path, monkeypatch):
    monkeypatch.setattr(whatsapp_web, "SESSION_ROOT", tmp_path.resolve())
    user_id = str(uuid4())
    path = tmp_path / user_id
    path.mkdir()
    (path / "creds.json").write_text(json.dumps({"registered": False}), encoding="utf-8")
    assert (await whatsapp_web.get_whatsapp_web_status(user_id))["status"] == "disconnected"


async def test_disconnect_unlinks_then_removes_only_its_session(tmp_path, monkeypatch):
    monkeypatch.setattr(whatsapp_web, "SESSION_ROOT", tmp_path.resolve())
    user_id = str(uuid4())
    path = tmp_path / user_id
    path.mkdir()
    (path / "creds.json").write_text(json.dumps({"registered": True, "me": {"id": "test"}}), encoding="utf-8")
    untouched = tmp_path / "unrelated"
    untouched.mkdir()
    (untouched / "keep.txt").write_text("keep", encoding="utf-8")
    manager = whatsapp_web.WhatsAppWebManager(user_id)
    class Process:
        returncode = None
        def terminate(self):
            self.returncode = 0
        async def wait(self):
            return 0
    manager.process = Process()
    manager.port = 12345
    async def handle(request):
        assert request.method == "POST"
        assert request.url.path == "/api/disconnect"
        assert request.headers["authorization"] == f"Bearer {manager.token}"
        return httpx.Response(200, json={"status": "disconnected", "unlinked": True})
    real_client = httpx.AsyncClient
    monkeypatch.setattr(whatsapp_web.httpx, "AsyncClient", lambda **kwargs: real_client(transport=httpx.MockTransport(handle), **kwargs))
    assert (await manager.disconnect())["status"] == "disconnected"
    assert not path.exists()
    assert (untouched / "keep.txt").read_text(encoding="utf-8") == "keep"
