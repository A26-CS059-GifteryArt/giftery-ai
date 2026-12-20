"""Layanan AI Puzzle Keycap Giftery Art: GET /health dan POST /keycap/draft."""
import secrets
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException

from . import engine, llm_engine, tfidf_engine
from .config import get_active_model_name, get_settings
from .schemas import DraftRequest, DraftResponse

app = FastAPI(title="Giftery AI - Puzzle Keycap", version="0.2.0")


def require_api_key(authorization: Optional[str] = Header(default=None)) -> None:
    """Bearer token dari AI_KEYCAP_API_KEY. Bila env kosong, autentikasi dinonaktifkan (dev lokal)."""
    expected = get_settings().api_key
    if not expected:
        return
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not secrets.compare_digest(token.strip().encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="Token tidak valid.", headers={"WWW-Authenticate": "Bearer"})


@app.get("/")
def root() -> dict:
    return {
        "service": "giftery-ai",
        "status": "ok",
        "model": get_active_model_name(),
        "health": "/health",
        "docs": "/docs",
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "model": get_active_model_name()}


@app.post("/keycap/draft", response_model=DraftResponse, dependencies=[Depends(require_api_key)])
def keycap_draft(request: DraftRequest) -> DraftResponse:
    provider = get_settings().provider
    if provider == "groq_llm":
        return llm_engine.build_draft(request, fallback=True)
    if provider == "tfidf_hybrid":
        return tfidf_engine.build_draft(request)
    return engine.build_draft(request)
