"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


@dataclass(frozen=True)
class Config:
    """Central configuration for CyberSage."""

    SECRET_KEY: str = os.getenv("FLASK_SECRET_KEY", "dev-cybersage-change-in-prod")
    HOST: str = os.getenv("HOST", "127.0.0.1")
    PORT: int = int(os.getenv("PORT", "5000"))
    DEBUG: bool = os.getenv("FLASK_DEBUG", "0") == "1"

    DATABASE_PATH: str = os.getenv(
        "DATABASE_PATH", str(BASE_DIR / "data" / "cybersage.db")
    )
    DEFAULT_TENANT_ID: str = os.getenv("DEFAULT_TENANT_ID", "org-cybersage-demo")

    # Hindsight configuration (https://hindsight.vectorize.io/)
    HINDSIGHT_BASE_URL: str = os.getenv(
        "HINDSIGHT_BASE_URL", "https://api.hindsight.vectorize.io"
    ).rstrip("/")
    HINDSIGHT_API_KEY: str = os.getenv("HINDSIGHT_API_KEY", "").strip()
    HINDSIGHT_BANK_PREFIX: str = os.getenv("HINDSIGHT_BANK_PREFIX", "cybersage").strip()
    HINDSIGHT_TIMEOUT: float = float(os.getenv("HINDSIGHT_TIMEOUT", "30.0"))

    # Groq LLM configuration (https://console.groq.com/)
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "").strip()
    GROQ_MODEL: str = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()
    GROQ_FALLBACK_MODEL: str = os.getenv(
        "GROQ_FALLBACK_MODEL", "qwen/qwen3-32b"
    ).strip()

    MAX_CONTENT_LENGTH: int = 2 * 1024 * 1024  # 2 MB max upload size

    @property
    def hindsight_configured(self) -> bool:
        """Return True when a Hindsight API key (or local self-hosted URL) is set."""
        if self.HINDSIGHT_API_KEY and not self.HINDSIGHT_API_KEY.startswith("your_"):
            return True
        return self.HINDSIGHT_BASE_URL.startswith(("http://localhost", "http://127.0.0.1"))

    @property
    def groq_configured(self) -> bool:
        """Return True when a non-placeholder Groq API key is set."""
        return bool(self.GROQ_API_KEY) and not self.GROQ_API_KEY.startswith("your_")
