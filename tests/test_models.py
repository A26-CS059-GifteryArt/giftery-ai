"""Unit test untuk Kandidat A (`tfidf-hybrid-v1`) dan Kandidat B (`groq-gpt-oss-120b` mocked)."""
import json

import httpx

from app import llm_engine, tfidf_engine
from app.schemas import Constraints, Draft, DraftRequest
from app.validator import find_problems

SAMPLE_TEMPLATES = [
    {"id": "hi-biru", "title": "HI biru", "tone": "blue", "tags": ["simpel", "biru"]},
    {"id": "you-pastel", "title": "YOU pastel", "tone": "lavender", "tags": ["pastel", "lucu"]},
]


def test_tfidf_complete_and_minimal_and_oos():
    r1 = tfidf_engine.build_draft(
        DraftRequest(
            prompt="Buatkan keycap nama ADAM warna biru putih, font rounded, ukuran sedang, casing bubbly, dasar putih"
        )
    )
    assert r1.intent == "CREATE_KEYCAP_DESIGN"
    assert r1.modelName == "tfidf-hybrid-v1"
    assert r1.draft is not None and r1.draft.text == "ADAM"
    assert find_problems(r1.draft, Constraints()) == []

    r2 = tfidf_engine.build_draft(
        DraftRequest(prompt="buatkan desain untuk kata raka", constraints=Constraints(templates=SAMPLE_TEMPLATES))
    )
    assert r2.intent == "CREATE_KEYCAP_DESIGN"
    assert r2.draft is not None and r2.draft.text == "RAKA"
    assert "Inspirasi template" in r2.summary
    assert find_problems(r2.draft, Constraints()) == []

    r3 = tfidf_engine.build_draft(DraftRequest(prompt="berapa harga keycap 5 huruf?"))
    assert r3.intent == "OUT_OF_SCOPE"
    assert r3.draft is None
    assert r3.clarifications == []
    assert "Shopee" in r3.summary

    r4 = tfidf_engine.build_draft(DraftRequest(prompt="berikan saya rekomendasi desain untuk chat ?"))
    assert r4.intent == "ASK_RECOMMENDATION"
    assert find_problems(r4.draft, Constraints()) == []


def test_tfidf_multi_turn_preserves_fields():
    prev = Draft(
        text="ADAM",
        fontName="Rounded",
        size="Sedang",
        baseColorHex="#FFFFFF",
    )
    r = tfidf_engine.build_draft(
        DraftRequest(prompt="ganti warna dasar jadi hitam", previousDraft=prev)
    )
    assert r.intent == "UPDATE_KEYCAP_DRAFT"
    assert r.draft is not None
    assert r.draft.text == "ADAM"
    assert r.draft.baseColorHex == "#000000"
    assert r.draft.size == "Sedang"


def test_llm_engine_sanitizes_and_shows_templates(monkeypatch):
    fake_payload = {
        "intent": "CREATE_KEYCAP_DESIGN",
        "confidence": 0.94,
        "summary": "Draf keycap kata RAKA siap dilengkapi.",
        "draft": {
            "text": "RAKA",
            "fontName": "FontNgawur",  # harus disaring sanitize()
            "size": None,
            "baseColorHex": "#123456",  # warna di luar katalog, harus dibuang
            "letters": None,
        },
        "clarifications": [
            {"field": "letters.bodyColorHex", "question": "Warna tombol apa yang diinginkan?"},
            {"field": "baseColorHex", "question": "Warna dasar apa yang diinginkan?"},
        ],
    }

    def fake_call_groq(request, api_key, model, timeout_s=7.0):
        return fake_payload

    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setenv("GROQ_MODEL", "openai/gpt-oss-120b")
    monkeypatch.setattr(llm_engine, "_call_groq", fake_call_groq)

    resp = llm_engine.build_draft(
        DraftRequest(
            prompt="buatkan desain untuk kata raka",
            constraints=Constraints(templates=SAMPLE_TEMPLATES),
        )
    )
    assert resp.intent == "CREATE_KEYCAP_DESIGN"
    assert resp.modelName == "groq-gpt-oss-120b"
    assert resp.draft is not None
    assert resp.draft.text == "RAKA"
    assert resp.draft.fontName is None
    assert resp.draft.baseColorHex is None
    assert find_problems(resp.draft, Constraints()) == []
    assert "Inspirasi template" in resp.summary
    assert "HI biru" in resp.summary


def test_llm_engine_falls_back_on_timeout(monkeypatch):
    def fake_timeout(request, api_key, model, timeout_s=7.0):
        raise httpx.TimeoutException("timeout")

    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setattr(llm_engine, "_call_groq", fake_timeout)

    resp = llm_engine.build_draft(DraftRequest(prompt="keycap nama ADAM warna biru"), fallback=True)
    assert resp.modelName == "tfidf-hybrid-v1"
    assert resp.draft is not None and resp.draft.text == "ADAM"
    assert find_problems(resp.draft, Constraints()) == []
