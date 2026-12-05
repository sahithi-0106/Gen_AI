"""
Configuration Layer for Individual Faculty Development Summary.

Loads environment variables from the `.env` file using python-dotenv
and exposes centralized, typed application settings.
"""

import os
from functools import lru_cache
from pathlib import Path
from dotenv import load_dotenv

# Resolve backend root directory (parent of `app/`)
BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"

# Load environment variables from .env if present
load_dotenv(dotenv_path=ENV_PATH)


class Settings:
    """Centralized application settings loaded from environment variables."""

    APP_NAME: str = "Individual Faculty Development Summary"
    APP_DESCRIPTION: str = (
        "Production-oriented REST API for tracking faculty development programmes (FDPs), "
        "generating analytics, AI-assisted appraisal summaries via Groq, and PDF reports."
    )
    APP_VERSION: str = "1.0.0"
    API_PREFIX: str = "/api"

    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development").strip().lower()

    # Database configuration
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./faculty_development.db")

    # Groq AI configuration (never exposed in API responses)
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    GROQ_MODEL: str = "openai/gpt-oss-120b"

    # CORS configuration
    FRONTEND_URL: str = os.getenv("FRONTEND_URL", "http://localhost:5173").strip()

    @property
    def allowed_origins(self) -> list[str]:
        """
        Return allowed CORS origins.
        Never permits wildcard `*` origins; always validates configured FRONTEND_URL
        values and adds Vite's local dev URLs in development mode.
        """
        origins: list[str] = []
        if self.FRONTEND_URL:
            # Support comma-separated URLs if multiple are provided
            for origin in self.FRONTEND_URL.split(","):
                cleaned = origin.strip().rstrip("/")
                if cleaned and cleaned != "*" and cleaned not in origins:
                    origins.append(cleaned)

        if self.ENVIRONMENT == "development":
            dev_origins = ["http://localhost:5173", "http://127.0.0.1:5173"]
            for dev_origin in dev_origins:
                if dev_origin not in origins:
                    origins.append(dev_origin)

        return origins


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()


settings = get_settings()
