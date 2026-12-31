# Kanso AI

A personal assistant workspace built with Next.js and FastAPI. It includes tasks, reminders, calendar views, conversations, approvals, and optional integrations.

## Local development

Start the API (Python 3.12 and `uv` required):

```sh
cd backend
uv sync
uv run uvicorn app.main:app --port 8000
```

In a second terminal, start the frontend (Node.js 20 or later):

```sh
cd frontend
npm ci
npm run dev
```

Open http://localhost:3000. Create the single owner account or, for local development only, run `uv run python -m app.seed` from `backend` to create the documented seed user. Additional registrations are disabled once an account exists. The local development database is excluded from Git.

## AI models

Open **Integrations → AI models**, select a provider, enter its API key, load its catalog, and select a model. The key is sent only to the selected provider for catalog and inference requests. OpenAI, Groq, Gemini, OpenRouter, NVIDIA NIM and Anthropic are supported. A provider catalog can include models that do not support chat, tool calls, or your account's billing plan; a catalog listing is not a guarantee of access.

Keys are encrypted in the database. In development, the encryption key is generated under `backend/.local-data/`; back it up securely with the database if the connections must survive a move. In production, set a persistent `AI_CREDENTIALS_ENCRYPTION_KEY` in the environment, generated with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. Losing or changing this key requires reconnecting providers. Do not publish it. Requests to the selected provider may include conversation history and relevant saved memories.

## WhatsApp

The official Meta integration requires separate Meta configuration. The optional personal-account QR connection uses an unofficial protocol and runs an isolated local bridge on demand. It requires Node.js and the frontend dependencies on the backend host; the current Docker image does not include that bridge. QR pairing currently links the device only; assistant message handling is not yet connected. Session files are stored under `backend/.local-data/` and must remain private. Reconnect after restarting the backend.

See `docs/ENVIRONMENT_SETUP.md` for additional setup details. Some older documents describe planned behavior and should be verified against the current implementation before deployment.
