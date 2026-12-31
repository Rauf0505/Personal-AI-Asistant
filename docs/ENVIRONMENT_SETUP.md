# Kanso AI — Environment Setup

## Quick Start (Development)

### Prerequisites

- **Python 3.12+** (for backend)
- **Node.js 22.22.2+, 24.15+, or 26+** (for the frontend, tests, and WhatsApp bridge dependencies)
- **uv** (Python package manager) — `pip install uv` or `curl -LsSf https://astral.sh/uv/install.sh | sh`
- **PostgreSQL 16** (optional for dev, required for prod)
- **Redis 7** (optional for dev, required for prod)

### Backend Setup

```bash
cd backend

# Install dependencies (uses uv.lock for reproducibility)
python -m uv sync

# Create .env from example (optional - SQLite works without)
cp .env.example .env
# Edit .env if needed (AI_API_KEY, etc.)

# Run database migrations (creates backend/kanso.db for SQLite)
python -m uv run alembic upgrade head

# Seed development user (private@kanso.local / devpassword123)
python -m uv run python -m app.seed

# Start API server
python -m uv run uvicorn app.main:app --reload --port 8000
```

**Verify:** `curl http://localhost:8000/api/health`

### Frontend Setup

```bash
cd frontend

# Install dependencies
npm ci

# Start development server
npm run dev
```

**Verify:** Open http://localhost:3000 — redirects to `/onboarding`

### Development User

After seeding:
- **Email:** `private@kanso.local`
- **Password:** `devpassword123`

---

## Environment Variables

### Backend (`.env`)

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `ENVIRONMENT` | No | `development` | `development` \| `production` |
| `DATABASE_URL` | No | `sqlite+aiosqlite:///./kanso.db` | Async SQLAlchemy URL |
| `SYNC_DATABASE_URL` | No | `sqlite:///./kanso.db` | Sync SQLAlchemy URL (Alembic) |
| `JWT_SECRET` | **Prod** | `dev-secret-change-in-production` | HS256 signing key (64+ chars in prod) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | `10080` (7 days) | JWT expiry |
| `DEFAULT_TIMEZONE` | No | `Asia/Karachi` | IANA timezone |
| `RUN_SCHEDULER_IN_API` | No | `true` | Run APScheduler in API process (dev only) |
| `CORS_ORIGINS` | No | `http://localhost:3000` | Comma-separated origins |
| `AI_PROVIDER` | No | `development` | `openai` \| `anthropic` \| `development` |
| `AI_API_KEY` | For AI | `` | OpenAI/Anthropic API key |
| `AI_MODEL` | No | `gpt-4o-mini` | Model name |
| `AI_BASE_URL` | No | `https://api.openai.com/v1` | API base URL |
| `STT_PROVIDER` | For Voice | `` | `openai` \| `elevenlabs` |
| `STT_API_KEY` | For Server STT | `` | Speech-to-text API key |
| `TTS_PROVIDER` | For Voice | `` | `openai` \| `elevenlabs` |
| `TTS_API_KEY` | For Server TTS | `` | Text-to-speech API key |
| `TTS_VOICE_ID` | For ElevenLabs | `` | Voice ID |
| `WHATSAPP_VERIFY_TOKEN` | For WhatsApp | `` | Webhook verify token |
| `WHATSAPP_APP_ID` | For WhatsApp | `` | Meta App ID |
| `WHATSAPP_APP_SECRET` | For WhatsApp | `` | Meta App Secret |
| `WHATSAPP_BUSINESS_ID` | For WhatsApp | `` | WhatsApp Business Account ID |
| `WHATSAPP_SIGNUP_CONFIG_ID` | For Meta signup | `` | Facebook Login for Business configuration ID, distinct from the WhatsApp Business Account ID |
| `WHATSAPP_PHONE_NUMBER_ID` | For WhatsApp | `` | Phone Number ID |
| `WHATSAPP_ACCESS_TOKEN` | For WhatsApp | `` | Permanent access token |
| `WHATSAPP_REDIRECT_URI` | For WhatsApp | `http://localhost:8000/api/integrations/whatsapp/callback` | OAuth callback |
| `WHATSAPP_NOTIFICATION_TO` | For Notifications | `` | Default WhatsApp notification target |
| `GOOGLE_CLIENT_ID` | For Google | `` | Google OAuth Client ID |
| `GOOGLE_CLIENT_SECRET` | For Google | `` | Google OAuth Client Secret |
| `GOOGLE_REDIRECT_URI` | For Google | `http://localhost:8000/api/integrations/google/callback` | OAuth callback |
| `GOOGLE_SCOPES` | No | `openid,email,profile,https://www.googleapis.com/auth/calendar,https://www.googleapis.com/auth/gmail.readonly,https://www.googleapis.com/auth/gmail.send` | OAuth scopes |

### Frontend (`.env.local`)

```bash
# Optional - defaults to http://localhost:8000
NEXT_PUBLIC_API_URL=http://localhost:8000
```

---

## Production Deployment (Docker Compose)

### Prerequisites

- Docker 24+ / Docker Compose 2+
- Domain name with DNS pointing to server
- SSL certificates (Let's Encrypt recommended)

### 1. Prepare Environment

```bash
# Copy and edit
cp .env.example .env

# Generate strong secrets
# JWT_SECRET: openssl rand -hex 32
# POSTGRES_PASSWORD: openssl rand -hex 16
```

### 2. Required Production Variables

```bash
# .env (production)
ENVIRONMENT=production
POSTGRES_PASSWORD=your-strong-postgres-password
JWT_SECRET=your-64-char-random-secret
CORS_ORIGINS=https://yourdomain.com
NEXT_PUBLIC_API_URL=https://yourdomain.com
RUN_SCHEDULER_IN_API=false

# At least one AI provider
AI_PROVIDER=openai
AI_API_KEY=sk-your-openai-key
AI_MODEL=gpt-4o-mini

# WhatsApp (if using)
WHATSAPP_VERIFY_TOKEN=your-random-verify-token
WHATSAPP_APP_ID=your-meta-app-id
WHATSAPP_APP_SECRET=your-meta-app-secret
WHATSAPP_BUSINESS_ID=your-waba-id
WHATSAPP_SIGNUP_CONFIG_ID=your-login-configuration-id
WHATSAPP_PHONE_NUMBER_ID=your-phone-number-id
WHATSAPP_ACCESS_TOKEN=your-permanent-access-token
WHATSAPP_REDIRECT_URI=https://yourdomain.com/api/integrations/whatsapp/callback
WHATSAPP_NOTIFICATION_TO=+15551234567

# Google (if using)
GOOGLE_CLIENT_ID=your-google-client-id
GOOGLE_CLIENT_SECRET=your-google-client-secret
GOOGLE_REDIRECT_URI=https://yourdomain.com/api/integrations/google/callback

# Voice (optional)
STT_PROVIDER=openai
STT_API_KEY=sk-your-key
TTS_PROVIDER=openai
TTS_API_KEY=sk-your-key
```

### 3. Deploy

```bash
# Build and start all services
docker compose up -d --build

# Check logs
docker compose logs -f api
docker compose logs -f scheduler
docker compose logs -f frontend

# Verify health
curl https://yourdomain.com/api/health
```

### 4. Service Details

| Service | Port | Health Check | Notes |
|---------|------|--------------|-------|
| `postgres` | 5432 | `pg_isready` | Data persisted in `kanso_pgdata` volume |
| `redis` | 6379 | `redis-cli ping` | Cache/broker in `kanso_redis` volume |
| `api` | 8000 | `/api/health` | Runs migrations on start |
| `scheduler` | — | Process alive | Separate worker for APScheduler |
| `frontend` | 3000 | HTTP 200 | Next.js standalone output |

### 5. Reverse Proxy (nginx Example)

```nginx
server {
    listen 80;
    server_name yourdomain.com;
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name yourdomain.com;

    ssl_certificate /etc/letsencrypt/live/yourdomain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/yourdomain.com/privkey.pem;

    # Frontend
    location / {
        proxy_pass http://frontend:3000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_cache_bypass $http_upgrade;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }

    # Backend API
    location /api/ {
        proxy_pass http://api:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_read_timeout 300s;  # For long-running AI requests
    }

    # WhatsApp Webhook (no auth, needs raw body)
    location /api/whatsapp/webhook {
        proxy_pass http://api:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        # Increase body limit for webhook payloads
        client_max_body_size 10M;
    }
}
```

---

## Database Migrations

### Development (SQLite)

```bash
cd backend
python -m uv run alembic upgrade head
```

### Production (PostgreSQL)

Automatic on container start (Dockerfile entrypoint):
```bash
uv run alembic upgrade head && uv run uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### Creating New Migration

```bash
cd backend
# After model changes
python -m uv run alembic revision --autogenerate -m "Description of changes"
# Review generated SQL in alembic/versions/
python -m uv run alembic upgrade head
```

---

## Running Tests

### Backend

```bash
cd backend
python -m uv run pytest -q          # All tests
python -m uv run pytest -q -v       # Verbose
python -m uv run pytest -k "test_name"  # Specific test
```

### Frontend

```bash
cd frontend
npm test              # Vitest (jsdom)
npm run lint          # ESLint
npm run build         # Production build verification
```

---

## Troubleshooting

### Backend Issues

| Issue | Solution |
|-------|----------|
| `uv: command not found` | Use `python -m uv` instead |
| `ModuleNotFoundError: app` | Run from `backend/` directory |
| `alembic: command not found` | `python -m uv run alembic` |
| `Database locked` | Delete `backend/kanso.db` and re-run migrations |
| `JWT_SECRET` warning | Set strong secret in `.env` |
| Timezone errors | Ensure `DEFAULT_TIMEZONE=Asia/Karachi` |

### Frontend Issues

| Issue | Solution |
|-------|----------|
| `localStorage` errors in tests | Already fixed with `esbuild: { jsx: "automatic" }` in vitest.config.ts |
| Build fails with BOM | Ensure `package.json` is UTF-8 without BOM |
| API calls fail | Check `NEXT_PUBLIC_API_URL` and CORS_ORIGINS |
| Theme not persisting | Check `localStorage` availability in browser |

### Docker Issues

| Issue | Solution |
|-------|----------|
| `postgres` health check fails | Check `POSTGRES_PASSWORD` matches in all services |
| `api` can't connect to postgres | Ensure `DATABASE_URL` uses `postgres` hostname |
| `scheduler` exits immediately | Check logs: `docker compose logs scheduler` |
| Frontend shows "Loading..." forever | Check `NEXT_PUBLIC_API_URL` reachable from browser |

### WhatsApp Issues

| Issue | Solution |
|-------|----------|
| "WhatsApp not configured" | Set all `WHATSAPP_*` env vars |
| Webhook verification fails | `WHATSAPP_VERIFY_TOKEN` must match Meta exactly |
| 403 on webhook POST | `WHATSAPP_APP_SECRET` must match Meta App Secret |
| Messages not sending | Check `WHATSAPP_ACCESS_TOKEN` valid; phone number verified |
| "No destination number" | Set `WHATSAPP_NOTIFICATION_TO` or user must message first |

### Google OAuth Issues

| Issue | Solution |
|-------|----------|
| 503 "Google OAuth not configured" | Set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` |
| Redirect URI mismatch | `GOOGLE_REDIRECT_URI` must match Google Cloud Console exactly |
| "Access blocked" | Add test users in Google Cloud OAuth consent screen |

---

## File Structure Reference

```
D:\Personal Ai Asistant\
├── backend/
│   ├── app/
│   │   ├── api/           # FastAPI routers
│   │   ├── agents/        # AI orchestrator, providers
│   │   ├── core/          # Config, security, time
│   │   ├── db/            # Session, base
│   │   ├── integrations/  # WhatsApp, Google
│   │   ├── models/        # SQLAlchemy entities
│   │   ├── notifications/ # Delivery engine
│   │   ├── scheduler/     # APScheduler engine
│   │   ├── services/      # Business logic, approval
│   │   ├── tools/         # Tool registry
│   │   └── workers/       # Scheduler worker
│   ├── alembic/           # Migrations
│   ├── tests/             # Pytest suite
│   ├── pyproject.toml     # Dependencies (uv)
│   ├── uv.lock            # Locked dependencies
│   ├── .env.example       # Template
│   └── Dockerfile         # Backend image
├── frontend/
│   ├── src/
│   │   ├── app/           # Next.js App Router pages
│   │   ├── components/    # React components
│   │   ├── lib/           # API client, utilities
│   │   └── test/          # Vitest setup
│   ├── package.json
│   ├── tailwind.config.ts
│   ├── vitest.config.ts
│   └── Dockerfile         # Frontend image
├── docker-compose.yml     # Full stack
├── Dockerfile.backend     # Backend image (root)
├── Dockerfile.frontend    # Frontend image (root)
├── .dockerignore
├── .env.example           # Root template
└── docs/                  # Documentation (this folder)
```

---

## Useful Commands

```bash
# Backend
cd backend
python -m uv run uvicorn app.main:app --reload          # Dev server
python -m uv run python -m app.seed                     # Seed dev user
python -m uv run alembic upgrade head                   # Migrate
python -m uv run alembic revision --autogenerate -m "msg"  # New migration
python -m uv run pytest                                 # Tests

# Frontend
cd frontend
npm run dev                                             # Dev server
npm run build                                           # Production build
npm run start                                           # Production server
npm test                                                # Vitest
npm run lint                                            # ESLint

# Docker
docker compose up -d --build                            # Full stack
docker compose logs -f api                              # API logs
docker compose logs -f scheduler                        # Scheduler logs
docker compose down -v                                  # Stop + remove volumes
docker compose exec api python -m app.seed              # Seed in container

# Database
docker compose exec postgres psql -U kanso -d kanso     # PostgreSQL shell
sqlite3 backend/kanso.db                                # SQLite shell (dev)
```
