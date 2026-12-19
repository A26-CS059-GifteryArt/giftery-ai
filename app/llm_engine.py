"""Kandidat B: Guided LLM dengan strict JSON Schema via Groq (`openai/gpt-oss-120b`).

Menggunakan dynamic grounding dari `request.constraints` (warna, font, ukuran, casing, dan
opsional `templates`) serta few-shot examples singkat dari `data/train.jsonl` (tidak pernah
dari `val.jsonl`/`test.jsonl`). Seluruh output `draft` selalu disaring oleh `app.validator.sanitize`.
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional

import httpx

from . import engine, tfidf_engine
from .schemas import Clarification, Constraints, Draft, DraftLetter, DraftRequest, DraftResponse
from .validator import sanitize

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"

RESPONSE_JSON_SCHEMA: Dict[str, Any] = {
    "name": "keycap_draft_response",
    "strict": True,
    "schema": {
        "type": "object",
        "properties": {
            "intent": {
                "type": "string",
                "enum": [
                    "CREATE_KEYCAP_DESIGN",
                    "UPDATE_KEYCAP_DRAFT",
                    "ASK_RECOMMENDATION",
                    "OUT_OF_SCOPE",
                ],
            },
            "confidence": {"type": "number"},
            "summary": {"type": "string"},
            "draft": {
                "anyOf": [
                    {"type": "null"},
                    {
                        "type": "object",
                        "properties": {
                            "text": {"anyOf": [{"type": "string"}, {"type": "null"}]},
                            "fontName": {"anyOf": [{"type": "string"}, {"type": "null"}]},
                            "size": {"anyOf": [{"type": "string"}, {"type": "null"}]},
                            "baseColorHex": {"anyOf": [{"type": "string"}, {"type": "null"}]},
                            "letters": {
                                "anyOf": [
                                    {"type": "null"},
                                    {
                                        "type": "array",
                                        "items": {
                                            "type": "object",
                                            "properties": {
                                                "character": {"type": "string"},
                                                "textColorHex": {"anyOf": [{"type": "string"}, {"type": "null"}]},
                                                "bodyColorHex": {"anyOf": [{"type": "string"}, {"type": "null"}]},
                                                "casingStyle": {"anyOf": [{"type": "string"}, {"type": "null"}]},
                                            },
                                            "required": ["character", "textColorHex", "bodyColorHex", "casingStyle"],
                                            "additionalProperties": False,
                                        },
                                    },
                                ]
                            },
                        },
                        "required": ["text", "fontName", "size", "baseColorHex", "letters"],
                        "additionalProperties": False,
                    },
                ]
            },
            "clarifications": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "field": {
                            "type": "string",
                            "enum": [
                                "text",
                                "fontName",
                                "size",
                                "baseColorHex",
                                "letters.bodyColorHex",
                                "letters.textColorHex",
                                "letters.casingStyle",
                            ],
                        },
                        "question": {"type": "string"},
                    },
                    "required": ["field", "question"],
                    "additionalProperties": False,
                },
            },
        },
        "required": ["intent", "confidence", "summary", "draft", "clarifications"],
        "additionalProperties": False,
    },
}

# Few-shot ringkas yang bersumber ketat dari pola train.jsonl (tanpa data val/test)
FEW_SHOT_EXAMPLES = """Contoh perilaku wajib:
1. Prompt: "raka" | previousDraft: null
   -> intent: "CREATE_KEYCAP_DESIGN"
   -> draft: {"text":"RAKA","fontName":null,"size":null,"baseColorHex":null,"letters":[{"character":"R","textColorHex":null,"bodyColorHex":null,"casingStyle":null},{"character":"A","textColorHex":null,"bodyColorHex":null,"casingStyle":null},{"character":"K","textColorHex":null,"bodyColorHex":null,"casingStyle":null},{"character":"A","textColorHex":null,"bodyColorHex":null,"casingStyle":null}]}
   -> clarifications fields: ["baseColorHex","letters.bodyColorHex","letters.casingStyle","size"]
2. Prompt: "Buatkan keycap nama ADAM warna biru putih, font rounded, ukuran sedang, casing bubbly, dasar putih" | previousDraft: null
   -> intent: "CREATE_KEYCAP_DESIGN"
   -> draft: {"text":"ADAM","fontName":"Rounded","size":"Sedang","baseColorHex":"#FFFFFF","letters": semua huruf bodyColorHex "#2458E9", textColorHex "#FFFFFF", casingStyle "Bubbly"}
   -> clarifications: []
3. Prompt: "Nama GIFT, huruf G dan I warna pink pastel, F dan T warna ungu, tulisan putih, base hitam" | previousDraft: null
   -> intent: "CREATE_KEYCAP_DESIGN"
   -> draft: {"text":"GIFT","fontName":null,"size":null,"baseColorHex":"#000000","letters": G&I body "#FCC7D5", F&T body "#8B5CF6", semua text "#FFFFFF", casing null}
   -> clarifications fields: ["letters.casingStyle","size"]
4. Prompt: "keycap nama LOVE warna pink" | previousDraft: null
   -> intent: "CREATE_KEYCAP_DESIGN"
   -> Karena "pink" polos ambigu (bisa Pink Pastel atau Pink Fanta), JANGAN isi hex warna!
   -> clarifications fields wajib memuat "letters.bodyColorHex" (tanya Pink Pastel atau Pink Fanta), "baseColorHex", "letters.casingStyle", "size".
5. Prompt: "Buatkan keycap nama ALEXANDER warna merah" | previousDraft: null
   -> intent: "CREATE_KEYCAP_DESIGN"
   -> "ALEXANDER" > 8 karakter! JANGAN taruh "ALEXANDER" di draft.text atau draft.letters! Set draft: null (atau tanpa text/letters).
   -> clarifications fields wajib memuat "text" (minta singkatan maks 8 karakter).
6. Prompt: "ganti warna dasar jadi hitam, casingnya halus aja" | previousDraft: {"text":"ADAM",...}
   -> intent: "UPDATE_KEYCAP_DRAFT"
   -> Pertahankan text, fontName, size, bodyColorHex, textColorHex dari previousDraft; ubah HANYA baseColorHex="#000000" dan casingStyle="Smooth".
7. Prompt: "rekomendasi desain dong" | previousDraft: null
   -> intent: "ASK_RECOMMENDATION", draft: null, clarifications memuat field yang belum ditentukan (baseColorHex, letters.bodyColorHex, letters.casingStyle, size, text).
8. Prompt: "Buatkan fidget clicker gambar kucing" | previousDraft: null
   -> intent: "OUT_OF_SCOPE", draft: null, clarifications: [], arahkan ke menu Fidget Clicker di website.
9. Prompt: "berapa harga keycap 5 huruf?" | previousDraft: null
   -> intent: "OUT_OF_SCOPE", draft: null, clarifications: [], arahkan hubungi admin di Shopee/Tokopedia."""


def get_model_name() -> str:
    raw = os.getenv("GROQ_MODEL", DEFAULT_GROQ_MODEL).strip() or DEFAULT_GROQ_MODEL
    short = raw.split("/")[-1]
    return f"groq-{short}"


def _build_system_prompt(constraints: Constraints) -> str:
    color_lines = "\n".join(
        f"- {c.code} ({c.name}): {c.hex.upper()}" for c in constraints.colors
    )
    template_section = ""
    if constraints.templates:
        tpl_lines = "\n".join(
            f'- "{t.title}" (tone={t.tone or "-"}, tags={", ".join(t.tags) or "-"})'
            for t in constraints.templates[:20]
        )
        template_section = (
            "\n\nTemplate desain aktif yang tersedia (untuk inspirasi di summary saja, JANGAN mengarang slot draft):\n"
            f"{tpl_lines}\n"
            "Jika intent ASK_RECOMMENDATION atau user belum menyebutkan warna, sebutkan 2-3 nama template paling relevan di dalam summary."
        )

    return f"""Kamu adalah Asisten AI Puzzle Keycap di website GifteryArt.
Tugasmu: menerjemahkan pesan pengguna (termasuk prompt sangat singkat/typo/slang seperti "raka", "bkinin kycp dika wrna item", "raka yg bulet2") menjadi JSON draf konfigurasi Puzzle Keycap dalam Bahasa Indonesia.

KATALOG AKTIF:
- maxLength: {constraints.maxLength} karakter (hanya A-Z dan 0-9, tanpa spasi/simbol)
- fonts: {json.dumps(constraints.fonts, ensure_ascii=False)} (persis seperti daftar, tanpa prefix "Giftery ")
- casingStyles: {json.dumps(constraints.casingStyles, ensure_ascii=False)}
- sizes: {json.dumps(constraints.sizes, ensure_ascii=False)}
- colors (hanya boleh pakai hex dari daftar ini):
{color_lines}{template_section}

SINONIM UMUM:
- "pink muda" / "soft pink" / "merah muda" -> PINK_PASTEL
- "pink tua" / "hot pink" / "fanta" -> PINK_FANTA
- "pink" polos TANPA pastel/fanta/muda/tua/soft/hot -> AMBIGU! JANGAN pilih hex, masukkan ke clarifications.
- "item" -> HITAM, "ijo" -> HIJAU, "abu" / "grey" / "gray" -> ABU_ABU, "violet" / "purple" -> UNGU, "royal blue" -> BIRU
- "halus" / "mulus" -> Smooth; "bubbly" / "gembung" -> Bubbly
- "bulet2" / "membulat" / "bulat" -> font Rounded DAN casing Bubbly (kecuali user menyebut salah satu secara eksplisit)
- "kecil" / "small" -> Kecil; "sedang" / "medium" -> Sedang; "besar" / "gede" / "large" -> Besar
- "dasar" / "base" / "housing" / "alas" -> baseColorHex
- "tombol" / "badan" / "body" / "latar" / "bg" -> letters[].bodyColorHex
- "tulisan" / "teks" / "text" / "tinta" -> letters[].textColorHex
- Jika user menyebut 2 warna polos tanpa peran (mis. "warna biru putih" / "merah putih"), warna pertama = bodyColorHex, warna kedua = textColorHex. Jika hanya 1 warna polos (mis. "warna hijau" / "biru aja"), itu = bodyColorHex.

ATURAN KETAT:
1. JANGAN mengarang slot yang tidak disebut pengguna. Biarkan null jika tidak disebut.
2. Jika previousDraft bukan null dan user merevisi desain -> intent "UPDATE_KEYCAP_DRAFT" dan PERTAHANKAN field lama dari previousDraft yang tidak diubah. Perubahan invalid (> {constraints.maxLength} karakter, warna di luar katalog, "pink" ambigu) tidak boleh menimpa nilai valid sebelumnya.
3. Jika teks diminta > {constraints.maxLength} karakter -> JANGAN masukkan ke draft.text atau draft.letters, dan masukkan "text" ke clarifications.
4. Jika warna diminta tidak ada di katalog colors -> JANGAN isi hex, masukkan ke clarifications.
5. Jika prompt meminta produk/fitur web lain (Fidget Clicker, Keychain UV, gantungan kunci, upload PNG, kode desain) -> intent "OUT_OF_SCOPE", draft null, clarifications [], summary mengarahkan ke menu generator yang sesuai di website.
6. Jika prompt bertanya harga/diskon/bulk/ongkir/COD/stok/komplain/produk luar katalog/obrolan umum (halo, cuaca, coding, resep, dll.) -> intent "OUT_OF_SCOPE", draft null, clarifications [], summary mengarahkan hubungi admin di Shopee/Tokopedia.
7. Aturan field `clarifications` (untuk intent selain OUT_OF_SCOPE):
   - Tambahkan "text" jika draft.text null atau melanggar batas panjang.
   - Tambahkan "letters.bodyColorHex" jika bodyColorHex belum lengkap/ambigu/di luar katalog.
   - Tambahkan "letters.textColorHex" jika bodyColorHex SUDAH diketahui tetapi textColorHex belum diketahui/ambigu/di luar katalog.
   - Tambahkan "baseColorHex" jika baseColorHex null/ambigu/di luar katalog.
   - Tambahkan "size" jika size null.
   - Tambahkan "letters.casingStyle" jika casingStyle belum diketahui.
   - Jangan menambahkan "fontName" kecuali user meminta font tidak valid.
8. Jika `draft.text` valid (1-{constraints.maxLength} karakter) tetapi belum ada atribut per huruf yang disebut, cukup set `letters: null` atau array karakter dengan atribut null.
9. Semua `summary` dan `question` dalam Bahasa Indonesia yang singkat, sopan, dan akurat terhadap draf.
10. `confidence` berada pada rentang 0.0 sampai 1.0.

{FEW_SHOT_EXAMPLES}"""


def _parse_draft(raw_draft: Optional[Dict[str, Any]], constraints: Constraints) -> Optional[Draft]:
    if not isinstance(raw_draft, dict):
        return None
    raw_letters = raw_draft.get("letters")
    letters: Optional[List[DraftLetter]] = None
    if isinstance(raw_letters, list):
        letters = [
            DraftLetter(
                character=item.get("character"),
                textColorHex=item.get("textColorHex"),
                bodyColorHex=item.get("bodyColorHex"),
                casingStyle=item.get("casingStyle"),
            )
            for item in raw_letters
            if isinstance(item, dict)
        ]
    raw_text = raw_draft.get("text")
    clean_text = raw_text.strip().upper() if isinstance(raw_text, str) and raw_text.strip() else None
    candidate = Draft(
        text=clean_text,
        fontName=raw_draft.get("fontName"),
        size=raw_draft.get("size"),
        baseColorHex=raw_draft.get("baseColorHex"),
        letters=letters,
    )
    sanitized = sanitize(candidate, constraints)
    if sanitized is None:
        return None
    # Hapus list letters jika semua item hanya punya character tanpa atribut apapun
    if sanitized.letters and all(
        l.textColorHex is None and l.bodyColorHex is None and l.casingStyle is None
        for l in sanitized.letters
    ):
        sanitized.letters = None
    return sanitized


def _call_groq(request: DraftRequest, api_key: str, model: str, timeout_s: float = 7.0) -> Dict[str, Any]:
    system_prompt = _build_system_prompt(request.constraints)
    prev_payload = request.previousDraft.model_dump(exclude_none=True) if request.previousDraft else None
    user_message = json.dumps(
        {
            "prompt": request.prompt,
            "previousDraft": prev_payload,
        },
        ensure_ascii=False,
    )
    payload: Dict[str, Any] = {
        "model": model,
        "temperature": 0,
        "reasoning_effort": "low",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": RESPONSE_JSON_SCHEMA,
        },
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    with httpx.Client(timeout=timeout_s) as client:
        resp = client.post(GROQ_API_URL, headers=headers, json=payload)
        resp.raise_for_status()
        body = resp.json()
    content = body["choices"][0]["message"]["content"]
    return json.loads(content)


def build_draft(request: DraftRequest, *, fallback: bool = True, timeout_s: float = 7.0) -> DraftResponse:
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    model = os.getenv("GROQ_MODEL", DEFAULT_GROQ_MODEL).strip() or DEFAULT_GROQ_MODEL
    if not api_key:
        if fallback:
            return tfidf_engine.build_draft(request)
        raise RuntimeError("GROQ_API_KEY belum dikonfigurasi.")

    try:
        parsed = _call_groq(request, api_key=api_key, model=model, timeout_s=timeout_s)
    except Exception:
        if fallback:
            return tfidf_engine.build_draft(request)
        raise

    intent = str(parsed.get("intent", "CREATE_KEYCAP_DESIGN"))
    if intent not in {"CREATE_KEYCAP_DESIGN", "UPDATE_KEYCAP_DRAFT", "ASK_RECOMMENDATION", "OUT_OF_SCOPE"}:
        intent = "CREATE_KEYCAP_DESIGN"

    raw_conf = parsed.get("confidence", 0.85)
    try:
        confidence = max(0.0, min(1.0, float(raw_conf)))
    except (TypeError, ValueError):
        confidence = 0.85

    summary = str(parsed.get("summary") or "").strip() or "Draf Puzzle Keycap telah diproses."

    if intent == "OUT_OF_SCOPE":
        return DraftResponse(
            intent="OUT_OF_SCOPE",
            modelName=get_model_name(),
            confidence=confidence,
            summary=summary,
            draft=None,
            clarifications=[],
        )

    draft = _parse_draft(parsed.get("draft"), request.constraints)
    clarifications: List[Clarification] = []
    seen_fields = set()
    for item in parsed.get("clarifications") or []:
        if not isinstance(item, dict):
            continue
        f_name = str(item.get("field") or "").strip()
        q_text = str(item.get("question") or "").strip()
        if f_name and q_text and f_name not in seen_fields:
            seen_fields.add(f_name)
            clarifications.append(Clarification(field=f_name, question=q_text))

    # Show & Ask: pastikan nama template muncul di summary bila templates dikirim
    letters = (draft.letters if draft and draft.letters else [])
    body_known = bool(letters) and all(l.bodyColorHex for l in letters)
    text_known = bool(letters) and all(l.textColorHex for l in letters)
    has_prev = request.previousDraft is not None
    if request.constraints.templates and (intent == "ASK_RECOMMENDATION" or (not body_known and not text_known and not has_prev)):
        suggested = engine._recommend_templates(request.prompt, request.constraints.templates, limit=3)
        if suggested and not any(t.title.lower() in summary.lower() for t in suggested):
            names = ", ".join(f'"{t.title}"' for t in suggested)
            summary += f" Inspirasi template yang bisa dipilih: {names}."

    return DraftResponse(
        intent=intent,
        modelName=get_model_name(),
        confidence=round(confidence, 4),
        summary=summary,
        draft=draft,
        clarifications=clarifications,
    )
