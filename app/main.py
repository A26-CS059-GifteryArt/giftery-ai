"""Layanan AI Puzzle Keycap Giftery Art: GET /health dan POST /keycap/draft."""
import secrets
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException

from .config import MODEL_NAME, get_settings
from .engine import build_draft
from .schemas import DraftRequest, DraftResponse

app = FastAPI(title="Giftery AI - Puzzle Keycap", version="0.1.0")


def require_api_key(authorization: Optional[str] = Header(default=None)) -> None:
    """Bearer token dari AI_KEYCAP_API_KEY. Bila env kosong, autentikasi dinonaktifkan (dev lokal)."""
    expected = get_settings().api_key
    if not expected:
        return
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not secrets.compare_digest(token.strip().encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="Token tidak valid.", headers={"WWW-Authenticate": "Bearer"})


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "model": MODEL_NAME}


@app.post("/keycap/draft", response_model=DraftResponse, dependencies=[Depends(require_api_key)])
def keycap_draft(request: DraftRequest) -> DraftResponse:
    return build_draft(request)