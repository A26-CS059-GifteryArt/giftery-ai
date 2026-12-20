"""Mesin aturan (rule-based) awal untuk Puzzle Keycap.

Ini BUKAN model terlatih. Tujuannya mengunci bentuk output dan menjadi dasar Kandidat A
(baseline). Nilai `confidence` berupa skor heuristik sementara, belum terkalibrasi.
Prinsip: hanya mengisi field yang disebut pelanggan; sisanya ditanyakan lewat clarifications.
"""
import itertools
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .config import MODEL_NAME
from .schemas import Clarification, Constraints, Draft, DraftLetter, DraftRequest, DraftResponse, TemplateOption
from .validator import sanitize

OUT_OF_SCOPE_SUMMARY = (
    "Asisten AI ini hanya melayani perancangan Puzzle Keycap. "
    "Untuk produk lain seperti Fidget Clicker, silakan pilih menu Fidget Clicker di halaman generator."
)
AMBIGUOUS_PINK = "PINK_AMBIGU"

COLOR_WORDS: Dict[str, str] = {
    "pink pastel": "PINK_PASTEL", "pastel pink": "PINK_PASTEL", "soft pink": "PINK_PASTEL",
    "pink soft": "PINK_PASTEL", "pink muda": "PINK_PASTEL", "light pink": "PINK_PASTEL",
    "merah muda": "PINK_PASTEL",
    "pink fanta": "PINK_FANTA", "pink tua": "PINK_FANTA", "hot pink": "PINK_FANTA", "fanta": "PINK_FANTA",
    "pink": AMBIGUOUS_PINK,
    "putih": "PUTIH", "white": "PUTIH", "ptih": "PUTIH",
    "hitam": "HITAM", "black": "HITAM", "item": "HITAM",
    "biru royal": "BIRU", "royal blue": "BIRU", "biru": "BIRU", "blue": "BIRU",
    "merah": "MERAH", "red": "MERAH",
    "kuning": "KUNING", "yellow": "KUNING",
    "hijau": "HIJAU", "green": "HIJAU", "ijo": "HIJAU",
    "ungu": "UNGU", "purple": "UNGU", "violet": "UNGU",
    "abu-abu": "ABU_ABU", "abu abu": "ABU_ABU", "abu": "ABU_ABU", "grey": "ABU_ABU", "gray": "ABU_ABU",
}
_COLOR_ALT = "|".join(re.escape(word) for word in sorted(COLOR_WORDS, key=len, reverse=True))
_COLOR_RE = re.compile(rf"\b({_COLOR_ALT})\b")
_GROUP_MULTI = re.compile(rf"\b([a-z0-9](?:\s*(?:dan|&|\+)\s*[a-z0-9])+)\s+(?:berwarna\s+|warna\s+)({_COLOR_ALT})\b")
_GROUP_SINGLE = re.compile(rf"\bhuruf\s+([a-z0-9])\s+(?:berwarna\s+|warna\s+)({_COLOR_ALT})\b")

BASE_CUES = {"dasar", "dasarnya", "base", "housing", "alas"}
TEXT_CUES = {"tulisan", "teks", "text", "tinta", "huruf"}
BODY_CUES = {"badan", "body", "tombol", "latar", "background", "bg"}

_CHANGE_TEXT_RE = re.compile(
    r"\b(?:ganti|ubah)\s+(?:nama|teks|text|tulisan|tulsan|huruf|kata)(?:nya)?\s+(?:jadi|menjadi|ke)\s+([^\n,.;!?]+)"
)
_NAME_RE = re.compile(
    r"\b(?:nama|inisial|bertuliskan|tulisan|tulsan|teks|angka|kata+)(?:nya)?\s+([^\n,.;!?]+)"
)
_QUOTED_RE = re.compile(r"[\"“”'‘’]([a-z0-9]{1,20})[\"“”'‘’]")
_NOT_A_NAME = {"keycap", "warna", "font", "ukuran", "casing", "dengan", "yang", "untuk", "dan", "gaya",
               "dasar", "base"} | set(COLOR_WORDS)
_STOP_AFTER_NAME = _NOT_A_NAME | {
    "wrna", "warna", "berwarna", "aja", "saja", "dong", "ya", "deh", "nih", "tuh",
    "jadi", "menjadi", "ke", "buat", "pake", "pakai", "sama", "sm", "yg", "yang",
    "smooth", "bubbly", "halus", "mulus", "membulat", "bulat", "gembung",
    "kecil", "small", "sedang", "medium", "besar", "large", "gede",
    "sans", "serif", "mono", "rounded", "huruf", "hurufnya", "tulisan", "tulisannya",
    "tombol", "badan", "body", "latar", "background", "bg", "dasarnya", "housing", "alas",
    "eh", "gajadi", "terus", "dan", "atau", "tp", "tapi", "biar", "supaya",
}
_NOISE_RE = re.compile(r"^(?:p+|tes+|test+|halo+|hai+|hi+|ok+|oke+|ya+|cek+|ping+)$")
_BARE_SKIP = _STOP_AFTER_NAME | {
    "halo", "hai", "hello", "selamat", "pagi", "siang", "sore", "malam",
    "permisi", "makasih", "terima", "kasih", "rekomendasi", "rekomendasiin",
    "saran", "ide", "bingung", "terserah", "pilihin", "inspirasi",
    "clicker", "fidget", "keychain", "gantungan", "keycap", "puzzle",
    "harga", "ongkir", "stok", "cod",
}


def is_noise(prompt: str) -> bool:
    norm = re.sub(r"\s+", " ", prompt.lower()).strip()
    return bool(_NOISE_RE.fullmatch(norm))


def _extract_name_from_phrase(phrase: str, max_length: int) -> Tuple[Optional[str], Optional[str]]:
    tokens: List[str] = []
    for raw in phrase.split():
        cleaned = re.sub(r"[^a-z0-9]", "", raw.lower())
        if not cleaned:
            if tokens:
                break
            continue
        if cleaned in _STOP_AFTER_NAME:
            break
        tokens.append(cleaned)
        if len(tokens) >= 4:
            break
    if not tokens:
        return None, None
    joined = "".join(tokens)
    if len(joined) > max_length:
        return None, " ".join(tokens).upper()
    return joined.upper(), None
_FONT_RE = re.compile(r"\b(sans|serif|mono|rounded)\b")
_SIZE_RE = re.compile(r"\b(kecil|small|sedang|medium|besar|large)\b")
_SIZE_WORDS = {"kecil": "Kecil", "small": "Kecil", "sedang": "Sedang", "medium": "Sedang",
               "besar": "Besar", "large": "Besar"}
_CLAUSE_SPLIT = re.compile(r"[,;\n]+|\.(?:\s|$)")
_OOS_RE = re.compile(r"\b(clicker|fidget|keychain|gantungan)\b")
_KEYCAP_RE = re.compile(r"\bkey ?cap\b|\bpuzzle\b")
_REC_RE = re.compile(
    r"\b(rekomendasi|rekomendasiin|saran|ide|bagusnya|cocok|bingung|terserah|pilihin|inspirasi)\b"
)


@dataclass
class Parsed:
    text: Optional[str] = None
    text_too_long: Optional[str] = None
    font: Optional[str] = None
    size: Optional[str] = None
    casing: Optional[str] = None
    base: Optional[str] = None
    body: Optional[str] = None
    text_color: Optional[str] = None
    groups: List[Tuple[List[str], str]] = field(default_factory=list)
    extra_colors: bool = False


def _role(between: str) -> str:
    """Peran warna dari kata penanda tepat sebelum kata warna (maks. 3 kata)."""
    for token in reversed(re.findall(r"[a-z0-9\-]+", between)[-3:]):
        if token in BASE_CUES:
            return "base"
        if token in TEXT_CUES:
            return "text"
        if token in BODY_CUES:
            return "body"
    return "plain"


def _parse(prompt: str, constraints: Constraints) -> Parsed:
    lower = re.sub(r"\s+", " ", prompt.lower()).strip()
    parsed = Parsed()

    for match in itertools.chain(_CHANGE_TEXT_RE.finditer(lower), _NAME_RE.finditer(lower)):
        ok_text, long_text = _extract_name_from_phrase(match.group(1), constraints.maxLength)
        if ok_text or long_text:
            parsed.text = ok_text
            parsed.text_too_long = long_text
            break

    if not parsed.text and not parsed.text_too_long:
        for match in _QUOTED_RE.finditer(lower):
            token = match.group(1)
            if token in _NOT_A_NAME:
                continue
            if len(token) > constraints.maxLength:
                parsed.text_too_long = token.upper()
            else:
                parsed.text = token.upper()
            break

    if not parsed.text and not parsed.text_too_long and not is_noise(lower):
        bare = re.sub(r"^[^a-z0-9]+|[^a-z0-9]+$", "", lower)
        if re.fullmatch(r"[a-z0-9]{2,20}", bare) and bare not in _BARE_SKIP:
            if len(bare) > constraints.maxLength:
                parsed.text_too_long = bare.upper()
            else:
                parsed.text = bare.upper()

    font = _FONT_RE.search(lower)
    if font:
        parsed.font = font.group(1).capitalize()
    elif re.search(r"\b(membulat|bulat)\b", lower):
        parsed.font = "Rounded"

    if re.search(r"\b(smooth|halus|mulus)\b", lower):
        parsed.casing = "Smooth"
    elif re.search(r"\b(bubbly|membulat|bulat|gembung)\b", lower):
        parsed.casing = "Bubbly"

    size = _SIZE_RE.search(lower)
    if size:
        parsed.size = _SIZE_WORDS[size.group(1)]

    plain: List[str] = []
    for clause in _CLAUSE_SPLIT.split(lower):
        clause = clause.strip()
        for pattern in (_GROUP_MULTI, _GROUP_SINGLE):
            for match in pattern.finditer(clause):
                chars = re.split(r"\s*(?:dan|&|\+)\s*", match.group(1))
                parsed.groups.append((chars, COLOR_WORDS[match.group(2)]))
            clause = pattern.sub(" ", clause)
        previous_end = 0
        for match in _COLOR_RE.finditer(clause):
            role = _role(clause[previous_end:match.start()])
            previous_end = match.end()
            code = COLOR_WORDS[match.group(1)]
            if role == "base":
                parsed.base = code
            elif role == "text":
                parsed.text_color = code
            elif role == "body":
                parsed.body = code
            else:
                plain.append(code)

    free = [role for role in ("body", "text") if (parsed.body if role == "body" else parsed.text_color) is None]
    for code, role in zip(plain, free):
        if role == "body":
            parsed.body = code
        else:
            parsed.text_color = code
    parsed.extra_colors = len(plain) > len(free)
    return parsed


def _is_out_of_scope(prompt: str, parsed: Parsed, has_previous: bool) -> bool:
    if is_noise(prompt) and not has_previous:
        return True
    lower = prompt.lower()
    mentions_keycap = bool(_KEYCAP_RE.search(lower))
    is_recommendation = bool(_REC_RE.search(lower))
    if _OOS_RE.search(lower) and not mentions_keycap:
        return True
    found_nothing = not any([parsed.text, parsed.text_too_long, parsed.font, parsed.size, parsed.casing,
                             parsed.base, parsed.body, parsed.text_color, parsed.groups])
    return found_nothing and not mentions_keycap and not is_recommendation and not has_previous


def _recommend_templates(prompt: str, templates: List[TemplateOption], limit: int = 3) -> List[TemplateOption]:
    if not templates:
        return []
    prompt_tokens = set(re.findall(r"[a-z0-9]+", prompt.lower()))
    scored: List[Tuple[int, int, TemplateOption]] = []
    for idx, tpl in enumerate(templates):
        meta_parts = [tpl.title, tpl.tone or "", *tpl.tags]
        meta_tokens = set(re.findall(r"[a-z0-9]+", " ".join(meta_parts).lower()))
        overlap = len(prompt_tokens & meta_tokens)
        scored.append((overlap, -idx, tpl))
    scored.sort(reverse=True)
    return [item[2] for item in scored[:limit]]


def _uniform(letters: List[DraftLetter], key: str) -> Optional[str]:
    values = {getattr(letter, key) for letter in letters}
    return values.pop() if len(values) == 1 and None not in values else None


def _color_name(hex_value: Optional[str], constraints: Constraints) -> str:
    for color in constraints.colors:
        if color.hex.upper() == (hex_value or "").upper():
            return color.name
    return hex_value or ""


def build_draft(request: DraftRequest) -> DraftResponse:
    constraints = request.constraints
    previous = sanitize(request.previousDraft, constraints)
    parsed = _parse(request.prompt, constraints)

    if _is_out_of_scope(request.prompt, parsed, previous is not None):
        return DraftResponse(intent="OUT_OF_SCOPE", modelName=MODEL_NAME, confidence=0.9,
                             summary=OUT_OF_SCOPE_SUMMARY, draft=None, clarifications=[])

    issues: List[Clarification] = []
    notes: List[str] = []

    def resolve(code: Optional[str], field_name: str) -> Optional[str]:
        if code is None:
            return None
        if code == AMBIGUOUS_PINK:
            issues.append(Clarification(field=field_name,
                                        question="Pink yang mana: Pink Pastel (muda) atau Pink Fanta (tua)?"))
            return None
        for color in constraints.colors:
            if color.code == code:
                return color.hex.upper()
        names = ", ".join(color.name for color in constraints.colors)
        issues.append(Clarification(
            field=field_name,
            question=f"Warna {code.replace('_', ' ').title()} tidak tersedia di katalog. Pilihan warna: {names}."))
        return None

    prev = previous or Draft()
    text = parsed.text or prev.text
    base = resolve(parsed.base, "baseColorHex") or prev.baseColorHex
    body = resolve(parsed.body, "letters.bodyColorHex")
    text_color = resolve(parsed.text_color, "letters.textColorHex")
    casing = parsed.casing if parsed.casing in constraints.casingStyles else None
    groups = [(chars, resolve(code, "letters.bodyColorHex")) for chars, code in parsed.groups]

    if parsed.text_too_long:
        issues.append(Clarification(
            field="text",
            question=(f'Nama "{parsed.text_too_long}" terdiri dari {len(parsed.text_too_long)} karakter. '
                      f"Teks maksimal {constraints.maxLength} karakter (huruf A-Z atau angka 0-9). "
                      "Singkatan apa yang ingin dipakai?")))
        notes.append(f'Nama "{parsed.text_too_long}" melebihi batas {constraints.maxLength} karakter '
                     "sehingga belum dipakai.")
    if parsed.extra_colors:
        issues.append(Clarification(
            field="letters.bodyColorHex",
            question=("Terdeteksi lebih dari dua warna. Warna pertama dipakai untuk tombol dan yang kedua "
                      "untuk huruf. Sebutkan jika ingin warna berbeda per huruf.")))

    letters: Optional[List[DraftLetter]] = None
    if text:
        previous_letters = prev.letters or []
        same_text = prev.text == text
        carried = {key: _uniform(previous_letters, key) for key in ("bodyColorHex", "textColorHex", "casingStyle")}
        letters = []
        for i, character in enumerate(text):
            old = previous_letters[i] if same_text and i < len(previous_letters) else None
            item = DraftLetter(
                character=character,
                bodyColorHex=(old.bodyColorHex if old else None) or carried["bodyColorHex"],
                textColorHex=(old.textColorHex if old else None) or carried["textColorHex"],
                casingStyle=(old.casingStyle if old else None) or carried["casingStyle"],
            )
            if body:
                item.bodyColorHex = body
            if text_color:
                item.textColorHex = text_color
            if casing:
                item.casingStyle = casing
            letters.append(item)
        for chars, hex_value in groups:
            for char in chars:
                if char.upper() not in text:
                    issues.append(Clarification(field="letters.bodyColorHex",
                                                question=f'Huruf {char.upper()} tidak ada pada teks "{text}".'))
            if hex_value:
                for i, character in enumerate(text):
                    if character.lower() in chars:
                        letters[i].bodyColorHex = hex_value

    draft = sanitize(Draft(text=text, fontName=parsed.font or prev.fontName, size=parsed.size or prev.size,
                           baseColorHex=base, letters=letters), constraints)

    final_letters = (draft.letters if draft and draft.letters else [])
    body_known = bool(body) or (bool(final_letters) and all(l.bodyColorHex for l in final_letters))
    text_color_known = bool(text_color) or (bool(final_letters) and all(l.textColorHex for l in final_letters))
    casing_known = bool(casing) or (bool(final_letters) and all(l.casingStyle for l in final_letters))

    asked = {issue.field for issue in issues}
    missing: List[Tuple[str, str, str]] = []  # (field, pertanyaan, label untuk ringkasan)
    if not (draft and draft.text) and "text" not in asked:
        missing.append(("text", f"Nama atau teks apa yang ingin dipakai pada keycap? "
                                f"(maksimal {constraints.maxLength} karakter, huruf A-Z atau angka 0-9)", "nama/teks"))
    if not body_known and not text_color_known:
        missing.append(("letters.bodyColorHex", "Warna apa yang diinginkan untuk tombol dan hurufnya?",
                        "warna tombol dan huruf"))
    elif not body_known:
        missing.append(("letters.bodyColorHex", "Warna apa untuk badan (latar) tombol?", "warna tombol"))
    elif not text_color_known:
        missing.append(("letters.textColorHex", "Warna apa untuk huruf pada tombol?", "warna huruf"))
    if not (draft and draft.baseColorHex):
        missing.append(("baseColorHex", "Warna dasar (base) apa yang ingin dipakai?", "warna dasar"))
    if not (draft and draft.size):
        missing.append(("size", f"Ukuran tombol apa yang diinginkan: {', '.join(constraints.sizes)}?", "ukuran"))
    if not casing_known:
        missing.append(("letters.casingStyle",
                        f"Gaya casing apa yang diinginkan: {' atau '.join(constraints.casingStyles)}?",
                        "gaya casing"))
    missing = [item for item in missing if item[0] not in asked]

   
    facts: List[str] = []
    if draft and draft.text:
        facts.append(f'{len(draft.text)} huruf "{draft.text}"')
    if draft and draft.fontName:
        facts.append(f"font {draft.fontName}")
    if draft and draft.size:
        facts.append(f"ukuran {draft.size.lower()}")
    body_hex = _uniform(final_letters, "bodyColorHex") if final_letters else body
    if body_hex:
        facts.append(f"latar tombol {_color_name(body_hex, constraints)}")
    elif final_letters and body_known:
        facts.append("warna tombol berbeda per huruf")
    text_hex = _uniform(final_letters, "textColorHex") if final_letters else text_color
    if text_hex:
        facts.append(f"huruf {_color_name(text_hex, constraints)}")
    casing_value = _uniform(final_letters, "casingStyle") if final_letters else casing
    if casing_value:
        facts.append({"Bubbly": "casing membulat (Bubbly)", "Smooth": "casing halus (Smooth)"}.get(
            casing_value, f"casing {casing_value}"))
    if draft and draft.baseColorHex:
        facts.append(f"dasar {_color_name(draft.baseColorHex, constraints)}")

    if not facts:
        summary = "Belum ada detail keycap yang dikenali dari permintaan ini."
    elif draft and draft.text:
        summary = f"Draf Puzzle Keycap {', '.join(facts)}."
    else:
        summary = f"Draf Puzzle Keycap (belum ada teks): {', '.join(facts)}."
    if notes:
        summary += " " + " ".join(notes)
    if missing:
        summary += " Belum ditentukan: " + ", ".join(label for _, _, label in missing) + "."

    known = sum([bool(draft and draft.text), bool(draft and draft.fontName), bool(draft and draft.size),
                 bool(draft and draft.baseColorHex), body_known, text_color_known, casing_known])
    has_previous = bool(previous and (previous.text or previous.fontName or previous.size or previous.baseColorHex))
    is_recommendation = not has_previous and bool(_REC_RE.search(request.prompt.lower()))
    intent = "UPDATE_KEYCAP_DRAFT" if has_previous else ("ASK_RECOMMENDATION" if is_recommendation else "CREATE_KEYCAP_DESIGN")

    if constraints.templates and (intent == "ASK_RECOMMENDATION" or (not body_known and not text_color_known and not has_previous)):
        suggested = _recommend_templates(request.prompt, constraints.templates, limit=3)
        if suggested:
            names = ", ".join(f'"{tpl.title}"' for tpl in suggested)
            summary += f" Inspirasi template yang bisa dipilih: {names}."

    return DraftResponse(
        intent=intent,
        modelName=MODEL_NAME,
        confidence=round(0.2 + 0.7 * known / 7, 2),
        summary=summary,
        draft=draft,
        clarifications=issues + [Clarification(field=f, question=q) for f, q, _ in missing],
    )