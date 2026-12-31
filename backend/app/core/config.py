from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(ROOT / ".env"), extra="ignore")

    app_name: str = "Kanso AI"
    environment: str = "development"
    database_url: str = f"sqlite+aiosqlite:///{(ROOT / 'kanso.db').as_posix()}"
    sync_database_url: str = f"sqlite:///{(ROOT / 'kanso.db').as_posix()}"
    redis_url: str = "redis://localhost:6379/0"
    jwt_secret: str = "dev-only-change-this-secret-before-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24 * 7
    run_scheduler_in_api: bool = True
    default_timezone: str = "Asia/Karachi"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # AI provider abstraction
    ai_provider: str = "openai"  # openai | anthropic | development
    ai_api_key: str = ""
    ai_credentials_encryption_key: str = ""
    ai_credentials_key_file: str = ""
    ai_model: str = "gpt-4o-mini"
    ai_base_url: str = "https://api.openai.com/v1"
    ai_system_prompt: str = (
        "You are Kanso AI, a calm, direct, approval-first personal executive assistant. "
        "Always state what you understood, what you will do, and whether approval is required. "
        "Never invent external results. Use tools when an action is requested."
    )
    stt_provider: str = "openai"  # openai | browser
    stt_api_key: str = ""
    stt_model: str = "whisper-1"
    tts_provider: str = "openai"  # openai | browser
    tts_api_key: str = ""
    tts_model: str = "tts-1"

    # Meta WhatsApp Business Platform
    whatsapp_verify_token: str = ""
    whatsapp_app_id: str = ""
    whatsapp_app_secret: str = ""
    whatsapp_business_id: str = ""
    whatsapp_signup_config_id: str = ""
    whatsapp_phone_number_id: str = ""
    whatsapp_access_token: str = ""
    whatsapp_api_version: str = "v21.0"
    whatsapp_webhook_secret: str = ""
    whatsapp_redirect_uri: str = "http://localhost:8000/api/integrations/whatsapp/callback"
    whatsapp_notification_to: str = ""

    # Google OAuth
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8000/api/integrations/google/callback"
    google_scopes: str = "openid email profile https://www.googleapis.com/auth/calendar https://www.googleapis.com/auth/gmail.modify"

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
