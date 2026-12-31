# Kanso AI — Architecture Overview

## System Context

Kanso AI is a personal executive assistant with an **approval-first** architecture. Every sensitive or external action (sending messages, creating calendar events, sending emails, WhatsApp messages) requires explicit user approval before execution. The system is designed for **local-first development** (SQLite) and **production deployment** (PostgreSQL + Redis via Docker Compose).

---

## High-Level Components

```
┌──────────────────┐     HTTPS      ┌──────────────────┐
│   Frontend       │ ◄────────────► │   Backend API    │
│   (Next.js 14)   │   REST + SSE   │   (FastAPI)      │
└────────┬─────────┘                └────────┬─────────┘
         │                                     │
         │           ┌─────────────────────────┼─────────────────────────┐
         │           │                         │                         │
         ▼           ▼                         ▼                         ▼
┌──────────────────┐ ┌──────────────────┐ ┌──────────────────┐ ┌──────────────────┐
│   PostgreSQL 16  │ │      Redis 7     │ │  Meta Cloud API  │ │   Google APIs    │
│  (Primary Data,  │ │  (Celery Broker, │ │  (WhatsApp       │ │  (Calendar,      │
│   Job Store)     │ │   Session Cache) │ │   Business)      │ │   Gmail)         │
└──────────────────┘ └──────────────────┘ └──────────────────┘ └──────────────────┘
```

---

## Backend Architecture

### Layer Structure

```
app/
├── main.py                    # FastAPI app, lifespan, router mounting
├── core/
│   ├── config.py             # Pydantic Settings (env-driven)
│   ├── security.py           # JWT, password hashing, JSON parsing
│   └── time.py               # UTC normalization, Asia/Karachi default
├── db/
│   ├── session.py            # Async/sync engines, session factories
│   └── base.py               # Declarative base, EntityMixin, utcnow()
├── models/
│   └── entities.py           # 14 SQLAlchemy 2.0 models
├── schemas/
│   └── api.py                # Pydantic request/response models
├── api/
│   ├── auth.py               # /api/auth/* (register, login, me)
│   ├── core_routes.py        # Dashboard, tasks, schedules, reminders, chat, approvals, notifications, memory, activity, search, categories
│   ├── channels.py           # /api/integrations/*, /api/whatsapp/*
│   └── voice.py              # /api/voice/*
├── services/
│   ├── approval_engine.py    # Approve/reject/edit/execute with payload hash
│   ├── audit.py              # Immutable audit log entries
│   ├── core.py               # Business logic (CRUD, snooze, compute_upcoming)
│   └── seed.py               # Development data seeding
├── agents/
│   ├── orchestrator.py       # Conversation flow, tool calling, safety
│   └── providers.py          # AIProvider ABC + OpenAI/Anthropic/Development
├── tools/
│   └── registry.py           # 23 typed tools, approval gates, payload_hash
├── scheduler/
│   └── engine.py             # APScheduler + SQLAlchemyJobStore + recovery
├── integrations/
│   ├── whatsapp.py           # Meta Cloud API: verify, send, webhook
│   └── google.py             # OAuth2: auth URL, token exchange, API calls
├── notifications/
│   └── delivery.py           # In-app + WhatsApp delivery with retries
└── workers/
    └── scheduler_worker.py   # Independent scheduler process
```

### Request Flow (Chat → Tool Execution)

```
User Message
    │
    ▼
┌─────────────────────────────────────┐
│ POST /api/chat                      │
│ process_message() in orchestrator   │
│ 1. Sanitize input (injection check) │
│ 2. Retrieve relevant memories       │
│ 3. Call AI provider with tools      │
│ 4. If tool_calls returned:          │
│    For each tool_call:              │
│      • Build ToolContext            │
│      • Compute payload_hash         │
│      • If tool.requires_approval:   │
│          - Create ApprovalRequest   │
│          - Return approval_needed   │
│      • Else execute_tool() directly │
│ 5. Persist assistant message        │
│ 6. Return response + tool outcomes  │
└─────────────────────────────────────┘
    │
    ▼ (if approval needed)
┌─────────────────────────────────────┐
│ POST /api/approvals/{id}/approve    │
│ resolve_approval() in engine        │
│ 1. Verify ownership & status        │
│ 2. Recompute payload_hash           │
│ 3. If hash matches → execute_tool() │
│ 4. If edited → rebind to new hash   │
│ 5. Update status, audit log         │
└─────────────────────────────────────┘
```

---

## Frontend Architecture

### Route Structure (Next.js App Router)

```
src/app/
├── layout.tsx              # AppProviders, AppShell, fonts
├── page.tsx                # Dashboard (/) — redirects to /onboarding if needed
├── onboarding/page.tsx     # Welcome, timezone, theme, notifications
├── ai/page.tsx             # AI Workspace — chat interface
├── tasks/page.tsx          # Task list with filters
├── tasks/new/page.tsx      # Create task (TaskForm)
├── tasks/[id]/edit/page.tsx# Edit task (TaskForm)
├── calendar/page.tsx       # Monthly calendar + schedule list
├── reminders/page.tsx      # Reminder list + create/edit
├── approvals/page.tsx      # Pending approvals with payload preview
├── integrations/page.tsx   # Connection cards (WhatsApp, Google)
├── integrations/whatsapp/page.tsx # WhatsApp setup + status
├── voice/page.tsx          # Voice Assistant (mic, transcript, TTS)
├── memory/page.tsx         # Memory browser + search
├── activity/page.tsx       # Audit log with filters
├── notifications/page.tsx  # Notification center
├── settings/page.tsx       # Profile, theme, timezone, notifications
├── search/page.tsx         # ⌘K Global Search / Command Launcher
└── profile/page.tsx        # Profile menu (linked from avatar)
```

### State Management

- **Server State**: React Query via `useAsync` (custom hook in `lib/api.ts`)
- **Auth Token**: `localStorage` via `lib/api.ts` (`getToken`/`setToken`)
- **Theme**: `localStorage` + `document.documentElement.classList` in `AppProviders`
- **UI State**: React `useState`/`useReducer` per component
- **No global client store** — server is source of truth

### Component Library (`src/components/`)

| Component | Purpose |
|-----------|---------|
| `UI.tsx` | Card, Button, Input, Select, Badge, StatusBadge, Modal, Loading, EmptyState, PageHeader, Section |
| `AppShell.tsx` | Sidebar nav, topbar (search, profile), mobile drawer, ⌘K launcher |
| `AppProviders.tsx` | Theme provider, token initialization |
| `TaskForm.tsx` | Reusable task create/edit form with recurrence, reminders, categories |

---

## Data Flow Patterns

### 1. CRUD Operations (Tasks, Reminders, Schedules)

```
Frontend                    Backend
    │                          │
    ├── GET /api/tasks ──────► │  list(user_id)
    │                          │
    ├── POST /api/tasks ────► │  create_task()
    │                          │
    ├── PATCH /api/tasks/{id}► │  update_task()
    │                          │
    └── DELETE /api/tasks/{id}►│  delete (soft: status=archived)
```

### 2. Approval-First Actions

```
Frontend                          Backend
    │                                │
    ├── POST /api/chat ───────────► │  AI proposes tool_call
    │                                │  requires_approval=true
    │ ◄── {approval_needed, id} ────│  Creates ApprovalRequest
    │                                │
    │  User clicks "Approve"         │
    ├── POST /api/approvals/{id}/   │
    │      approve ───────────────► │  resolve_approval()
    │                                │  1. Verify payload_hash
    │                                │  2. execute_tool()
    │                                │  3. Update status=approved
    │ ◄── {result} ─────────────────│
```

### 3. Scheduler (Reminders → Notifications)

```
APScheduler (persistent)
    │
    ├── Every 30s: recovery_tick()
    │     └── Finds JobExecution overdue > 5min
    │         └── Re-queues with idempotency key
    │
    ├── Every 60s: process_due_deliveries()
    │     └── NotificationDelivery due & pending
    │         └── dispatch_delivery() → in_app / whatsapp
    │
    └── Reminder due_at fires
          └── schedule_reminder_job()
                └── create_notification() → NotificationDelivery rows
```

### 4. WhatsApp Inbound Message

```
Meta Cloud API (HTTPS POST /api/whatsapp/webhook)
    │
    ├── verify_signature() — HMAC-SHA256 with app secret
    │
    ├── For each message:
    │     ├── Find ToolConnection (provider=whatsapp)
    │     ├── process_message() → AI orchestrator
    │     ├── If tool_call with approval:
    │     │     └── Create ApprovalRequest (channel=whatsapp)
    │     │         └── Notify user via in-app (WebSocket/SSE future)
    │     └── Else execute directly
    │
    └── Reply via send_text_message() using stored access_token
```

---

## Security Model

| Layer | Mechanism |
|-------|-----------|
| **Authentication** | JWT (HS256), 7-day expiry, `Authorization: Bearer` header |
| **Authorization** | User-scoped queries (`user_id` on every entity) |
| **Approval Enforcement** | Payload SHA-256 hash stored at request; revalidated on execute |
| **Input Sanitization** | `sanitize_input()` flags instruction injection patterns |
| **Webhook Verification** | `X-Hub-Signature-256` HMAC with Meta app secret |
| **OAuth State** | Cryptographically random `state` parameter, verified on callback |
| **CORS** | Configured via `CORS_ORIGINS` env var (no wildcard in prod) |
| **SQL Injection** | SQLAlchemy ORM only; no raw SQL with user input |
| **Rate Limiting** | Not yet implemented (post-launch item) |

---

## Timezone Handling

- **Default**: `Asia/Karachi` (configurable via `DEFAULT_TIMEZONE`)
- **Storage**: All `DateTime` columns are UTC (`timezone=True`)
- **Normalization**: `ensure_utc(dt)` — treats naive datetimes as UTC (SQLite compatibility)
- **Display**: `to_local(dt, user.timezone)` — converts UTC to user's IANA zone
- **Recurrence**: `dateutil.rrule` with `until`/`count` bounds, evaluated in user timezone

---

## Deployment Architecture

### Docker Compose Services

| Service | Image | Replicas | Health Check |
|---------|-------|----------|--------------|
| `postgres` | postgres:16-alpine | 1 | `pg_isready` |
| `redis` | redis:7-alpine | 1 | `redis-cli ping` |
| `api` | Built from `Dockerfile.backend` | 1+ | `/api/health` |
| `scheduler` | Same image, `python -m app.workers.scheduler_worker` | 1 | Process alive |
| `frontend` | Built from `Dockerfile.frontend` | 1+ | HTTP 200 on port 3000 |

### Environment Variables (Required for Production)

```bash
# Core
JWT_SECRET=                          # 64+ char random string
POSTGRES_PASSWORD=                   # Strong password
CORS_ORIGINS=https://yourdomain.com  # No wildcard
ENVIRONMENT=production
RUN_SCHEDULER_IN_API=false           # Separate worker

# AI (at least one provider)
AI_PROVIDER=openai|anthropic
AI_API_KEY=sk-...
AI_MODEL=gpt-4o-mini|claude-3-haiku
AI_BASE_URL=https://api.openai.com/v1

# Voice (optional, browser fallback exists)
STT_PROVIDER=openai
STT_API_KEY=sk-...
TTS_PROVIDER=openai
TTS_API_KEY=sk-...

# WhatsApp (Meta Cloud API)
WHATSAPP_VERIFY_TOKEN=               # Random string for webhook verify
WHATSAPP_APP_ID=                     # Meta App ID
WHATSAPP_APP_SECRET=                 # Meta App Secret
WHATSAPP_BUSINESS_ID=                # WhatsApp Business Account ID
WHATSAPP_SIGNUP_CONFIG_ID=           # Facebook Login for Business configuration ID
WHATSAPP_PHONE_NUMBER_ID=            # Phone Number ID from Meta
WHATSAPP_ACCESS_TOKEN=               # Permanent or refreshed token
WHATSAPP_REDIRECT_URI=https://yourdomain.com/api/integrations/whatsapp/callback
WHATSAPP_NOTIFICATION_TO=            # Default destination for notifications

# Google OAuth
GOOGLE_CLIENT_ID=                    # From Google Cloud Console
GOOGLE_CLIENT_SECRET=                # From Google Cloud Console
GOOGLE_REDIRECT_URI=https://yourdomain.com/api/integrations/google/callback
```

---

## Extensibility Points

| Extension | Location | Interface |
|-----------|----------|-----------|
| New AI Provider | `app/agents/providers.py` | Subclass `AIProvider`, implement `complete()` |
| New Tool | `app/tools/registry.py` | Add to `REGISTRY` with `ToolDefinition` |
| New Integration | `app/integrations/` | Follow `whatsapp.py`/`google.py` pattern |
| New Notification Channel | `app/notifications/delivery.py` | Add case in `dispatch_delivery()` |
| New Schedule Trigger | `app/scheduler/engine.py` | Add job type in `schedule_reminder_job()` |
| New Audit Event | `app/services/audit.py` | Call `audit(db, action_type, ...)` |

---

## Observability

- **Health**: `GET /api/health` → DB connectivity, AI provider status
- **Audit Log**: `AuditLog` table (immutable, user-scoped, action + entity + details)
- **Job Execution**: `JobExecution` table (idempotency key, attempts, status, error)
- **Notifications**: `NotificationDelivery` table (channel, attempts, sent_at, external_id)
- **Structured Logging**: Python `logging` with JSON-friendly format (add JSON formatter for prod)

---

## Migration Strategy

1. **Schema Changes**: Generate Alembic revision (`alembic revision --autogenerate -m "description"`)
2. **Review**: Check generated SQL for data loss risks
3. **Test**: Run against staging PostgreSQL
4. **Deploy**: `alembic upgrade head` runs automatically in Docker entrypoint
5. **Rollback**: `alembic downgrade -1` (ensure down migrations are correct)
