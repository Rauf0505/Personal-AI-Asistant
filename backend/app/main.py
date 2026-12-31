from __future__ import annotations

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.core.config import settings
from app.db.session import init_db, async_engine
from app.scheduler.engine import start_scheduler, stop_scheduler
from app.api import auth, core_routes, channels, voice, ai_connections


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    if settings.run_scheduler_in_api:
        start_scheduler()
    yield
    if settings.run_scheduler_in_api:
        stop_scheduler()
    from app.integrations.whatsapp_web import close_all
    await close_all()
    await async_engine.dispose()


app = FastAPI(title="Kanso AI API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api")
app.include_router(core_routes.router, prefix="/api")
app.include_router(channels.router, prefix="/api")
app.include_router(channels.whatsapp_router, prefix="/api")
app.include_router(voice.router, prefix="/api")
app.include_router(ai_connections.router, prefix="/api")


@app.get("/api/health")
async def health():
    async with async_engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
    return {"status": "ok", "environment": settings.environment, "ai_provider": settings.ai_provider if settings.ai_api_key else "development"}
