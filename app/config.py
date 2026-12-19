"""Konfigurasi layanan AI, dibaca dari environment variable atau file .env."""
import os
from dataclasses import dataclass
from typing import Optional

from dotenv import load_dotenv

load_dotenv()

# Nama model/konfigurasi aktif. Disimpan backend ke AiDraftLog.modelName.
MODEL_NAME = "rules-baseline-v0"


@dataclass(frozen=True)
class Settings:
    api_key: Optional[str]


def get_settings() -> Settings:
    """Dibaca setiap kali dipanggil agar mudah diubah saat pengujian."""
    key = os.getenv("AI_KEYCAP_API_KEY", "").strip()
    return Settings(api_key=key or None)