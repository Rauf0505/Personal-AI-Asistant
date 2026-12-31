# Kanso AI

A personal assistant workspace built with Next.js and FastAPI. It includes tasks, reminders, calendar views, conversations, approvals, and optional integrations.

## Local development

Start the API (Python 3.12 and `uv` required):

```sh
cd backend
uv sync
uv run uvicorn app.main:app --port 8000
```

In a second terminal, start the frontend (Node.js 22.22.2+, 24.15+, or 26+):

```sh
cd frontend
npm ci
npm run dev
```

Open http://localhost:3000. Create the single owner account or, for local development only, run `uv run python -m app.seed` from `backend` to create the documented seed user. Additional registrations are disabled once an account exists. The local development database is excluded from Git.

## Install on a phone

Kanso is an installable web app. Deploy the frontend and backend behind a secure HTTPS address reachable from your phone, then open that address in the phone browser. On Android, choose **Install app** from the browser menu; on iPhone, open the site in Safari and choose **Share → Add to Home Screen**. The Settings page also explains these steps. The phone cannot use the computer's `localhost` address. The frontend proxies `/api` to the backend using `BACKEND_URL` (default `http://127.0.0.1:8000`; Docker uses `http://api:8000`). Set this when building the frontend if the backend uses another address.

Installation does not make the assistant an offline app: the server must remain reachable for account data and actions. The offline screen provides a retry link but does not queue changes. An actual phone install requires HTTPS (localhost is only a secure exception on the device itself).

## AI models

Open **Integrations → AI models**, select a provider, enter its API key, load its catalog, and select a model. The key is sent only to the selected provider for catalog and inference requests. OpenAI, Groq, Gemini, OpenRouter, NVIDIA NIM and Anthropic are supported. A provider catalog can include models that do not support chat, tool calls, or your account's billing plan; a catalog listing is not a guarantee of access.

Keys are encrypted in the database. In development, the encryption key is generated under `backend/.local-data/`. Docker Compose generates a separate key in the persistent `kanso_credentials` volume. Back up the key securely with the database; losing or changing it requires reconnecting providers. Outside Compose in production, set either a persistent `AI_CREDENTIALS_KEY_FILE` or an `AI_CREDENTIALS_ENCRYPTION_KEY` generated with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. Do not publish the key. Requests to the selected provider may include conversation history and relevant saved memories.

## WhatsApp

The official Meta integration requires separate Meta configuration. The optional personal-account QR connection uses an unofficial protocol and runs an isolated local bridge on demand. For local development it requires Node.js and frontend dependencies; Docker Compose includes the bridge. QR pairing currently links the device only; assistant message handling is not yet connected. Session files are stored under `backend/.local-data/`, or in the Compose `kanso_whatsapp` volume, and must remain private. After restarting the backend, use **Reconnect** to resume a saved session. To unlink it, reconnect first and then choose **Disconnect WhatsApp Web**.

See `docs/ENVIRONMENT_SETUP.md` for additional setup details. Some older documents describe planned behavior and should be verified against the current implementation before deployment.
