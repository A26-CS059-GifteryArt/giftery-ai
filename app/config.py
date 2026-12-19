"""Konfigurasi layanan AI, dibaca dari environment variable atau file .env."""
import os
from dataclasses import dataclass
from typing import Optional

from dotenv import load_dotenv

load_dotenv()

# Nama model baseline default. Disimpan backend ke AiDraftLog.modelName.
MODEL_NAME = "rules-baseline-v0"
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"


@dataclass(frozen=True)
class Settings:
    api_key: Optional[str]
    provider: str
    groq_api_key: Optional[str]
    groq_model: str


def get_settings() -> Settings:
    """Dibaca setiap kali dipanggil agar mudah diubah saat pengujian."""
    key = os.getenv("AI_KEYCAP_API_KEY", "").strip()
    provider = os.getenv("AI_MODEL_PROVIDER", "rules").strip().lower() or "rules"
    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    groq_model = os.getenv("GROQ_MODEL", DEFAULT_GROQ_MODEL).strip() or DEFAULT_GROQ_MODEL
    return Settings(
        api_key=key or None,
        provider=provider,
        groq_api_key=groq_key or None,
        groq_model=groq_model,
    )


def get_active_model_name() -> str:
    settings = get_settings()
    if settings.provider == "groq_llm":
        short = settings.groq_model.split("/")[-1]
        return f"groq-{short}"
    if settings.provider == "tfidf_hybrid":
        return "tfidf-hybrid-v1"
    return MODEL_NAME
