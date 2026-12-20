"""Kandidat A: Intent classifier TF-IDF (word+char) + hybrid slot extractor (`tfidf-hybrid-v1`)."""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import joblib

from . import engine
from .schemas import (
    Clarification,
    Constraints,
    Draft,
    DraftLetter,
    DraftRequest,
    DraftResponse,
)
from .validator import sanitize

MODEL_NAME = "tfidf-hybrid-v1"
MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "intent_tfidf.joblib"

_WEB_OTHER_RE = re.compile(
    r"\b(clicker|fidget|keychain|gantungan|uv|png|upload|kode desain|3mf)\b",
    re.IGNORECASE,
)
OOS_ADMIN_SUMMARY = (
    "Asisten AI ini hanya melayani perancangan draf Puzzle Keycap di website. "
    "Untuk pertanyaan harga, diskon/bulk, ongkir, stok, atau lainnya, silakan hubungi admin di Shopee/Tokopedia."
)
OOS_WEB_SUMMARY = (
    "Asisten AI ini hanya melayani perancangan Puzzle Keycap. "
    "Untuk produk atau fitur lain seperti Fidget Clicker atau Gantungan Kunci UV, silakan pilih menu generator yang sesuai di website."
)


@lru_cache(maxsize=1)
def _load_bundle() -> Optional[Dict]:
    if not MODEL_PATH.exists():
        return None
    return joblib.load(MODEL_PATH)


def predict_intent(prompt: str, has_previous: bool) -> Tuple[str, float]:
    bundle = _load_bundle()
    if bundle is None:
        return "CREATE_KEYCAP_DESIGN", 0.5
    pipe = bundle["pipeline"]
    prefix = "__HAS_PREV__ " if has_previous else ""
    text = f"{prefix}{prompt.strip()}"
    if hasattr(pipe, "predict_proba"):
        probs = pipe.predict_proba([text])[0]
        best_idx = int(probs.argmax())
        return str(pipe.classes_[best_idx]), round(float(probs[best_idx]), 4)
    label = str(pipe.predict([text])[0])
    return label, 0.75


def _oos_summary(prompt: str) -> str:
    if _WEB_OTHER_RE.search(prompt):
        return OOS_WEB_SUMMARY
    return OOS_ADMIN_SUMMARY


def build_draft(request: DraftRequest) -> DraftResponse:
    constraints: Constraints = request.constraints
    previous = sanitize(request.previousDraft, constraints)
    has_previous = bool(
        previous and (previous.text or previous.fontName or previous.size or previous.baseColorHex)
    )

    if not has_previous and engine.is_noise(request.prompt):
        return DraftResponse(
            intent="OUT_OF_SCOPE",
            modelName=MODEL_NAME,
            confidence=0.95,
            summary=OOS_ADMIN_SUMMARY,
            draft=None,
            clarifications=[],
        )

    pred_intent, confidence = predict_intent(request.prompt, has_previous)
    if has_previous:
        pred_intent = "UPDATE_KEYCAP_DRAFT"

    if pred_intent == "OUT_OF_SCOPE" and not has_previous:
        return DraftResponse(
            intent="OUT_OF_SCOPE",
            modelName=MODEL_NAME,
            confidence=confidence,
            summary=_oos_summary(request.prompt),
            draft=None,
            clarifications=[],
        )

    # Gunakan kembali ekstraksi slot deterministik + guardrail sanitize() dari engine.py
    base_resp = engine.build_draft(request)

    if pred_intent == "ASK_RECOMMENDATION" and not has_previous:
        summary = base_resp.summary
        if constraints.templates and "Inspirasi template" not in summary:
            suggested = engine._recommend_templates(request.prompt, constraints.templates, limit=3)
            if suggested:
                names = ", ".join(f'"{tpl.title}"' for tpl in suggested)
                summary += f" Inspirasi template yang bisa dipilih: {names}."
        return DraftResponse(
            intent="ASK_RECOMMENDATION",
            modelName=MODEL_NAME,
            confidence=confidence,
            summary=summary,
            draft=base_resp.draft,
            clarifications=base_resp.clarifications,
        )

    # Pastikan hasil jika TF-IDF memprediksi CREATE/UPDATE tetapi engine mengira OOS
    if base_resp.intent == "OUT_OF_SCOPE" and pred_intent in {"CREATE_KEYCAP_DESIGN", "UPDATE_KEYCAP_DRAFT"}:
        # Tidak ada slot valid yang dikenali; tetap jangan mengarang field
        summary = "Belum ada detail keycap yang dikenali dari permintaan ini."
        if constraints.templates and not has_previous:
            suggested = engine._recommend_templates(request.prompt, constraints.templates, limit=3)
            if suggested:
                names = ", ".join(f'"{tpl.title}"' for tpl in suggested)
                summary += f" Inspirasi template yang bisa dipilih: {names}."
        clarifications = [
            Clarification(
                field="text",
                question=f"Nama atau teks apa yang ingin dipakai pada keycap? (maksimal {constraints.maxLength} karakter, huruf A-Z atau angka 0-9)",
            ),
            Clarification(field="letters.bodyColorHex", question="Warna apa yang diinginkan untuk tombol dan hurufnya?"),
            Clarification(field="baseColorHex", question="Warna dasar (base) apa yang ingin dipakai?"),
            Clarification(field="size", question=f"Ukuran tombol apa yang diinginkan: {', '.join(constraints.sizes)}?"),
            Clarification(
                field="letters.casingStyle",
                question=f"Gaya casing apa yang diinginkan: {' atau '.join(constraints.casingStyles)}?",
            ),
        ]
        return DraftResponse(
            intent=pred_intent,
            modelName=MODEL_NAME,
            confidence=confidence,
            summary=summary,
            draft=previous,
            clarifications=clarifications,
        )

    return DraftResponse(
        intent=pred_intent if pred_intent in {"CREATE_KEYCAP_DESIGN", "UPDATE_KEYCAP_DRAFT", "ASK_RECOMMENDATION"} else base_resp.intent,
        modelName=MODEL_NAME,
        confidence=confidence,
        summary=base_resp.summary,
        draft=base_resp.draft,
        clarifications=base_resp.clarifications,
    )
