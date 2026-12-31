# Kanso AI — WhatsApp Integration (Meta Cloud API)

> Historical documentation: QR pairing now uses an on-demand local bridge. See the root README for current requirements and limitations.

## Overview

Kanso AI integrates **exclusively** with the **official Meta WhatsApp Business Platform (Cloud API)**. No unofficial libraries (whatsapp-web.js, Baileys, linked-device QR) are used. All communication goes through Meta's hosted infrastructure.

---

## Architecture

```
┌─────────────────┐     HTTPS      ┌──────────────────┐     HTTPS      ┌─────────────────────┐
│   Meta/WhatsApp │ ◄────────────► │   Kanso Backend  │ ◄────────────► │   User's Phone      │
│   Cloud API     │   Webhooks     │   (FastAPI)      │   Send API     │   (WhatsApp App)    │
└─────────────────┘                └──────────────────┘                └─────────────────────┘
        │                                   │
        │ Embedded Signup                   │ OAuth Callback
        ▼                                   ▼
┌─────────────────┐                ┌──────────────────┐
│  Meta Business  │                │  Kanso Frontend  │
│  Manager        │                │  /integrations/  │
│  (Configuration)│                │  whatsapp        │
└─────────────────┘                └──────────────────┘
```

---

## Prerequisites

### Meta Developer Account Setup

1. **Create Meta App** at https://developers.facebook.com/apps/
   - Type: **Business**
   - Add **WhatsApp** product

2. **WhatsApp Business Account (WABA)**
   - In Meta App → WhatsApp → Getting Started
   - Create or select WABA
   - Verify business (required for production)

3. **Phone Number**
   - Add phone number in WhatsApp → Configuration
   - Verify via SMS/call
   - Note: **Phone Number ID** (different from display number)

4. **Access Token**
   - Temporary: "Use this token" in Getting Started (24h)
   - Permanent: Generate in WhatsApp → Configuration → Access Tokens
   - Or implement token refresh via `WHATSAPP_APP_ID` + `WHATSAPP_APP_SECRET`

5. **Webhook Configuration**
   - URL: `https://yourdomain.com/api/whatsapp/webhook`
   - Verify Token: Random string (set as `WHATSAPP_VERIFY_TOKEN`)
   - Subscribe to: `messages`, `message_template_status_update`

---

## Environment Variables

```bash
# Required for WhatsApp integration
WHATSAPP_VERIFY_TOKEN=your-random-verify-token-here
WHATSAPP_APP_ID=1234567890123456
WHATSAPP_APP_SECRET=your-app-secret-from-meta
WHATSAPP_BUSINESS_ID=1234567890123456
WHATSAPP_SIGNUP_CONFIG_ID=your-login-configuration-id
WHATSAPP_PHONE_NUMBER_ID=1234567890123456
WHATSAPP_ACCESS_TOKEN=EAAxxxxxxxxxxxx  # Permanent token or refreshed
WHATSAPP_REDIRECT_URI=https://yourdomain.com/api/integrations/whatsapp/callback
WHATSAPP_NOTIFICATION_TO=+15551234567  # Default destination for system notifications
```

---

## Backend Implementation

### Webhook Verification (`app/integrations/whatsapp.py`)

```python
def verify_webhook(mode: str | None, token: str | None, challenge: str | None) -> str | None:
    """GET /api/whatsapp/webhook?hub.mode=subscribe&hub.challenge=123&hub.verify_token=xxx"""
    if mode == "subscribe" and token and settings.whatsapp_verify_token:
        if hmac.compare_digest(token, settings.whatsapp_verify_token):
            return challenge  # Return challenge to complete verification
    return None
```

### Signature Verification (Security)

```python
def verify_signature(payload: bytes, signature_header: str | None) -> bool:
    """Verifies X-Hub-Signature-256: sha256=..."""
    if not settings.whatsapp_app_secret:
        return False
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(
        settings.whatsapp_app_secret.encode(), 
        payload, 
        hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature_header)
```

**Every inbound webhook request is verified** — rejects with 403 if invalid.

### Send Message

```python
async def send_text_message(
    phone_number_id: str,
    to: str,              # E.164 format: +15551234567
    text: str,
    access_token: str | None = None
) -> dict:
    url = f"https://graph.facebook.com/v18.0/{phone_number_id}/messages"
    headers = {"Authorization": f"Bearer {access_token or settings.whatsapp_access_token}"}
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": text}
    }
    async with httpx.AsyncClient() as client:
        resp = await client.post(url, json=payload, headers=headers)
        resp.raise_for_status()
        return resp.json()
```

### Inbound Message Processing (`app/api/channels.py`)

```python
@router.post("/whatsapp/webhook")
async def whatsapp_webhook(request: Request):
    # 1. Verify signature
    # 2. Parse entry → changes → value → messages
    # 3. For each message:
    #    - Find/create ToolConnection (provider=whatsapp)
    #    - process_message() → AI orchestrator
    #    - If tool requires approval: create ApprovalRequest
    #    - Else execute directly
    # 4. Reply via send_text_message() using stored access_token
```

---

## Frontend Flow

### 1. Setup Page (`/integrations/whatsapp`)

```
GET /api/integrations/whatsapp/setup
→ { "ready": true, "authorization_url": "https://www.facebook.com/v18.0/dialog/oauth?..." }
```

- If `ready: false` → Shows "WhatsApp not configured" with required env vars
- If `ready: true` → "Connect WhatsApp" button opens Meta Embedded Signup

### 2. Embedded Signup (Meta Hosted)

User redirected to:
```
https://www.facebook.com/v18.0/dialog/oauth?
  client_id={WHATSAPP_APP_ID}&
  redirect_uri={WHATSAPP_REDIRECT_URI}&
  scope=whatsapp_business_management,whatsapp_business_messaging&
  response_type=code&
  state={random}
```

Meta handles:
- Business selection/creation
- Phone number selection/verification
- WABA linking
- Permissions grant

### 3. Callback (`/api/integrations/whatsapp/callback?code=...&state=...`)

Backend:
1. Exchanges `code` for `access_token` via Graph API
2. Fetches WABA info, phone numbers
3. Creates/updates `ToolConnection` with:
   - `provider: "whatsapp"`
   - `status: "connected"`
   - `account_identifier`: phone number (E.164)
   - `display_name`: Business name
   - `credentials`: `{ "access_token": "...", "phone_number_id": "..." }`
   - `metadata_json`: `{ "waba_id": "...", "phone_number_id": "...", "business_name": "..." }`
4. Redirects to `/integrations/whatsapp` with success

### 4. Status Display

```
GET /api/integrations/whatsapp/status
→ { "status": "connected", "display_name": "...", "phone_number": "+1...", "phone_number_id": "...", "last_checked_at": "...", "last_error": null }
```

Shows green "Connected" badge, business name, phone number, "Disconnect" button.

---

## Notification Delivery

### In-App (Always Works)
```python
# app/notifications/delivery.py
if delivery.channel == "in_app":
    delivery.status = "sent"
    delivery.sent_at = utcnow()
```

### WhatsApp (Requires Connected Account)
```python
if delivery.channel == "whatsapp":
    conn = get_whatsapp_connection(db, user_id)
    if not conn or conn.status != "connected":
        raise RuntimeError("WhatsApp not connected")
    
    meta = parse_json(conn.metadata_json, {})
    phone_number_id = meta["phone_number_id"]
    
    # Destination: per-user notification target or global default
    destination = meta.get("notification_to_number") or settings.whatsapp_notification_to
    if not destination:
        raise RuntimeError("No destination WhatsApp number configured")
    
    creds = parse_json(conn.credentials, {})
    access_token = creds.get("access_token")
    
    result = await send_text_message(phone_number_id, destination, notification.body, access_token)
    delivery.status = "sent"
    delivery.external_id = result["messages"][0]["id"]
```

**Auto-capture Notification Target**: When user sends first inbound message, their `from` number is stored in `metadata_json.notification_to_number` for future notifications.

---

## Approval-First for WhatsApp Actions

When AI proposes WhatsApp send via chat:

1. Tool `send_whatsapp` has `requires_approval=True, risk_category="external"`
2. Orchestrator creates `ApprovalRequest` with:
   - `channel: "whatsapp"`
   - `payload: {"to": "+1...", "body": "..."}`
   - `payload_hash: SHA-256`
3. User sees approval in `/approvals` (web) or future WhatsApp notification
4. On approve: `resolve_approval()` revalidates hash → executes `send_whatsapp`

**No message sends without explicit approval.**

---

## Security Checklist

| Control | Implementation |
|---------|----------------|
| Webhook Verification | `verify_webhook()` with `WHATSAPP_VERIFY_TOKEN` |
| Signature Verification | `verify_signature()` with `WHATSAPP_APP_SECRET` (HMAC-SHA256) |
| Access Token Storage | Encrypted in `ToolConnection.credentials` (AES-GCM via Fernet) |
| Token Rotation | Use `WHATSAPP_APP_ID` + `WHATSAPP_APP_SECRET` to refresh (future) |
| Rate Limiting | Meta enforces; backend respects 429 responses |
| Business Verification | Required by Meta for production access |
| Phone Number Verification | Meta SMS/call verification |
| Approval Enforcement | Payload hash binding on every send |

---

## Testing

### Development (No Meta Credentials)

```bash
# Backend .env
WHATSAPP_VERIFY_TOKEN=
WHATSAPP_APP_ID=
WHATSAPP_APP_SECRET=
WHATSAPP_BUSINESS_ID=
WHATSAPP_PHONE_NUMBER_ID=
WHATSAPP_ACCESS_TOKEN=
```

Frontend shows "WhatsApp not configured" — no fake connected state.

### Test Webhook Locally (ngrok)

```bash
# Terminal 1
ngrok http 8000

# Terminal 2
# Set WHATSAPP_WEBHOOK_URL=https://xxxx.ngrok-free.app/api/whatsapp/webhook
# In Meta App → WhatsApp → Configuration → Webhook → Edit
```

### Unit Tests (`backend/tests/test_integrations.py`)

```python
async def test_whatsapp_setup_and_signature_verification(client, auth):
    # Test setup endpoint returns ready=false without credentials
    # Test setup returns authorization_url with credentials
    # Test verify_signature with valid/invalid HMAC
    # Test webhook rejects invalid signature (403)
```

---

## Production Deployment

### Docker Compose (Included)

```yaml
services:
  api:
    environment:
      WHATSAPP_VERIFY_TOKEN: ${WHATSAPP_VERIFY_TOKEN}
      WHATSAPP_APP_ID: ${WHATSAPP_APP_ID}
      WHATSAPP_APP_SECRET: ${WHATSAPP_APP_SECRET}
      WHATSAPP_BUSINESS_ID: ${WHATSAPP_BUSINESS_ID}
      WHATSAPP_PHONE_NUMBER_ID: ${WHATSAPP_PHONE_NUMBER_ID}
      WHATSAPP_ACCESS_TOKEN: ${WHATSAPP_ACCESS_TOKEN}
      WHATSAPP_REDIRECT_URI: ${WHATSAPP_REDIRECT_URI}
      WHATSAPP_NOTIFICATION_TO: ${WHATSAPP_NOTIFICATION_TO}
```

### Meta Webhook URL

Set in Meta App → WhatsApp → Configuration:
- **Webhook URL**: `https://yourdomain.com/api/whatsapp/webhook`
- **Verify Token**: Value of `WHATSAPP_VERIFY_TOKEN`
- **Subscriptions**: `messages`, `message_template_status_update`

### SSL/TLS Required

Meta **requires HTTPS** for webhook URL. Use reverse proxy (nginx, Traefik, Cloudflare Tunnel) with valid certificate.

---

## Troubleshooting

| Issue | Cause | Fix |
|-------|-------|-----|
| `ready: false` in setup | Missing env vars | Set all `WHATSAPP_*` vars |
| Webhook verification fails | Wrong verify token | Match `WHATSAPP_VERIFY_TOKEN` in Meta and backend |
| 403 on webhook POST | Invalid signature | Check `WHATSAPP_APP_SECRET` matches Meta App Secret |
| "WhatsApp not connected" | No ToolConnection | Complete Embedded Signup flow |
| Messages not sending | Expired access token | Use permanent token or implement refresh |
| Notification not delivered | No `notification_to_number` | Set `WHATSAPP_NOTIFICATION_TO` or user must send first message |

---

## Compliance

- **No unofficial APIs** — Only Meta Cloud API (Graph API v18+)
- **No QR code scanning** — Embedded Signup is official onboarding
- **No linked-device simulation** — Each user connects their own WABA
- **Data Residency** — Meta handles; backend stores only tokens + metadata
- **Message Retention** — In-app audit log only; WhatsApp messages not stored
