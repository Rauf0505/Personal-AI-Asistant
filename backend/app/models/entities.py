from __future__ import annotations

from datetime import datetime
from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, EntityMixin, utcnow


class OwnerSlot(Base):
    __tablename__ = "owner_slot"
    __table_args__ = (CheckConstraint("id = 1", name="ck_owner_slot_singleton"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)


class User(EntityMixin, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), default="Private User", nullable=False)
    language: Mapped[str] = mapped_column(String(20), default="en", nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Karachi", nullable=False)
    theme: Mapped[str] = mapped_column(String(16), default="light", nullable=False)
    onboarded: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notification_preferences: Mapped[str] = mapped_column(Text, default='{"in_app":true,"whatsapp":false,"email":false}', nullable=False)
    ai_preferences: Mapped[str] = mapped_column(Text, default='{"tone":"calm","daily_briefing":true,"proactive_updates":true}', nullable=False)
    voice_preferences: Mapped[str] = mapped_column(Text, default='{"language":"en-US","auto_play":true}', nullable=False)
    privacy_preferences: Mapped[str] = mapped_column(Text, default='{"memory_enabled":true,"audit_enabled":true}', nullable=False)

    conversations: Mapped[list[Conversation]] = relationship(back_populates="user", cascade="all, delete-orphan")
    tasks: Mapped[list[Task]] = relationship(back_populates="user", cascade="all, delete-orphan")
    memories: Mapped[list[Memory]] = relationship(back_populates="user", cascade="all, delete-orphan")


class TaskCategory(EntityMixin, Base):
    __tablename__ = "task_categories"
    __table_args__ = (UniqueConstraint("user_id", "name", name="uq_category_user_name"),)

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    color: Mapped[str] = mapped_column(String(20), default="#9B4500", nullable=False)
    tasks: Mapped[list[Task]] = relationship(back_populates="category_rel")


class Conversation(EntityMixin, Base):
    __tablename__ = "conversations"
    __table_args__ = (Index("ix_conversations_user_updated", "user_id", "updated_at"),)

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), default="New conversation", nullable=False)
    channel: Mapped[str] = mapped_column(String(32), default="web", nullable=False)  # web, whatsapp, voice
    external_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="active", nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)

    user: Mapped[User] = relationship(back_populates="conversations")
    messages: Mapped[list[Message]] = relationship(back_populates="conversation", cascade="all, delete-orphan", order_by="Message.created_at")


class Message(EntityMixin, Base):
    __tablename__ = "messages"
    __table_args__ = (Index("ix_messages_conversation_created", "conversation_id", "created_at"),)

    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), index=True, nullable=False)
    role: Mapped[str] = mapped_column(String(24), nullable=False)  # user, assistant, system, tool
    content: Mapped[str] = mapped_column(Text, nullable=False)
    channel: Mapped[str] = mapped_column(String(24), default="web", nullable=False)
    tool_calls: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON list of tool activity
    token_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    provider: Mapped[str | None] = mapped_column(String(64), nullable=True)

    conversation: Mapped[Conversation] = relationship(back_populates="messages")


class Task(EntityMixin, Base):
    __tablename__ = "tasks"
    __table_args__ = (
        Index("ix_tasks_user_status_due", "user_id", "status", "due_at"),
        Index("ix_tasks_user_priority", "user_id", "priority"),
    )

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="todo", nullable=False)  # todo, in_progress, completed, cancelled
    priority: Mapped[str] = mapped_column(String(16), default="medium", nullable=False)  # low, medium, high, urgent
    category_id: Mapped[str | None] = mapped_column(ForeignKey("task_categories.id", ondelete="SET NULL"), nullable=True)
    category: Mapped[str | None] = mapped_column(String(80), nullable=True)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    recurrence: Mapped[str] = mapped_column(String(40), default="none", nullable=False)
    source: Mapped[str] = mapped_column(String(32), default="web", nullable=False)
    estimated_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)

    user: Mapped[User] = relationship(back_populates="tasks")
    category_rel: Mapped[TaskCategory | None] = relationship(back_populates="tasks")
    reminders: Mapped[list[Reminder]] = relationship(back_populates="task", cascade="all, delete-orphan")
    schedules: Mapped[list[Schedule]] = relationship(back_populates="task", cascade="all, delete-orphan")


class Schedule(EntityMixin, Base):
    __tablename__ = "schedules"
    __table_args__ = (Index("ix_schedules_user_start", "user_id", "start_at"),)

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    task_id: Mapped[str | None] = mapped_column(ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    location: Mapped[str | None] = mapped_column(String(200), nullable=True)
    recurrence: Mapped[str] = mapped_column(String(40), default="none", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="active", nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Karachi", nullable=False)
    external_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source: Mapped[str] = mapped_column(String(32), default="local", nullable=False)  # local, google_calendar, task_deadline

    user: Mapped[User] = relationship()
    task: Mapped[Task | None] = relationship(back_populates="schedules")


class Reminder(EntityMixin, Base):
    __tablename__ = "reminders"
    __table_args__ = (
        Index("ix_reminders_user_due", "user_id", "due_at", "status"),
        Index("ix_reminders_due_pending", "due_at", "status"),
    )

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    task_id: Mapped[str | None] = mapped_column(ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    original_due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    recurrence: Mapped[str] = mapped_column(String(40), default="none", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False)  # pending, sent, cancelled, failed
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Karachi", nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(120), nullable=True, unique=True)
    snoozed_from: Mapped[str | None] = mapped_column(String(36), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)

    user: Mapped[User] = relationship()
    task: Mapped[Task | None] = relationship(back_populates="reminders")
    notifications: Mapped[list[Notification]] = relationship(back_populates="reminder", cascade="all, delete-orphan")


class Notification(EntityMixin, Base):
    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notifications_user_read", "user_id", "is_read", "created_at"),)

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    reminder_id: Mapped[str | None] = mapped_column(ForeignKey("reminders.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(32), default="reminder", nullable=False)
    severity: Mapped[str] = mapped_column(String(16), default="info", nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    action_url: Mapped[str | None] = mapped_column(String(300), nullable=True)
    dedupe_key: Mapped[str | None] = mapped_column(String(160), nullable=True, unique=True)

    user: Mapped[User] = relationship()
    reminder: Mapped[Reminder | None] = relationship(back_populates="notifications")
    deliveries: Mapped[list[NotificationDelivery]] = relationship(back_populates="notification", cascade="all, delete-orphan")


class NotificationDelivery(EntityMixin, Base):
    __tablename__ = "notification_deliveries"
    __table_args__ = (Index("ix_deliveries_status", "status", "attempts"),)

    notification_id: Mapped[str] = mapped_column(ForeignKey("notifications.id", ondelete="CASCADE"), index=True, nullable=False)
    channel: Mapped[str] = mapped_column(String(24), nullable=False)  # in_app, whatsapp, web_push, email
    status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False)  # pending, sent, failed, skipped
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    external_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    notification: Mapped[Notification] = relationship(back_populates="deliveries")


class JobExecution(EntityMixin, Base):
    __tablename__ = "job_executions"
    __table_args__ = (UniqueConstraint("idempotency_key", name="uq_job_idempotency"),)

    job_type: Mapped[str] = mapped_column(String(64), nullable=False)
    target_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False)  # pending, running, succeeded, failed, skipped
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    result: Mapped[str | None] = mapped_column(Text, nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(160), nullable=False, index=True)


class Memory(EntityMixin, Base):
    __tablename__ = "memories"
    __table_args__ = (Index("ix_memories_user_type", "user_id", "memory_type"),)

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    memory_type: Mapped[str] = mapped_column(String(40), default="personal_context", nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    importance: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    temporary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    source: Mapped[str] = mapped_column(String(40), default="web", nullable=False)
    tags: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON list

    user: Mapped[User] = relationship(back_populates="memories")


class ToolConnection(EntityMixin, Base):
    __tablename__ = "tool_connections"
    __table_args__ = (UniqueConstraint("user_id", "provider", name="uq_connection_user_provider"),)

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    provider: Mapped[str] = mapped_column(String(40), nullable=False)  # google_calendar, gmail, whatsapp
    status: Mapped[str] = mapped_column(String(24), default="disconnected", nullable=False)  # disconnected, connecting, connected, error
    account_identifier: Mapped[str | None] = mapped_column(String(255), nullable=True)
    display_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    credentials: Mapped[str | None] = mapped_column(Text, nullable=True)  # encrypted-at-rest in production
    metadata_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)


class ApprovalRequest(EntityMixin, Base):
    __tablename__ = "approval_requests"
    __table_args__ = (Index("ix_approvals_user_status", "user_id", "status", "created_at"),)

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    conversation_id: Mapped[str | None] = mapped_column(ForeignKey("conversations.id", ondelete="SET NULL"), nullable=True)
    action_type: Mapped[str] = mapped_column(String(80), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    summary: Mapped[str] = mapped_column(String(400), nullable=False)
    risk_category: Mapped[str] = mapped_column(String(32), default="external", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False)  # pending, approved, rejected, expired, executed, failed
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    result: Mapped[str | None] = mapped_column(Text, nullable=True)


class AuditLog(EntityMixin, Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_user_created", "user_id", "created_at"),)

    user_id: Mapped[str | None] = mapped_column(String(36), index=True, nullable=True)
    action: Mapped[str] = mapped_column(String(120), nullable=False)
    resource_type: Mapped[str | None] = mapped_column(String(60), nullable=True)
    resource_id: Mapped[str | None] = mapped_column(String(60), nullable=True)
    channel: Mapped[str] = mapped_column(String(24), default="web", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="success", nullable=False)
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
