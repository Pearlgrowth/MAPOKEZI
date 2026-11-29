"""Settings from .env and hospital rules from config/*.yaml."""
from functools import lru_cache
from datetime import date
from pathlib import Path

import yaml
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = ROOT / "config"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    anthropic_api_key: str = ""
    anthropic_model: str = "claude-haiku-5-5"
    claude_enabled: bool = True

    at_username: str = "sandbox"
    at_api_key: str = ""
    at_sender_id: str = ""
    sms_enabled: bool = False

    demo_mode: bool = True
    database_url: str = "sqlite:///./mapokezi.db"
    secret_key: str = "change-me"
    timezone: str = "Africa/Nairobi"
    demo_date: date = date(2026, 12, 1)
    demo_time: str = "08:20"
    allowed_origins: str = "http://localhost:5173"

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


@lru_cache
def load_rules(name: str) -> dict:
    """Load config/<name>.yaml. Thresholds live here, never hard-coded."""
    return yaml.safe_load((CONFIG_DIR / f"{name}.yaml").read_text(encoding="utf-8")) or {}
