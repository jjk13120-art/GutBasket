"""Application configuration for Daily Brew Tech Suite."""

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class Config:
    """Centralized configuration loaded from environment variables."""

    BASE_DIR = BASE_DIR
    DATA_DIR = BASE_DIR / "data"
    DATABASE_DIR = BASE_DIR / "database"

    SECRET_KEY = os.getenv("FLASK_SECRET_KEY") or "daily-brew-dev-session-key"
    DEBUG = _parse_bool(os.getenv("FLASK_DEBUG"), default=False)

    # Database
    DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{(DATABASE_DIR / 'daily_brew.db').as_posix()}")

    @staticmethod
    def get_db_path() -> Path:
        raw = os.getenv("DATABASE_URL", "")
        if raw.startswith("sqlite:///"):
            rel_or_abs = raw[len("sqlite:///"):]
            path = Path(rel_or_abs)
            if not path.is_absolute():
                path = BASE_DIR / path
            return path
        return BASE_DIR / "database" / "daily_brew.db"

    # LLM Configuration
    LLM_API_KEY = (os.getenv("LLM_API_KEY") or "").strip()
    LLM_PROVIDER = (os.getenv("LLM_PROVIDER") or "openai").strip().lower()
    LLM_MODEL = (os.getenv("LLM_MODEL") or "gpt-4o-mini").strip()
    LLM_API_BASE_URL = (os.getenv("LLM_API_BASE_URL") or "").strip()
    LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS") or 12.0)

    # File upload limits (5 MB max for CSV import)
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024

    # Session security
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
