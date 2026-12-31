"""Manage a private local WhatsApp Web bridge for each application user."""
from __future__ import annotations

import asyncio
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
BRIDGE = ROOT / "frontend" / "whatsapp_client.js"
SESSION_ROOT = ROOT / "backend" / ".local-data" / "whatsapp"
_managers: dict[str, "WhatsAppWebManager"] = {}
_locks: dict[str, asyncio.Lock] = {}


class WhatsAppWebManager:
    def __init__(self, user_id: str):
        self.user_id = str(UUID(user_id))
        self.token = secrets.token_urlsafe(32)
        self.process: asyncio.subprocess.Process | None = None
        self.port: int | None = None

    async def start(self) -> dict:
        if self.process and self.process.returncode is None:
            return await self.get_status()
        node = shutil.which("node")
        if not node or not BRIDGE.exists() or not (ROOT / "frontend" / "node_modules" / "@whiskeysockets" / "baileys").exists():
            return {"status": "error", "error": "WhatsApp QR support requires Node.js and the frontend dependencies. Run npm install in frontend and try again."}
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        env = os.environ.copy()
        env.update(PORT=str(self.port), WHATSAPP_BRIDGE_TOKEN=self.token, WHATSAPP_SESSION_PATH=str(SESSION_ROOT / self.user_id))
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
            return {"status": "disconnected"}
        if self.process.returncode is not None:
            return {"status": "error", "error": "The WhatsApp connection service stopped. Try connecting again."}
        try:
            async with httpx.AsyncClient(timeout=2, trust_env=False) as client:
                response = await client.get(f"http://127.0.0.1:{self.port}/api/status", headers={"Authorization": f"Bearer {self.token}"})
                response.raise_for_status()
                return response.json()
        except httpx.HTTPError:
            return {"status": "waiting"}

    async def disconnect(self) -> dict:
        if self.process and self.process.returncode is None and self.port:
            try:
                async with httpx.AsyncClient(timeout=10, trust_env=False) as client:
                    response = await client.post(f"http://127.0.0.1:{self.port}/api/disconnect", headers={"Authorization": f"Bearer {self.token}"})
                    response.raise_for_status()
            except httpx.HTTPError:
                return {"status": "error", "error": "Could not disconnect the linked device. Try again."}
            await self.close()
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
    return await manager.get_status() if manager else {"status": "disconnected"}


async def disconnect_whatsapp_web(user_id: str) -> dict:
    async with _locks.setdefault(user_id, asyncio.Lock()):
        manager = _managers.get(user_id)
        if not manager:
            return {"status": "disconnected"}
        result = await manager.disconnect()
        if result["status"] == "disconnected":
            _managers.pop(user_id, None)
        return result


async def close_all():
    await asyncio.gather(*(manager.close() for manager in _managers.values()), return_exceptions=True)
    _managers.clear()
