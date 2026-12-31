from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
import json
from pydantic import BaseModel, Field, field_validator, model_validator


class ORMModel(BaseModel):
    model_config = {"from_attributes": True}


class RegisterIn(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(default="Private User", max_length=120)
    timezone: str = "Asia/Karachi"
    language: str = "en"
    theme: Literal["light", "dark"] = "light"


class LoginIn(BaseModel):
    email: str
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict[str, Any]


class UserOut(ORMModel):
    id: str
    email: str
    full_name: str
    language: str
    timezone: str
    theme: str
    onboarded: bool
    notification_preferences: dict[str, Any]
    ai_preferences: dict[str, Any]
    voice_preferences: dict[str, Any]
    privacy_preferences: dict[str, Any]

    @field_validator("notification_preferences", "ai_preferences", "voice_preferences", "privacy_preferences", mode="before")
    @classmethod
    def parse_prefs(cls, v):
        if isinstance(v, str):
            try:
                return json.loads(v)
            except ValueError:
                return {}
        return v


class UserUpdate(BaseModel):
    full_name: str | None = None
    language: str | None = None
    timezone: str | None = None
    theme: Literal["light", "dark"] | None = None
    onboarded: bool | None = None
    notification_preferences: dict[str, Any] | None = None
    ai_preferences: dict[str, Any] | None = None
    voice_preferences: dict[str, Any] | None = None
    privacy_preferences: dict[str, Any] | None = None


class CategoryIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    color: str = "#9B4500"


class CategoryOut(ORMModel):
    id: str
    name: str
    color: str


class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    description: str | None = None
    status: Literal["todo", "in_progress", "completed", "cancelled"] = "todo"
    priority: Literal["low", "medium", "high", "urgent"] = "medium"
    category_id: str | None = None
    category: str | None = None
    due_at: datetime | None = None
    recurrence: str = "none"
    estimated_minutes: int | None = Field(default=None, ge=1, le=1440)
    source: str = "web"
    create_deadline_schedule: bool = True

    @field_validator("title")
    @classmethod
    def strip_title(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Title cannot be blank")
        return v


class TaskUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    status: Literal["todo", "in_progress", "completed", "cancelled"] | None = None
    priority: Literal["low", "medium", "high", "urgent"] | None = None
    category_id: str | None = None
    category: str | None = None
    due_at: datetime | None = None
    recurrence: str | None = None
    estimated_minutes: int | None = None


class TaskOut(ORMModel):
    id: str
    title: str
    description: str | None
    status: str
    priority: str
    category_id: str | None
    category: str | None
    due_at: datetime | None
    completed_at: datetime | None
    recurrence: str
    source: str
    estimated_minutes: int | None
    created_at: datetime
    updated_at: datetime


class ScheduleIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    description: str | None = None
    start_at: datetime
    end_at: datetime
    location: str | None = None
    recurrence: str = "none"
    task_id: str | None = None
    source: str = "local"

    @model_validator(mode="after")
    def check_times(self):
        if self.end_at <= self.start_at:
            raise ValueError("end_at must be after start_at")
        return self


class ScheduleUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    start_at: datetime | None = None
    end_at: datetime | None = None
    location: str | None = None
    recurrence: str | None = None
    status: str | None = None


class ScheduleOut(ORMModel):
    id: str
    title: str
    description: str | None
    start_at: datetime
    end_at: datetime
    location: str | None
    recurrence: str
    status: str
    task_id: str | None
    source: str
    timezone: str
    external_id: str | None


class ReminderIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    message: str | None = None
    due_at: datetime
    task_id: str | None = None
    recurrence: str = "none"
    channels: list[Literal["in_app", "whatsapp", "web_push"]] = Field(default_factory=lambda: ["in_app"])
    idempotency_key: str | None = Field(default=None, max_length=120)


class ReminderUpdate(BaseModel):
    title: str | None = None
    message: str | None = None
    due_at: datetime | None = None
    recurrence: str | None = None
    status: str | None = None


class SnoozeIn(BaseModel):
    minutes: int = Field(default=15, ge=1, le=10080)


class ReminderOut(ORMModel):
    id: str
    title: str
    message: str | None
    due_at: datetime
    original_due_at: datetime
    recurrence: str
    status: str
    task_id: str | None
    timezone: str
    last_error: str | None
    created_at: datetime
    upcoming: list[datetime] = Field(default_factory=list)


class NotificationOut(ORMModel):
    id: str
    title: str
    body: str
    category: str
    severity: str
    is_read: bool
    action_url: str | None
    reminder_id: str | None
    created_at: datetime
    deliveries: list[dict[str, Any]] = Field(default_factory=list)


class ConversationIn(BaseModel):
    title: str = "New conversation"
    channel: str = "web"
    external_id: str | None = None


class MessageIn(BaseModel):
    content: str = Field(min_length=1)
    channel: str = "web"


class ApprovalDecisionIn(BaseModel):
    edited_payload: dict[str, Any] | None = None


class MemoryIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1)
    memory_type: Literal[
        "profile", "preferences", "personal_context", "projects", "task_context", "document_knowledge", "conversation_summary"
    ] = "personal_context"
    importance: float = Field(default=0.5, ge=0.0, le=1.0)
    temporary: bool = False
    source: str = "web"
    tags: list[str] = Field(default_factory=list)


class MemoryUpdate(BaseModel):
    title: str | None = None
    content: str | None = None
    memory_type: str | None = None
    importance: float | None = Field(default=None, ge=0.0, le=1.0)
    temporary: bool | None = None
    tags: list[str] | None = None
