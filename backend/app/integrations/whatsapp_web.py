"""Manage a private local WhatsApp Web bridge for each application user."""
from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys
from uuid import UUID

import httpx

ROOT = Path(__file__).resolve().parents[3]
BRIDGE = Path(os.environ.get("WHATSAPP_BRIDGE_PATH", ROOT / "frontend" / "whatsapp_client.js")).resolve()
SESSION_ROOT = Path(os.environ.get("WHATSAPP_SESSION_ROOT", ROOT / "backend" / ".local-data" / "whatsapp")).resolve()
_managers: dict[str, "WhatsAppWebManager"] = {}
_locks: dict[str, asyncio.Lock] = {}


class WhatsAppWebManager:
    def __init__(self, user_id: str):
        self.user_id = str(UUID(user_id))
        self.token = secrets.token_urlsafe(32)
        self.process: asyncio.subprocess.Process | None = None
        self.port: int | None = None

    @property
    def session_path(self) -> Path:
        path = (SESSION_ROOT / self.user_id).resolve()
        if path.parent != SESSION_ROOT:
            raise ValueError("Invalid WhatsApp session path")
        return path

    def has_saved_session(self) -> bool:
        try:
            data = json.loads((self.session_path / "creds.json").read_text(encoding="utf-8"))
            return bool(data.get("registered") and data.get("me"))
        except (OSError, ValueError, TypeError, AttributeError):
            return False

    async def start(self) -> dict:
        if self.process and self.process.returncode is None:
            return await self.get_status()
        node = shutil.which("node")
        if not node or not BRIDGE.exists() or not (BRIDGE.parent / "node_modules" / "@whiskeysockets" / "baileys").exists():
            return {"status": "error", "error": "WhatsApp QR support requires Node.js and the frontend dependencies. Run npm install in frontend and try again."}
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        env = os.environ.copy()
        env.update(PORT=str(self.port), WHATSAPP_BRIDGE_TOKEN=self.token, WHATSAPP_SESSION_PATH=str(self.session_path))
        options = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
        try:
            self.process = await asyncio.create_subprocess_exec(node, str(BRIDGE), cwd=str(BRIDGE.parent), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **options)
        except OSError:
            return {"status": "error", "error": "Could not start the WhatsApp connection service."}
        for _ in range(30):
            status = await self.get_status()
            if status.get("status") in ("qr_ready", "connected", "error"):
                return status
            await asyncio.sleep(0.5)
        return {"status": "waiting"}

    async def get_status(self) -> dict:
        if not self.process or self.port is None:
            return {"status": "saved" if self.has_saved_session() else "disconnected"}
        if self.process.returncode is not None:
            return {"status": "error", "error": "The WhatsApp connection service stopped. Try connecting again."}
        try:
            async with httpx.AsyncClient(timeout=2, trust_env=False) as client:
                response = await client.get(f"http://127.0.0.1:{self.port}/api/status", headers={"Authorization": f"Bearer {self.token}"})
                response.raise_for_status()
                return response.json()
        except httpx.HTTPStatusError:
            return {"status": "error", "error": "The local WhatsApp connection service rejected the request. Reset pairing and try again."}
        except httpx.TimeoutException:
            return {"status": "error", "error": "The local WhatsApp connection service did not respond. Reset pairing and try again."}
        except httpx.RequestError:
            return {"status": "waiting"}

    async def disconnect(self) -> dict:
        if self.process and self.process.returncode is None and self.port:
            try:
                async with httpx.AsyncClient(timeout=10, trust_env=False) as client:
                    response = await client.post(f"http://127.0.0.1:{self.port}/api/disconnect", headers={"Authorization": f"Bearer {self.token}"})
                    response.raise_for_status()
                    unlinked = response.json().get("unlinked") is True
            except (httpx.HTTPError, ValueError, AttributeError):
                return {"status": "error", "error": "Could not disconnect the linked device. Try again."}
            await self.close()
            if self.has_saved_session() and not unlinked:
                return {"status": "error", "error": "Reconnect first so WhatsApp can unlink this device."}
            # Explicit disconnect removes only this UUID's local credentials.
            # The resolved path is constrained to the configured session root.
            if self.session_path.exists():
                try:
                    shutil.rmtree(self.session_path)
                except OSError:
                    return {"status": "error", "error": "WhatsApp was unlinked, but local session files could not be removed."}
        elif self.has_saved_session():
            return {"status": "error", "error": "Reconnect first so WhatsApp can unlink this device."}
        return {"status": "disconnected"}

    async def close(self):
        if self.process and self.process.returncode is None:
            self.process.terminate()
            try:
                await asyncio.wait_for(self.process.wait(), timeout=5)
            except asyncio.TimeoutError:
                self.process.kill()
                await self.process.wait()


async def start_whatsapp_web(user_id: str) -> dict:
    async with _locks.setdefault(user_id, asyncio.Lock()):
        manager = _managers.setdefault(user_id, WhatsAppWebManager(user_id))
        return await manager.start()


async def get_whatsapp_web_status(user_id: str) -> dict:
    manager = _managers.get(user_id)
    return await (manager or WhatsAppWebManager(user_id)).get_status()


async def disconnect_whatsapp_web(user_id: str) -> dict:
    async with _locks.setdefault(user_id, asyncio.Lock()):
        manager = _managers.get(user_id)
        if not manager:
            return await WhatsAppWebManager(user_id).disconnect()
        result = await manager.disconnect()
        if result["status"] == "disconnected":
            _managers.pop(user_id, None)
        return result


async def close_all():
    await asyncio.gather(*(manager.close() for manager in _managers.values()), return_exceptions=True)
    _managers.clear()
