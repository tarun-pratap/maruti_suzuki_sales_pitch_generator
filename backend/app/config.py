"""Runtime configuration from environment (.env). No secrets have defaults."""

from __future__ import annotations

from datetime import date
from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(ROOT / ".env", ROOT / "backend" / ".env"), extra="ignore")

    environment: str = Field(default="development")  # development | test | production-like
    database_url: str = "postgresql+psycopg://truevalue:truevalue@127.0.0.1:5434/truevalue"
    session_secret: SecretStr = SecretStr("")
    session_hours: int = 10
    public_base_url: str = "http://127.0.0.1:8000"
    allowed_origins: str = "http://127.0.0.1:5173,http://localhost:5173,http://127.0.0.1:8000,http://localhost:8000"
    secure_cookies: bool = False

    openai_api_key: SecretStr | None = None
    openai_model: str | None = None  # capable model: select_hooks + compose
    openai_fast_model: str | None = None  # small model: interpret_needs, classify_objection, semantic_check
    openai_timeout_s: float = 45.0
    # Optional, for reasoning models (gpt-5.x / o-series): none|minimal|low|medium|high. Empty = provider default.
    openai_reasoning_effort: str | None = None
    openai_fast_reasoning_effort: str | None = None
    enable_cloud_tts: bool = False
    openai_tts_model: str | None = None
    openai_tts_voice: str | None = None

    media_root: Path = ROOT / "data" / "media"
    reference_date: date | None = None  # demo clock; defaults to today
    generation_rate_per_min: int = 12
    public_generation_rate_per_hour: int = 6
    login_rate_per_min: int = 10
    proposal_expiry_days: int = 14
    demo_password: SecretStr = SecretStr("")  # local demo users only; empty → documented default
    frontend_dist: Path = ROOT / "frontend" / "dist"

    def today(self) -> date:
        return self.reference_date or date.today()

    @property
    def ai_configured(self) -> bool:
        return bool(self.openai_api_key and self.openai_api_key.get_secret_value() and self.openai_model)


@lru_cache
def get_settings() -> Settings:
    return Settings()
