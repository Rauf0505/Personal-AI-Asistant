# Kanso AI — API Reference

## Base URL

- Development: `http://localhost:8000`
- Production: `https://yourdomain.com`

All endpoints prefixed with `/api` unless noted.

---

## Authentication

### Register
```http
POST /api/auth/register
Content-Type: application/json

{
  "email": "user@example.com",
  "password": "securepassword123",
  "full_name": "John Doe"
}
```
**Response 200:**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "user": { "id": "...", "email": "...", "full_name": "...", "timezone": "...", "theme": "..." }
}
```

### Login
```http
POST /api/auth/login
Content-Type: application/json

{
  "email": "user@example.com",
  "password": "securepassword123"
}
```
**Response 200:** Same as register.

### Get Current User
```http
GET /api/auth/me
Authorization: Bearer <token>
```
**Response 200:**
```json
{
  "id": "...",
  "email": "user@example.com",
  "full_name": "John Doe",
  "language": "en",
  "timezone": "Asia/Karachi",
  "theme": "light",
  "onboarded": true,
  "notification_preferences": {"in_app": true, "whatsapp": false, "email": false},
  "created_at": "2024-12-30T10:00:00Z",
  "updated_at": "2024-12-30T10:00:00Z"
}
```

---

## Dashboard

### Get Dashboard Stats
```http
GET /api/dashboard
Authorization: Bearer <token>
```
**Response 200:**
```json
{
  "tasks_pending": 5,
  "tasks_completed_today": 2,
  "reminders_due_soon": 3,
  "upcoming_schedules": 4,
  "unread_notifications": 7,
  "pending_approvals": 1,
  "memory_count": 12
}
```

---

## Categories

### List Categories
```http
GET /api/categories
Authorization: Bearer <token>
```
**Response 200:**
```json
[
  { "id": "...", "user_id": "...", "name": "Work", "color": "#3B82F6", "icon": "work", "is_system": false, "created_at": "...", "updated_at": "..." }
]
```

### Create Category
```http
POST /api/categories
Authorization: Bearer <token>
Content-Type: application/json

{ "name": "Projects", "color": "#8B5CF6", "icon": "folder_special" }
```

### Update Category
```http
PATCH /api/categories/{id}
Authorization: Bearer <token>
Content-Type: application/json

{ "name": "Updated Name", "color": "#10B981" }
```

### Delete Category
```http
DELETE /api/categories/{id}
Authorization: Bearer <token>
```
**Response 204**

---

## Tasks

### List Tasks
```http
GET /api/tasks?status=pending&category_id=...&limit=50&offset=0
Authorization: Bearer <token>
```
**Query Parameters:**
- `status`: `pending` | `in_progress` | `completed` | `archived` | `all`
- `category_id`: Filter by category
- `limit`: Max results (default 50, max 200)
- `offset`: Pagination offset

**Response 200:**
```json
[
  {
    "id": "...",
    "user_id": "...",
    "category_id": "...",
    "title": "Finish report",
    "description": "Q4 quarterly report",
    "status": "pending",
    "priority": 0,
    "due_at": "2024-12-31T17:00:00Z",
    "timezone": "Asia/Karachi",
    "recurrence": "none",
    "rrule_string": null,
    "original_due_at": null,
    "completed_at": null,
    "created_at": "...",
    "updated_at": "...",
    "category": { "id": "...", "name": "Work", "color": "#3B82F6", "icon": "work" }
  }
]
```

### Create Task
```http
POST /api/tasks
Authorization: Bearer <token>
Content-Type: application/json

{
  "title": "New task",
  "description": "Optional markdown",
  "category_id": "...",
  "due_at": "2024-12-31T17:00:00Z",
  "timezone": "Asia/Karachi",
  "recurrence": "weekly",
  "rrule_string": "FREQ=WEEKLY;BYDAY=MO,WE,FR",
  "priority": 1,
  "reminders": [
    { "minutes_before": 30, "recurrence": "none" },
    { "minutes_before": 1440, "recurrence": "none" }
  ]
}
```

### Get Task
```http
GET /api/tasks/{id}
Authorization: Bearer <token>
```

### Update Task
```http
PATCH /api/tasks/{id}
Authorization: Bearer <token>
Content-Type: application/json

{
  "title": "Updated title",
  "status": "in_progress",
  "due_at": "2025-01-05T10:00:00Z"
}
```

### Delete Task (Archive)
```http
DELETE /api/tasks/{id}
Authorization: Bearer <token>
```
**Response 204** — Sets status to `archived`

### Complete Task
```http
POST /api/tasks/{id}/complete
Authorization: Bearer <token>
```
**Response 200:** Updated task with `completed_at` set.

---

## Schedules (Calendar Events)

### List Schedules
```http
GET /api/schedules?start=2024-12-01T00:00:00Z&end=2024-12-31T23:59:59Z
Authorization: Bearer <token>
```
**Query Parameters:**
- `start`: ISO datetime (required)
- `end`: ISO datetime (required)

### Create Schedule
```http
POST /api/schedules
Authorization: Bearer <token>
Content-Type: application/json

{
  "title": "Team Meeting",
  "description": "Weekly sync",
  "start_at": "2024-12-30T10:00:00Z",
  "end_at": "2024-12-30T11:00:00Z",
  "timezone": "Asia/Karachi",
  "recurrence": "weekly",
  "rrule_string": "FREQ=WEEKLY;BYDAY=MO",
  "task_id": "...",
  "location": "Conference Room A",
  "meeting_url": "https://meet.example.com/abc"
}
```

### Update Schedule
```http
PATCH /api/schedules/{id}
Authorization: Bearer <token>
Content-Type: application/json

{ "title": "Updated", "end_at": "2024-12-30T11:30:00Z" }
```

### Delete Schedule
```http
DELETE /api/schedules/{id}
Authorization: Bearer <token>
```
**Response 204**

---

## Reminders

### List Reminders
```http
GET /api/reminders?status=pending
Authorization: Bearer <token>
```
**Query:** `status` = `pending` | `snoozed` | `sent` | `cancelled` | `all`

### Create Reminder
```http
POST /api/reminders
Authorization: Bearer <token>
Content-Type: application/json

{
  "title": "Call client",
  "message": "Discuss Q1 roadmap",
  "due_at": "2024-12-30T09:00:00Z",
  "timezone": "Asia/Karachi",
  "recurrence": "none",
  "task_id": "..."
}
```

### Get Reminder
```http
GET /api/reminders/{id}
Authorization: Bearer <token>
```

### Update Reminder
```http
PATCH /api/reminders/{id}
Authorization: Bearer <token>
Content-Type: application/json

{ "title": "Updated", "due_at": "2024-12-30T10:00:00Z" }
```

### Snooze Reminder
```http
POST /api/reminders/{id}/snooze
Authorization: Bearer <token>
Content-Type: application/json

{ "minutes": 30 }
```
**Response 200:** Updated reminder with new `due_at`.

### Cancel Reminder
```http
POST /api/reminders/{id}/cancel
Authorization: Bearer <token>
```
**Response 200:** Reminder with `status: "cancelled"`.

### Delete Reminder
```http
DELETE /api/reminders/{id}
Authorization: Bearer <token>
```
**Response 204**

---

## AI Chat & Conversations

### Send Message (Main AI Interface)
```http
POST /api/chat
Authorization: Bearer <token>
Content-Type: application/json

{
  "content": "Remind me tomorrow at 9 AM to call the client",
  "channel": "web",
  "conversation_id": "optional-existing-conversation-id"
}
```
**Response 200:**
```json
{
  "message": { "id": "...", "role": "assistant", "content": "I've set a reminder for tomorrow at 9 AM.", "tool_calls": [...] },
  "conversation_id": "...",
  "approval_needed": false,
  "approval_id": null
}
```
If `approval_needed: true`, the response includes `approval_id` and the tool has not executed.

### List Conversations
```http
GET /api/conversations?limit=20
Authorization: Bearer <token>
```

### Get Conversation
```http
GET /api/conversations/{id}
Authorization: Bearer <token>
```
**Response:** Includes `messages` array.

### Add Message to Conversation
```http
POST /api/conversations/{id}/messages
Authorization: Bearer <token>
Content-Type: application/json

{ "content": "Give me today's briefing", "channel": "web" }
```

---

## Approvals

### List Pending Approvals
```http
GET /api/approvals?status=pending
Authorization: Bearer <token>
```
**Query:** `status` = `pending` | `approved` | `rejected` | `expired` | `executed` | `all`

**Response 200:**
```json
[
  {
    "id": "...",
    "action_type": "send_whatsapp",
    "summary": "Send WhatsApp to +15551234567",
    "payload": {"to": "+15551234567", "body": "Hello!"},
    "payload_hash": "a1b2c3...",
    "risk_category": "external",
    "status": "pending",
    "expires_at": "2024-12-31T10:00:00Z",
    "channel": "web",
    "created_at": "..."
  }
]
```

### Approve
```http
POST /api/approvals/{id}/approve
Authorization: Bearer <token>
```
**Response 200:** `{ "result": {...}, "status": "approved" }`

### Reject
```http
POST /api/approvals/{id}/reject
Authorization: Bearer <token>
```
**Response 200:** `{ "status": "rejected" }`

### Edit & Approve (Rebinds Payload)
```http
POST /api/approvals/{id}/edit
Authorization: Bearer <token>
Content-Type: application/json

{ "payload": {"to": "+15551234567", "body": "Hello, edited!"} }
```
**Response 200:** New approval created with edited payload; original marked `edited`.

---

## Notifications

### List Notifications
```http
GET /api/notifications?unread_only=false&limit=50
Authorization: Bearer <token>
```

### Mark All Read
```http
POST /api/notifications/read-all
Authorization: Bearer <token>
```
**Response 200:** `{ "updated": 7 }`

---

## Memory

### Search Memories
```http
GET /api/memory?q=project&type=fact&limit=20
Authorization: Bearer <token>
```
**Query:** `q` (search text), `type` (memory_type filter), `limit`

### Create Memory
```http
POST /api/memory
Authorization: Bearer <token>
Content-Type: application/json

{
  "memory_type": "fact",
  "title": "Client prefers email",
  "content": "Always follow up via email, not phone.",
  "importance": 8,
  "tags": ["client", "communication"]
}
```

### Update Memory
```http
PATCH /api/memory/{id}
Authorization: Bearer <token>
Content-Type: application/json

{ "importance": 9, "tags": ["client", "communication", "vip"] }
```

### Delete Memory
```http
DELETE /api/memory/{id}
Authorization: Bearer <token>
```
**Response 204** — Sets `is_active = false`

---

## Activity (Audit Log)

### List Activity
```http
GET /api/activity?action_type=task.create&entity_type=task&limit=50
Authorization: Bearer <token>
```
**Query:** `action_type`, `entity_type`, `entity_id`, `limit`, `offset`

---

## Global Search

### Search All
```http
GET /api/search?q=meeting&types=task,schedule,reminder,memory
Authorization: Bearer <token>
```
**Query:** `q` (required), `types` (comma-separated: task, schedule, reminder, memory, conversation, notification)

**Response 200:**
```json
{
  "tasks": [...],
  "schedules": [...],
  "reminders": [...],
  "memories": [...],
  "conversations": [...],
  "notifications": [...]
}
```

---

## Integrations

### List Connections
```http
GET /api/integrations
Authorization: Bearer <token>
```
**Response 200:**
```json
{
  "connections": {
    "whatsapp": { "id": "...", "provider": "whatsapp", "status": "connected", "account_identifier": "+15551234567", "display_name": "Kanso AI Business", "metadata": {...}, "last_checked_at": "...", "last_error": null },
    "google_calendar": { "status": "disconnected", ... },
    "gmail": { "status": "disconnected", ... }
  },
  "config": { "google_configured": true, "whatsapp_configured": true }
}
```

### Disconnect
```http
DELETE /api/integrations/{provider}
Authorization: Bearer <token>
```
**Provider:** `google_calendar` | `gmail` | `whatsapp`

---

## Google OAuth

### Start OAuth (Calendar or Gmail)
```http
GET /api/integrations/google/{provider}/start
Authorization: Bearer <token>
```
**Provider:** `google_calendar` | `gmail`

**Response 200:**
```json
{ "authorization_url": "https://accounts.google.com/o/oauth2/v2/auth?client_id=...&redirect_uri=...&scope=...&state=..." }
```
Redirect user to this URL.

### OAuth Callback (Handled by Backend)
```http
GET /api/integrations/google/callback?code=...&state=...
```
Exchanges code for tokens, stores connection, redirects to frontend `/integrations`.

### List Calendar Events
```http
GET /api/integrations/google/google_calendar/events?start=2024-12-01T00:00:00Z&end=2024-12-31T23:59:59Z
Authorization: Bearer <token>
```

---

## WhatsApp (Meta Cloud API)

### Get Setup Info
```http
GET /api/integrations/whatsapp/setup
Authorization: Bearer <token>
```
**Response 200:**
```json
{
  "ready": true,
  "authorization_url": "https://www.facebook.com/v18.0/dialog/oauth?client_id=...&redirect_uri=...&scope=whatsapp_business_management,whatsapp_business_messaging"
}
```
If `ready: false`, credentials not configured.

### WhatsApp OAuth Callback
```http
GET /api/integrations/whatsapp/callback?code=...&state=...
```
Exchanges code for access token, stores connection.

### Connection Status
```http
GET /api/integrations/whatsapp/status
Authorization: Bearer <token>
```
**Response 200:**
```json
{
  "status": "connected",
  "display_name": "Kanso AI Business",
  "phone_number": "+15551234567",
  "phone_number_id": "123456789",
  "last_checked_at": "...",
  "last_error": null
}
```

### Disconnect WhatsApp
```http
DELETE /api/integrations/whatsapp
Authorization: Bearer <token>
```

### Webhook (Meta → Backend)
```http
GET /api/whatsapp/webhook?hub.mode=subscribe&hub.challenge=123&hub.verify_token=your_token
```
Verification endpoint (returns challenge).

```http
POST /api/whatsapp/webhook
X-Hub-Signature-256: sha256=...
Content-Type: application/json

{ "object": "whatsapp_business_account", "entry": [...] }
```
Inbound messages processed automatically; creates approvals for sensitive actions.

---

## Voice Assistant

### Get Voice Config
```http
GET /api/voice/config
```
**Response 200:**
```json
{ "transcription": "browser|server", "speech": "browser|server" }
```
Shows which providers are available.

### Transcribe Audio (Server STT)
```http
POST /api/voice/transcribe
Authorization: Bearer <token>
Content-Type: multipart/form-data

file: <audio/webm, audio/mp4, audio/wav>
```
**Response 200:**
```json
{ "text": "Transcribed text", "language": "en" }
```
**503** if `STT_API_KEY` not configured.

### Conversation (STT + Orchestrator + TTS)
```http
POST /api/voice/converse
Authorization: Bearer <token>
Content-Type: multipart/form-data

file: <audio>
conversation_id: optional-existing-id
```
**Response 200:**
```json
{
  "transcript": "User speech text",
  "response": "Assistant response text",
  "audio_url": "/api/voice/tts/...",  // or base64 in future
  "conversation_id": "...",
  "approval_needed": false
}
```

---

## Health Check

```http
GET /api/health
```
**Response 200:**
```json
{
  "status": "ok",
  "environment": "development",
  "ai_provider": "development"
}
```

---

## Error Responses

All errors follow this format:
```json
{
  "detail": "Human-readable error message"
}
```

| Status | Meaning |
|--------|---------|
| 400 | Bad Request (validation error) |
| 401 | Unauthorized (invalid/expired token) |
| 403 | Forbidden (webhook signature, not owner) |
| 404 | Not Found |
| 409 | Conflict (approval already resolved) |
| 410 | Gone (approval expired) |
| 422 | Unprocessable Entity (Pydantic validation) |
| 500 | Internal Server Error |
| 503 | Service Unavailable (feature not configured) |

---

## Rate Limits (Not Yet Implemented)

Planned: Per-user limits on `/api/chat`, `/api/voice/*`, `/api/approvals/*`.