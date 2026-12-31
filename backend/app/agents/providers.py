from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from typing import Any
import httpx

from app.core.config import settings
from app.core.time import utcnow
from app.tools.registry import REGISTRY


class AIProvider(ABC):
    name: str = "base"

    @abstractmethod
    async def complete(self, messages: list[dict[str, Any]], tools: bool = True) -> dict[str, Any]:
        """Return {'content': str, 'tool_calls': list[{name, arguments}], 'provider': str, 'tokens': int|None}"""


class OpenAIProvider(AIProvider):
    name = "openai"

    def __init__(self, api_key: str, model: str, base_url: str, provider_name: str = "openai"):
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.name = provider_name

    async def complete(self, messages: list[dict[str, Any]], tools: bool = True) -> dict[str, Any]:
        payload: dict[str, Any] = {"model": self.model, "messages": messages, "temperature": 0.2}
        if tools:
            payload["tools"] = [t.openai_schema() for t in REGISTRY.values()]
            payload["tool_choice"] = "auto"
        async with httpx.AsyncClient(timeout=60) as client:
            res = await client.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json=payload,
            )
            res.raise_for_status()
            data = res.json()
        choice = (data.get("choices") or [{}])[0].get("message", {})
        calls = []
        for c in choice.get("tool_calls") or []:
            fn = c.get("function", {})
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except ValueError:
                args = {}
            calls.append({"name": fn.get("name"), "arguments": args, "id": c.get("id")})
        return {
            "content": choice.get("content") or "",
            "tool_calls": calls,
            "provider": f"{self.name}:{self.model}",
            "tokens": (data.get("usage") or {}).get("total_tokens"),
        }


class AnthropicProvider(AIProvider):
    name = "anthropic"

    def __init__(self, api_key: str, model: str):
        self.api_key = api_key
        self.model = model

    async def complete(self, messages: list[dict[str, Any]], tools: bool = True) -> dict[str, Any]:
        system = "\n".join(m["content"] for m in messages if m["role"] == "system")
        chat = [m for m in messages if m["role"] != "system"]
        payload: dict[str, Any] = {"model": self.model, "max_tokens": 1024, "system": system, "messages": chat}
        if tools:
            payload["tools"] = [{
                "name": t.name,
                "description": t.description,
                "input_schema": t.openai_schema()["function"]["parameters"],
            } for t in REGISTRY.values()]
        async with httpx.AsyncClient(timeout=60) as client:
            res = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={"x-api-key": self.api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                json=payload,
            )
            res.raise_for_status()
            data = res.json()
        calls = []
        content = ""
        for block in data.get("content", []):
            if block.get("type") == "text":
                content += block.get("text", "")
            elif block.get("type") == "tool_use":
                calls.append({"name": block.get("name"), "arguments": block.get("input", {}), "id": block.get("id")})
        return {"content": content, "tool_calls": calls, "provider": f"anthropic:{self.model}", "tokens": (data.get("usage") or {}).get("input_tokens", 0) + (data.get("usage") or {}).get("output_tokens", 0)}


class DevelopmentProvider(AIProvider):
    """Deterministic local intent parser for development when no AI key is configured.
    Clearly labelled development mode — never presented as a live AI execution.
    """
    name = "development"

    async def complete(self, messages: list[dict[str, Any]], tools: bool = True) -> dict[str, Any]:
        text = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
        low = text.lower()
        now = utcnow()
        from app.core.time import to_local
        local = to_local(now, "Asia/Karachi")
        assert local is not None
        calls: list[dict[str, Any]] = []

        if ("send" in low and ("email" in low or "mail" in low)) or "email to" in low:
            match = re.search(r"(?:to|at)\s+([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})", text)
            to = match.group(1) if match else "client@example.com"
            calls.append({"name": "send_email", "arguments": {"to": to, "subject": "Follow-up", "body": text}})
        elif "remind" in low or "reminder" in low:
            from datetime import timedelta
            from dateutil.relativedelta import relativedelta
            due = local.replace(second=0, microsecond=0) + timedelta(hours=1)
            recurrence = "none"
            if "every day" in low or "daily" in low:
                recurrence = "daily"
                due = local.replace(hour=20, minute=0, second=0, microsecond=0)
                if due <= local:
                    due += timedelta(days=1)
            elif "every week" in low or "weekly" in low:
                recurrence = "weekly"
            elif "tomorrow" in low:
                due += timedelta(days=1)
            time_match = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", low)
            if time_match:
                hour = int(time_match.group(1))
                minute = int(time_match.group(2) or 0)
                meridiem = time_match.group(3)
                if meridiem == "pm" and hour != 12:
                    hour += 12
                if meridiem == "am" and hour == 12:
                    hour = 0
                if "tomorrow" in low:
                    due = local + timedelta(days=1)
                due = due.replace(hour=hour, minute=minute, second=0, microsecond=0)
                if due <= local and "tomorrow" not in low:
                    due += timedelta(days=1)
            title = re.sub(r"^(please\s+)?(remind me\s+(tomorrow\s+)?(every day\s+|daily\s+|every week\s+|weekly\s+)?at\s+\d{1,2}(:\d{2})?\s*(am|pm)?\s*(to\s+)?|set\s+(a\s+)?reminder\s+(for\s+)?)", "", low).strip(" .")
            if not title or title == "remind me":
                title = "Reminder"
            title = title[:120].capitalize()
            calls.append({"name": "create_reminder", "arguments": {"title": title, "due_at": due.isoformat(), "recurrence": recurrence, "message": title}})
        elif "task" in low and ("create" in low or "add" in low or "new" in low):
            title = re.sub(r"^(please\s+)?(create|add|new)\s+(a\s+)?task\s+(to\s+|for\s+)?", "", low).strip(" .").capitalize()
            calls.append({"name": "create_task", "arguments": {"title": title or "New task"}})
        elif "briefing" in low or "summary" in low or "today" in low:
            calls.append({"name": "generate_daily_briefing", "arguments": {}})
        elif "remember" in low:
            content = re.sub(r"^please\s+remember\s+(that\s+)?", "", low).strip(" .")
            calls.append({"name": "save_memory", "arguments": {"title": content[:80].capitalize(), "content": content}})
        elif "time" in low and "what" in low:
            calls.append({"name": "get_current_datetime", "arguments": {}})
        return {
            "content": "",
            "tool_calls": calls,
            "provider": "development:intent-parser",
            "tokens": None,
        }


def get_provider() -> AIProvider:
    provider = settings.ai_provider.lower()
    if provider == "anthropic" and settings.ai_api_key:
        return AnthropicProvider(settings.ai_api_key, settings.ai_model)
    if provider == "openai" and settings.ai_api_key:
        return OpenAIProvider(settings.ai_api_key, settings.ai_model, settings.ai_base_url)
    return DevelopmentProvider()


async def get_user_provider(db, user_id: str) -> AIProvider:
    from sqlalchemy import select
    from app.integrations.ai_providers import PROVIDERS, decrypt_key, metadata
    from app.models.entities import ToolConnection

    rows = (await db.execute(select(ToolConnection).where(ToolConnection.user_id == user_id, ToolConnection.provider.like("ai:%"), ToolConnection.status == "connected"))).scalars().all()
    for row in rows:
        name = row.provider.removeprefix("ai:")
        config = metadata(row)
        if name in PROVIDERS and row.credentials and config.get("active") and config.get("model"):
            key = decrypt_key(row.credentials)
            if name == "anthropic":
                return AnthropicProvider(key, config["model"])
            return OpenAIProvider(key, config["model"], PROVIDERS[name].base_url, name)
    return get_provider()
