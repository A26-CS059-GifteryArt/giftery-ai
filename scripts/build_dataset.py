"""Generator dataset berlabel Intent & Slot Puzzle Keycap (sintetis) — Asah 2026 A26-CS059.

Seluruh data bersifat sintetis (`is_synthetic: true`) tanpa PII pelanggan nyata,
mengikuti kontrak `AI_ENGINEER_BRIEF.md`, `app/schemas.py`, `app/validator.py`,
dan `app/engine.py`.

Jalankan dari root repo `giftery-ai/`:
    python scripts/build_dataset.py
"""
from __future__ import annotations

import copy
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
SEED = 42

# Palet katalog default persis sesuai app/schemas.py (DEFAULT_COLORS)
PUTIH = "#FFFFFF"
HITAM = "#000000"
PINK_PASTEL = "#FCC7D5"
PINK_FANTA = "#F5547C"
BIRU = "#2458E9"
MERAH = "#C52C18"
KUNING = "#F6DA5A"
HIJAU = "#34A853"
UNGU = "#8B5CF6"
ABU = "#A6A9AA"

CATALOG_COLORS: List[Tuple[str, str, str]] = [
    ("PUTIH", "Putih", PUTIH),
    ("HITAM", "Hitam", HITAM),
    ("PINK_PASTEL", "Pink Pastel", PINK_PASTEL),
    ("PINK_FANTA", "Pink Fanta", PINK_FANTA),
    ("BIRU", "Biru Royal", BIRU),
    ("MERAH", "Merah", MERAH),
    ("KUNING", "Kuning", KUNING),
    ("HIJAU", "Hijau", HIJAU),
    ("UNGU", "Ungu", UNGU),
    ("ABU_ABU", "Abu-abu", ABU),
]

COLOR_BY_HEX = {hx: name for _, name, hx in CATALOG_COLORS}


def _strip_none(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _strip_none(v) for k, v in obj.items() if v is not None}
    if isinstance(obj, list):
        return [_strip_none(v) for v in obj]
    return obj


def make_draft(
    text: Optional[str] = None,
    font: Optional[str] = None,
    size: Optional[str] = None,
    base: Optional[str] = None,
    body: Optional[str] = None,
    text_color: Optional[str] = None,
    casing: Optional[str] = None,
    per_body: Optional[Dict[int, str]] = None,
    per_text: Optional[Dict[int, str]] = None,
    per_casing: Optional[Dict[int, str]] = None,
) -> Optional[Dict[str, Any]]:
    """Buat dict Draft valid tanpa field bernilai None."""
    d: Dict[str, Any] = {}
    if text is not None:
        d["text"] = text
    if font is not None:
        d["fontName"] = font
    if size is not None:
        d["size"] = size
    if base is not None:
        d["baseColorHex"] = base

    has_letter_attr = any(
        x is not None for x in (body, text_color, casing, per_body, per_text, per_casing)
    )
    if text is not None and has_letter_attr:
        letters: List[Dict[str, Any]] = []
        for idx, ch in enumerate(text):
            item: Dict[str, Any] = {"character": ch}
            tc = (per_text or {}).get(idx, text_color)
            bc = (per_body or {}).get(idx, body)
            cs = (per_casing or {}).get(idx, casing)
            if tc is not None:
                item["textColorHex"] = tc
            if bc is not None:
                item["bodyColorHex"] = bc
            if cs is not None:
                item["casingStyle"] = cs
            letters.append(item)
        d["letters"] = letters

    return d or None


def update_draft(
    prev: Dict[str, Any],
    *,
    text: Optional[str] = None,
    font: Optional[str] = None,
    size: Optional[str] = None,
    base: Optional[str] = None,
    body: Optional[str] = None,
    text_color: Optional[str] = None,
    casing: Optional[str] = None,
    per_body: Optional[Dict[int, str]] = None,
    per_text: Optional[Dict[int, str]] = None,
    per_casing: Optional[Dict[int, str]] = None,
) -> Dict[str, Any]:
    """Terapkan perubahan eksplisit ke salinan previous_draft tanpa menghapus field lain."""
    d = copy.deepcopy(prev)
    if font is not None:
        d["fontName"] = font
    if size is not None:
        d["size"] = size
    if base is not None:
        d["baseColorHex"] = base

    if text is not None and text != d.get("text"):
        old_letters = d.get("letters") or []

        def _uniform(key: str) -> Optional[str]:
            vals = {l.get(key) for l in old_letters}
            return vals.pop() if len(vals) == 1 and None not in vals else None

        u_body = _uniform("bodyColorHex")
        u_text = _uniform("textColorHex")
        u_casing = _uniform("casingStyle")
        d["text"] = text
        if any(x is not None for x in (u_body, u_text, u_casing, body, text_color, casing, per_body, per_text, per_casing)):
            new_letters: List[Dict[str, Any]] = []
            for idx, ch in enumerate(text):
                item: Dict[str, Any] = {"character": ch}
                tc = (per_text or {}).get(idx, text_color if text_color is not None else u_text)
                bc = (per_body or {}).get(idx, body if body is not None else u_body)
                cs = (per_casing or {}).get(idx, casing if casing is not None else u_casing)
                if tc is not None:
                    item["textColorHex"] = tc
                if bc is not None:
                    item["bodyColorHex"] = bc
                if cs is not None:
                    item["casingStyle"] = cs
                new_letters.append(item)
            d["letters"] = new_letters
        else:
            d.pop("letters", None)
    elif d.get("text"):
        letters = d.get("letters") or [{"character": ch} for ch in d["text"]]
        changed = False
        for idx, item in enumerate(letters):
            if body is not None:
                item["bodyColorHex"] = body
                changed = True
            if per_body and idx in per_body:
                item["bodyColorHex"] = per_body[idx]
                changed = True
            if text_color is not None:
                item["textColorHex"] = text_color
                changed = True
            if per_text and idx in per_text:
                item["textColorHex"] = per_text[idx]
                changed = True
            if casing is not None:
                item["casingStyle"] = casing
                changed = True
            if per_casing and idx in per_casing:
                item["casingStyle"] = per_casing[idx]
                changed = True
        if changed or "letters" in d:
            d["letters"] = letters

    return _strip_none(d)


def clar_fields(
    d: Optional[Dict[str, Any]],
    extra: Optional[Iterable[str]] = None,
) -> List[str]:
    """Hitung daftar field klarifikasi persis mengikuti logika `app/engine.py`."""
    fields = set(extra or [])
    letters = (d or {}).get("letters") or []
    has_text = bool(d and d.get("text"))
    body_known = bool(letters) and all("bodyColorHex" in l for l in letters)
    text_color_known = bool(letters) and all("textColorHex" in l for l in letters)
    casing_known = bool(letters) and all("casingStyle" in l for l in letters)

    if not has_text:
        fields.add("text")
    if not body_known and not text_color_known:
        fields.add("letters.bodyColorHex")
    elif not body_known:
        fields.add("letters.bodyColorHex")
    elif not text_color_known:
        fields.add("letters.textColorHex")
    if not (d and d.get("baseColorHex")):
        fields.add("baseColorHex")
    if not (d and d.get("size")):
        fields.add("size")
    if not casing_known:
        fields.add("letters.casingStyle")
    return sorted(fields)


def _to_web_prompt(text: str) -> str:
    """Hilangkan sapaan admin Shopee ('kak'/'min'/'mimin') agar sesuai input drawer Asisten AI di website."""
    s = text.strip()
    s = re.sub(r"^(?:kak|mimin|min)[,\s]+", "", s, flags=re.IGNORECASE)
    s = re.sub(r"[,\s]+(?:ya\s+)?(?:kak|mimin|min)(?=[?.!,]|$)", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\s+(?:kak|mimin|min)\s+", " ", s, flags=re.IGNORECASE)
    s = re.sub(r"\s+([?.!,])", r"\1", s)
    s = re.sub(r"\s{2,}", " ", s).strip()
    return s


def row(
    prompt: str,
    intent: str,
    scenario_type: str,
    expected_draft: Optional[Dict[str, Any]],
    notes: str,
    *,
    previous_draft: Optional[Dict[str, Any]] = None,
    clarifications: Optional[List[str]] = None,
    extra_clar: Optional[Iterable[str]] = None,
    oos_redirect: Optional[str] = None,
) -> Dict[str, Any]:
    if intent != "OUT_OF_SCOPE":
        prompt = _to_web_prompt(prompt)
    if clarifications is None:
        if intent == "OUT_OF_SCOPE":
            clar = []
        else:
            clar = clar_fields(expected_draft, extra=extra_clar)
    else:
        clar = sorted(set(clarifications))

    return {
        "prompt": prompt,
        "previous_draft": _strip_none(previous_draft) if previous_draft is not None else None,
        "intent": intent,
        "scenario_type": scenario_type,
        "expected_draft": _strip_none(expected_draft) if expected_draft is not None else None,
        "expected_clarification_fields": clar,
        "oos_redirect": oos_redirect if intent == "OUT_OF_SCOPE" else None,
        "notes": notes,
        "is_synthetic": True,
    }


def norm_prompt(text: str) -> str:
    s = text.lower().strip()
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"^[\s.,!?;:\"'`]+|[\s.,!?;:\"'`]+$", "", s)
    return s


def build_raw_records() -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []

    # =========================================================================
    # 1. CREATE_KEYCAP_DESIGN — complete (34 sampel)
    # =========================================================================
    complete_items = [
        ("Buatkan keycap nama ADAM warna biru putih, font rounded, ukuran sedang, casing bubbly, dasar putih",
         make_draft("ADAM", "Rounded", "Sedang", PUTIH, BIRU, PUTIH, "Bubbly"),
         "Prompt lengkap standar: seluruh 7 slot eksplisit, tanpa klarifikasi."),
        ("Min mau pesan puzzle keycap tulisan DINA, body pink pastel, huruf putih, base hitam, font sans, ukuran kecil, casing smooth",
         make_draft("DINA", "Sans", "Kecil", HITAM, PINK_PASTEL, PUTIH, "Smooth"),
         "Semua slot lengkap dengan penyebutan pink pastel dan casing smooth."),
        ("kak buatin keycap nama RAKA bg hitam tulisan kuning, dasar abu abu, uk besar, font mono, casing bubbly",
         make_draft("RAKA", "Mono", "Besar", ABU, HITAM, KUNING, "Bubbly"),
         "Gaya Shopee singkat (bg, uk) dengan seluruh slot lengkap."),
        ("Pesan keycap huruf SINTA dong, warna tombol ungu teks putih, housing putih, size medium, serif, halus",
         make_draft("SINTA", "Serif", "Sedang", PUTIH, UNGU, PUTIH, "Smooth"),
         "Campuran Indo-Inggris: housing=base, size medium=Sedang, halus=Smooth."),
        ("bikin puzzle keycap nama BIMA, tombol merah huruf hitam, base hitam, font rounded, ukuran large, bubbly",
         make_draft("BIMA", "Rounded", "Besar", HITAM, MERAH, HITAM, "Bubbly"),
         "Ukuran large dipetakan ke Besar, seluruh slot terisi."),
        ("Halo min, order keycap inisial 'LUNA' tombol putih teks hitam, dasar pink fanta, font sans, small, smooth",
         make_draft("LUNA", "Sans", "Kecil", PINK_FANTA, PUTIH, HITAM, "Smooth"),
         "Nama bertanda kutip, warna pink fanta eksplisit, small=Kecil."),
        ("Mau keycap nama TAMA, warna latar hijau huruf putih, alas putih, font mono, ukuran sedang, casing mulus",
         make_draft("TAMA", "Mono", "Sedang", PUTIH, HIJAU, PUTIH, "Smooth"),
         "Sinonim alas=base dan mulus=Smooth, semua slot lengkap."),
        ("min buatin keycp nama HANA ya, badan soft pink tulisan abu-abu, base putih, rounded, kecil, bubbly",
         make_draft("HANA", "Rounded", "Kecil", PUTIH, PINK_PASTEL, ABU, "Bubbly"),
         "Typo ringan keycp, sinonim soft pink=Pink Pastel."),
        ("keycap nama ARIF dong min, body royal blue teks putih, dasar hitam, serif, besar, smooth",
         make_draft("ARIF", "Serif", "Besar", HITAM, BIRU, PUTIH, "Smooth"),
         "Penyebutan bahasa Inggris royal blue=Biru Royal."),
        ("Buatin keycap nama VINA, tombol kuning huruf merah, base putih, font sans, ukuran sedang, gembung",
         make_draft("VINA", "Sans", "Sedang", PUTIH, KUNING, MERAH, "Bubbly"),
         "Sinonim casing gembung=Bubbly, semua slot eksplisit."),
        ("Order keycap kata 'MOMO' warna tombol pink muda, tulisan hitam, dasar putih, font rounded, ukuran besar, casing bubbly",
         make_draft("MOMO", "Rounded", "Besar", PUTIH, PINK_PASTEL, HITAM, "Bubbly"),
         "Pink muda dipetakan ke Pink Pastel, seluruh detail lengkap."),
        ("Bisa bikin puzzle keycap nama BAYU? tombol abu abu, tinta putih, base hitam, mono, kecil, smooth",
         make_draft("BAYU", "Mono", "Kecil", HITAM, ABU, PUTIH, "Smooth"),
         "Tinta=warna huruf, abu abu=Abu-abu, semua slot lengkap."),
        ("sis aku mau keycap tulisan DEWI, badan ungu teks kuning, dasar hitam, font serif, medium, bubbly",
         make_draft("DEWI", "Serif", "Sedang", HITAM, UNGU, KUNING, "Bubbly"),
         "Gaya chat WhatsApp sopan dengan slot lengkap."),
        ("Keycap nama NINO warna merah muda tulisan putih, base abu-abu, font rounded, ukuran sedang, smooth",
         make_draft("NINO", "Rounded", "Sedang", ABU, PINK_PASTEL, PUTIH, "Smooth"),
         "Merah muda dipetakan ke Pink Pastel."),
        ("bang tolong bikinin keycap nama FIRA: background hitam, text putih, housing merah, sans, besar, bubbly",
         make_draft("FIRA", "Sans", "Besar", MERAH, HITAM, PUTIH, "Bubbly"),
         "Campuran istilah Inggris background/text/housing."),
        ("Mau pesen keycap nama CITRA warna hot pink huruf putih, alas hitam, font sans, ukuran kecil, casing smooth",
         make_draft("CITRA", "Sans", "Kecil", HITAM, PINK_FANTA, PUTIH, "Smooth"),
         "Hot pink dipetakan ke Pink Fanta."),
        ("keycap nama JONI min, tombol hijau teks kuning, dasar hitam, font mono, ukuran sedang, casing bubbly",
         make_draft("JONI", "Mono", "Sedang", HITAM, HIJAU, KUNING, "Bubbly"),
         "Seluruh slot lengkap dengan kontras hijau-kuning."),
        ("Buatkan puzzle keycap bertuliskan 'ZARA' body purple text white, base black, serif, small, smooth",
         make_draft("ZARA", "Serif", "Kecil", HITAM, UNGU, PUTIH, "Smooth"),
         "Prompt dominan bahasa Inggris dengan seluruh slot katalog."),
        ("kak order keycap nama RENO ya, warna latar biru, huruf kuning, dasar putih, rounded, besar, bubbly",
         make_draft("RENO", "Rounded", "Besar", PUTIH, BIRU, KUNING, "Bubbly"),
         "Prompt lengkap dengan ukuran besar dan casing bubbly."),
        ("pengen keycap nama GITA, tombol putih tulisan merah, base merah, font sans, ukuran sedang, casing halus",
         make_draft("GITA", "Sans", "Sedang", MERAH, PUTIH, MERAH, "Smooth"),
         "Halus=Smooth, seluruh slot terisi."),
        ("Mba bikin keycap nama OKTA dong, badan abu, huruf hitam, dasar putih, mono, besar, smooth",
         make_draft("OKTA", "Mono", "Besar", PUTIH, ABU, HITAM, "Smooth"),
         "Kata 'abu' dipetakan ke Abu-abu."),
        ("keycap nama WIRA warna kuning hitam, dasar hitam, font sans, uk kecil, casing smooth",
         make_draft("WIRA", "Sans", "Kecil", HITAM, KUNING, HITAM, "Smooth"),
         "Dua warna berurutan tanpa cue: pertama body=Kuning, kedua text=Hitam."),
        ("tolong buatin keycap nama MAYA, body pink tua tulisan putih, base hitam, font rounded, sedang, bubbly",
         make_draft("MAYA", "Rounded", "Sedang", HITAM, PINK_FANTA, PUTIH, "Bubbly"),
         "Pink tua dipetakan ke Pink Fanta."),
        ("mau custom keycap tulisan ALDI, tombol biru huruf putih, base abu-abu, font serif, ukuran kecil, smooth",
         make_draft("ALDI", "Serif", "Kecil", ABU, BIRU, PUTIH, "Smooth"),
         "Semua 7 slot hadir lengkap."),
        ("Order 1 set keycap nama KIKI, warna badan green tulisan white, dasar black, rounded, medium, bubbly",
         make_draft("KIKI", "Rounded", "Sedang", HITAM, HIJAU, PUTIH, "Bubbly"),
         "Campuran bahasa Inggris untuk warna & ukuran."),
        ("min buatin keycap nama YOGI dong: body grey teks kuning, housing hitam, font mono, large, smooth",
         make_draft("YOGI", "Mono", "Besar", HITAM, ABU, KUNING, "Smooth"),
         "Grey=Abu-abu, large=Besar, housing=base."),
        ("keycap tulisan 'TARA' warna tombol merah huruf putih, dasar putih, sans, ukuran sedang, casing bubbly",
         make_draft("TARA", "Sans", "Sedang", PUTIH, MERAH, PUTIH, "Bubbly"),
         "Prompt lengkap ringkas dengan tanda kutip."),
        ("Bikinin keycap nama SENA, badan ungu teks putih, alas putih, font rounded, ukuran kecil, mulus",
         make_draft("SENA", "Rounded", "Kecil", PUTIH, UNGU, PUTIH, "Smooth"),
         "Mulus=Smooth, alas=base."),
        ("kak mau keycap nama MILA ya, warna latar pink pastel, tulisan ungu, base putih, font serif, besar, bubbly",
         make_draft("MILA", "Serif", "Besar", PUTIH, PINK_PASTEL, UNGU, "Bubbly"),
         "Kombinasi pink pastel dan ungu, semua slot lengkap."),
        ("Pesan puzzle keycap nama DARA, tombol hitam, huruf merah, dasar abu abu, mono, sedang, smooth",
         make_draft("DARA", "Mono", "Sedang", ABU, HITAM, MERAH, "Smooth"),
         "Seluruh 7 slot lengkap dengan base abu-abu."),
        ("Buatkan keycap nama RANI, warna tombol kuning, teks putih, base biru, font rounded, kecil, bubbly",
         make_draft("RANI", "Rounded", "Kecil", BIRU, KUNING, PUTIH, "Bubbly"),
         "Seluruh slot lengkap dengan dasar biru royal."),
        ("mau bikin keycap tulisan NADA dong min, body red text yellow, base black, serif, medium, smooth",
         make_draft("NADA", "Serif", "Sedang", HITAM, MERAH, KUNING, "Smooth"),
         "Seluruh slot lengkap dengan istilah Inggris."),
        ("Keycap nama TITO, badan putih huruf biru, dasar biru, font sans, ukuran besar, casing bubbly",
         make_draft("TITO", "Sans", "Besar", BIRU, PUTIH, BIRU, "Bubbly"),
         "Kontras putih-biru lengkap."),
        ("Halo kak, buatin keycap nama VELA, body violet teks putih, base putih, font rounded, sedang, casing halus",
         make_draft("VELA", "Rounded", "Sedang", PUTIH, UNGU, PUTIH, "Smooth"),
         "Sinonim violet=Ungu dan halus=Smooth."),
    ]
    for prompt, d, note in complete_items:
        records.append(row(prompt, "CREATE_KEYCAP_DESIGN", "complete", d, note))

    # =========================================================================
    # 2. CREATE_KEYCAP_DESIGN — partial (42 sampel)
    # =========================================================================
    partial_items = [
        ("Buatkan keycap nama ADAM warna biru putih gaya membulat",
         make_draft("ADAM", "Rounded", None, None, BIRU, PUTIH, "Bubbly"),
         "Sesuai kontrak tests/test_scenarios.py: gaya membulat=Rounded+Bubbly; size & baseColorHex belum disebut."),
        ("keycap nama adam warna hijau",
         make_draft("ADAM", None, None, None, HIJAU, None, None),
         "Hanya nama huruf kecil dan warna tombol hijau; teks, base, size, casing belum disebut."),
        ("min mau keycap nama LUNA warna biru",
         make_draft("LUNA", None, None, None, BIRU, None, None),
         "Hanya text dan bodyColorHex."),
        ("kak buatin puzzle keycap tulisan BIMA dong, base hitam",
         make_draft("BIMA", None, None, HITAM, None, None, None),
         "Hanya text dan baseColorHex, tanpa warna huruf/tombol/size/casing."),
        ("bikin keycap nama RAKA ukuran besar",
         make_draft("RAKA", None, "Besar", None, None, None, None),
         "Hanya text dan size."),
        ("keycap nama DINA font serif casing smooth",
         make_draft("DINA", "Serif", None, None, None, None, "Smooth"),
         "Tanpa warna apapun dan tanpa size."),
        ("mau keycap nama SINTA body ungu huruf putih",
         make_draft("SINTA", None, None, None, UNGU, PUTIH, None),
         "Base, size, dan casingStyle belum disebut."),
        ("order keycap nama HANA warna soft pink tulisan hitam, ukuran kecil",
         make_draft("HANA", None, "Kecil", None, PINK_PASTEL, HITAM, None),
         "Base dan casingStyle belum disebut."),
        ("buatin keycap nama ARIF, font mono, base abu-abu, casing bubbly",
         make_draft("ARIF", "Mono", None, ABU, None, None, "Bubbly"),
         "Warna tombol/huruf dan size belum disebut."),
        ("keycap nama TAMA warna kuning merah, ukuran sedang",
         make_draft("TAMA", None, "Sedang", None, KUNING, MERAH, None),
         "Base dan casingStyle belum disebut."),
        ("halo min mau keycap nama MOMO aja dulu",
         make_draft("MOMO", None, None, None, None, None, None),
         "Hanya text yang disebut; seluruh atribut visual lain harus diklarifikasi."),
        ("pesan keycap tulisan VINA warna putih hitam, dasar hitam",
         make_draft("VINA", None, None, HITAM, PUTIH, HITAM, None),
         "Size dan casingStyle belum ditentukan."),
        ("kak keycap nama BAYU casing halus dong",
         make_draft("BAYU", None, None, None, None, None, "Smooth"),
         "Hanya text dan casingStyle Smooth."),
        ("bikin keycap tulisan 'DEWI' font sans, ukuran besar, base putih",
         make_draft("DEWI", "Sans", "Besar", PUTIH, None, None, None),
         "Warna body & huruf belum ditentukan."),
        ("keycap nama FIRA tombol pink fanta, huruf putih, base hitam",
         make_draft("FIRA", None, None, HITAM, PINK_FANTA, PUTIH, None),
         "Size dan casingStyle belum disebut."),
        ("min buatin keycap nama NINO warna merah, casing bubbly",
         make_draft("NINO", None, None, None, MERAH, None, "Bubbly"),
         "TextColorHex, baseColorHex, dan size belum disebut."),
        ("mau pesen keycap nama CITRA warna biru kuning, font rounded",
         make_draft("CITRA", "Rounded", None, None, BIRU, KUNING, None),
         "Base, size, dan casingStyle belum disebut."),
        ("keycap nama JONI, dasar putih, ukuran kecil, font mono",
         make_draft("JONI", "Mono", "Kecil", PUTIH, None, None, None),
         "Warna tombol/huruf dan casingStyle belum disebut."),
        ("bikinin puzzle keycap nama ZARA tulisan putih",
         make_draft("ZARA", None, None, None, None, PUTIH, None),
         "Hanya text dan textColorHex; bodyColorHex masih kosong."),
        ("order keycap nama RENO, badan abu-abu, font serif, ukuran sedang",
         make_draft("RENO", "Serif", "Sedang", None, ABU, None, None),
         "TextColorHex, baseColorHex, dan casingStyle belum disebut."),
        ("keycap nama GITA warna hijau putih, base putih, casing smooth",
         make_draft("GITA", None, None, PUTIH, HIJAU, PUTIH, "Smooth"),
         "Hanya ukuran (size) yang belum ditentukan."),
        ("min keycap nama OKTA body hitam tulisan kuning, ukuran besar, smooth",
         make_draft("OKTA", None, "Besar", None, HITAM, KUNING, "Smooth"),
         "Hanya baseColorHex yang belum ditentukan."),
        ("buatin keycap nama WIRA warna merah putih, base hitam, ukuran sedang",
         make_draft("WIRA", None, "Sedang", HITAM, MERAH, PUTIH, None),
         "Hanya casingStyle yang belum ditentukan."),
        ("keycap nama MAYA, font rounded, ukuran kecil, base putih, body pink muda",
         make_draft("MAYA", "Rounded", "Kecil", PUTIH, PINK_PASTEL, None, None),
         "TextColorHex dan casingStyle belum ditentukan."),
        ("keycap nama ALDI, font sans, ukuran sedang, base hitam, huruf putih, casing bubbly",
         make_draft("ALDI", "Sans", "Sedang", HITAM, None, PUTIH, "Bubbly"),
         "Hanya bodyColorHex (warna badan tombol) yang belum disebut."),
        ("tolong bikin keycap warna ungu putih aja kak",
         make_draft(None, None, None, None, UNGU, PUTIH, None),
         "Tanpa nama/teks, hanya body & text color."),
        ("keycap ukuran kecil warna dasar hitam casing smooth",
         make_draft(None, None, "Kecil", HITAM, None, None, "Smooth"),
         "Tanpa nama/teks dan tanpa warna tombol/huruf."),
        ("kak mau keycap yg warnanya biru putih, ukuran besar",
         make_draft(None, None, "Besar", None, BIRU, PUTIH, None),
         "Tanpa nama/teks, base, dan casing."),
        ("bikin puzzle keycap nama KIKI, font sans, casing smooth, base putih",
         make_draft("KIKI", "Sans", None, PUTIH, None, None, "Smooth"),
         "Warna tombol/huruf dan size belum disebut."),
        ("keycap nama YOGI warna kuning, huruf hitam, ukuran medium",
         make_draft("YOGI", None, "Sedang", None, KUNING, HITAM, None),
         "Base dan casingStyle belum disebut."),
        ("mau keycap nama TARA bg merah, teks putih, uk small",
         make_draft("TARA", None, "Kecil", None, MERAH, PUTIH, None),
         "Base dan casingStyle belum disebut."),
        ("min bikinin keicap nama SENA warna ungu muda? ga ada ya, ungu aja deh",
         make_draft("SENA", None, None, None, UNGU, None, None),
         "Typo keicap; user memutuskan pakai warna ungu saja."),
        ("keycap inisial M warna hitam putih, casing bubbly",
         make_draft("M", None, None, None, HITAM, PUTIH, "Bubbly"),
         "Satu huruf inisial valid, tanpa base & size."),
        ("order keycap nama MILA font rounded, base pink fanta, ukuran sedang",
         make_draft("MILA", "Rounded", "Sedang", PINK_FANTA, None, None, None),
         "Body & text color serta casingStyle belum disebut."),
        ("keycap tulisan DARA, warna badan hijau, font sans, ukuran large",
         make_draft("DARA", "Sans", "Besar", None, HIJAU, None, None),
         "TextColorHex, baseColorHex, dan casingStyle belum disebut."),
        ("buatin keycap nama RANI, dasar abu-abu, casing mulus, ukuran sedang",
         make_draft("RANI", None, "Sedang", ABU, None, None, "Smooth"),
         "Warna tombol/huruf belum disebut."),
        ("keycap nama NADA, tombol biru royal, tulisan putih, base hitam, rounded, kecil",
         make_draft("NADA", "Rounded", "Kecil", HITAM, BIRU, PUTIH, None),
         "Hanya casingStyle belum disebut."),
        ("mau keycap nama TITO warna hitam teks merah, font mono, bubbly",
         make_draft("TITO", "Mono", None, None, HITAM, MERAH, "Bubbly"),
         "Base dan size belum disebut."),
        ("kak buatin keycap nama VELA, body putih, huruf ungu, base ungu, ukuran besar, halus",
         make_draft("VELA", None, "Besar", UNGU, PUTIH, UNGU, "Smooth"),
         "Semua field wajib selain fontName sudah terisi (fontName opsional, clarifications=[])."),
        ("keycap nama LEO warna kuning, base putih, size sedang",
         make_draft("LEO", None, "Sedang", PUTIH, KUNING, None, None),
         "TextColorHex dan casingStyle belum disebut."),
        ("bikin keycap nama MIA font serif, body pink pastel",
         make_draft("MIA", "Serif", None, None, PINK_PASTEL, None, None),
         "TextColorHex, baseColorHex, size, dan casingStyle belum disebut."),
        ("keycap nama EKO warna biru hitam, dasar abu, casing smooth",
         make_draft("EKO", None, None, ABU, BIRU, HITAM, "Smooth"),
         "Hanya ukuran (size) belum disebut."),
    ]
    for prompt, d, note in partial_items:
        records.append(row(prompt, "CREATE_KEYCAP_DESIGN", "partial", d, note))

    # =========================================================================
    # 3. CREATE_KEYCAP_DESIGN — per_letter_color (26 sampel)
    # =========================================================================
    per_letter_items = [
        ("Nama GIFT, huruf G dan I warna pink pastel, F dan T warna ungu, tulisan putih, base hitam",
         make_draft("GIFT", None, None, HITAM, None, PUTIH, None,
                    per_body={0: PINK_PASTEL, 1: PINK_PASTEL, 2: UNGU, 3: UNGU}),
         "Warna body berbeda per pasangan huruf; size dan casingStyle belum disebut."),
        ("Buatkan keycap nama ADAM, huruf A warna merah, D warna kuning, M warna biru, tulisan putih, base hitam, font rounded, ukuran sedang, casing bubbly",
         make_draft("ADAM", "Rounded", "Sedang", HITAM, None, PUTIH, "Bubbly",
                    per_body={0: MERAH, 1: KUNING, 2: MERAH, 3: BIRU}),
         "Kedua huruf A merah, D kuning, M biru; semua slot lengkap."),
        ("keycap nama LOVE, L dan O warna pink fanta, V dan E warna putih, tulisan hitam, base hitam, ukuran sedang, casing bubbly, font rounded",
         make_draft("LOVE", "Rounded", "Sedang", HITAM, None, HITAM, "Bubbly",
                    per_body={0: PINK_FANTA, 1: PINK_FANTA, 2: PUTIH, 3: PUTIH}),
         "Dua grup warna berbeda, seluruh slot lengkap."),
        ("min buatin keycap nama DINA, D warna biru, I warna putih, N warna merah, A warna kuning, huruf hitam, dasar putih",
         make_draft("DINA", None, None, PUTIH, None, HITAM, None,
                    per_body={0: BIRU, 1: PUTIH, 2: MERAH, 3: KUNING}),
         "4 warna berbeda per huruf; size & casingStyle belum disebut."),
        ("kak keycap tulisan RAKA, R dan K warna hijau, kedua huruf A warna kuning, teks putih, base hitam, font sans, ukuran besar, casing smooth",
         make_draft("RAKA", "Sans", "Besar", HITAM, None, PUTIH, "Smooth",
                    per_body={0: HIJAU, 1: KUNING, 2: HIJAU, 3: KUNING}),
         "Warna selang-seling hijau-kuning, lengkap."),
        ("keycap nama BIMA, B warna hitam, I dan M warna abu-abu, A warna merah, tulisan putih, dasar putih, mono, kecil, smooth",
         make_draft("BIMA", "Mono", "Kecil", PUTIH, None, PUTIH, "Smooth",
                    per_body={0: HITAM, 1: ABU, 2: ABU, 3: MERAH}),
         "Grup tengah abu-abu, lengkap."),
        ("Buatin keycap nama LUNA, L & U warna ungu, N & A warna pink pastel, teks putih, base putih",
         make_draft("LUNA", None, None, PUTIH, None, PUTIH, None,
                    per_body={0: UNGU, 1: UNGU, 2: PINK_PASTEL, 3: PINK_PASTEL}),
         "Simbol & untuk pengelompokan huruf; size & casingStyle kosong."),
        ("keycap nama STAR, huruf S dan R warna biru, T dan A warna kuning, tulisan hitam, dasar abu-abu, ukuran sedang, bubbly",
         make_draft("STAR", None, "Sedang", ABU, None, HITAM, "Bubbly",
                    per_body={0: BIRU, 1: KUNING, 2: KUNING, 3: BIRU}),
         "Huruf luar biru, tengah kuning; fontName opsional sehingga clarifications=[]."),
        ("mau keycap nama HANA: H warna pink fanta, A warna putih, N warna pink pastel, semua huruf hitam, base putih",
         make_draft("HANA", None, None, PUTIH, None, HITAM, None,
                    per_body={0: PINK_FANTA, 1: PUTIH, 2: PINK_PASTEL, 3: PUTIH}),
         "Kedua huruf A putih, H pink fanta, N pink pastel; size & casing kosong."),
        ("keycap nama TAMA, huruf T warna merah, A dan M warna hitam, tulisan kuning, base hitam, ukuran kecil, font sans, casing smooth",
         make_draft("TAMA", "Sans", "Kecil", HITAM, None, KUNING, "Smooth",
                    per_body={0: MERAH, 1: HITAM, 2: HITAM, 3: HITAM}),
         "A muncul dua kali sehingga keduanya hitam; lengkap."),
        ("bikin keycap nama KIKI, K warna biru, I warna putih, teks hitam, base abu-abu, font rounded, ukuran sedang, bubbly",
         make_draft("KIKI", "Rounded", "Sedang", ABU, None, HITAM, "Bubbly",
                    per_body={0: BIRU, 1: PUTIH, 2: BIRU, 3: PUTIH}),
         "Pola huruf berulang K-biru, I-putih; lengkap."),
        ("keycap nama MOMO, M dan O selang seling merah dan putih (M merah, O putih), tulisan hitam, dasar hitam",
         make_draft("MOMO", None, None, HITAM, None, HITAM, None,
                    per_body={0: MERAH, 1: PUTIH, 2: MERAH, 3: PUTIH}),
         "Pengelompokan berulang M merah, O putih; size & casing kosong."),
        ("keycap tulisan BEST, B warna merah, E warna hijau, S warna biru, T warna kuning, tulisan putih, base putih, size medium, rounded, bubbly",
         make_draft("BEST", "Rounded", "Sedang", PUTIH, None, PUTIH, "Bubbly",
                    per_body={0: MERAH, 1: HIJAU, 2: BIRU, 3: KUNING}),
         "Pelangi 4 warna katalog, lengkap."),
        ("keycap nama ARIF, A + R warna biru royal, I + F warna abu-abu, huruf putih, base hitam, ukuran besar, casing smooth, serif",
         make_draft("ARIF", "Serif", "Besar", HITAM, None, PUTIH, "Smooth",
                    per_body={0: BIRU, 1: BIRU, 2: ABU, 3: ABU}),
         "Simbol + untuk pengelompokan warna."),
        ("min buatin keycap nama VINA, V dan N warna ungu, I dan A warna kuning, teks putih, dasar hitam",
         make_draft("VINA", None, None, HITAM, None, PUTIH, None,
                    per_body={0: UNGU, 1: KUNING, 2: UNGU, 3: KUNING}),
         "Warna selang-seling ungu-kuning; size & casing kosong."),
        ("keycap nama NINO, huruf N warna hitam, huruf I warna merah, huruf O warna abu-abu, tulisan putih, base putih, ukuran kecil, smooth",
         make_draft("NINO", None, "Kecil", PUTIH, None, PUTIH, "Smooth",
                    per_body={0: HITAM, 1: MERAH, 2: HITAM, 3: ABU}),
         "Kedua huruf N hitam; lengkap."),
        ("order keycap nama ZARA, Z warna hijau, A warna putih, R warna merah, teks hitam, base hitam, rounded, sedang, bubbly",
         make_draft("ZARA", "Rounded", "Sedang", HITAM, None, HITAM, "Bubbly",
                    per_body={0: HIJAU, 1: PUTIH, 2: MERAH, 3: PUTIH}),
         "Kedua huruf A putih, lengkap."),
        ("keycap nama COOL, huruf pertama biru, sisanya putih, tulisan hitam, base abu-abu, mono, sedang, smooth",
         make_draft("COOL", "Mono", "Sedang", ABU, None, HITAM, "Smooth",
                    per_body={0: BIRU, 1: PUTIH, 2: PUTIH, 3: PUTIH}),
         "Deskripsi posisional: huruf pertama biru, sisanya putih."),
        ("keycap nama HOME, H warna merah, O, M, E warna putih, tulisan hitam, dasar putih, ukuran kecil, casing bubbly",
         make_draft("HOME", None, "Kecil", PUTIH, None, HITAM, "Bubbly",
                    per_body={0: MERAH, 1: PUTIH, 2: PUTIH, 3: PUTIH}),
         "Satu huruf aksen merah, sisanya putih."),
        ("bikin keycap nama SARI, S dan A warna pink pastel, R dan I warna putih, teks pink fanta, base putih",
         make_draft("SARI", None, None, PUTIH, None, PINK_FANTA, None,
                    per_body={0: PINK_PASTEL, 1: PINK_PASTEL, 2: PUTIH, 3: PUTIH}),
         "Kombinasi dua varian pink berbeda; size & casing kosong."),
        ("keycap nama JAYA, J warna biru, Y warna hijau, A warna kuning, semua huruf hitam, dasar hitam",
         make_draft("JAYA", None, None, HITAM, None, HITAM, None,
                    per_body={0: BIRU, 1: KUNING, 2: HIJAU, 3: KUNING}),
         "A di indeks 1 dan 3 berwarna kuning; size & casing kosong."),
        ("keycap nama TEAM, huruf T dan E warna kuning, A dan M warna hitam, tulisan T dan E hitam, tulisan A dan M kuning, base abu-abu, ukuran sedang, smooth",
         make_draft("TEAM", None, "Sedang", ABU, None, None, "Smooth",
                    per_body={0: KUNING, 1: KUNING, 2: HITAM, 3: HITAM},
                    per_text={0: HITAM, 1: HITAM, 2: KUNING, 3: KUNING}),
         "Warna body dan teks sama-sama berbeda per grup huruf."),
        ("keycap nama BAYU, huruf B warna merah, A warna putih, Y warna biru, U warna kuning, base putih, font sans",
         make_draft("BAYU", "Sans", None, PUTIH, None, None, None,
                    per_body={0: MERAH, 1: PUTIH, 2: BIRU, 3: KUNING}),
         "Warna teks huruf, size, dan casingStyle belum disebut."),
        ("keycap nama OKTA, O & K badan biru, T & A badan merah, semua teks putih, base putih, casing bubbly, uk besar",
         make_draft("OKTA", None, "Besar", PUTIH, None, PUTIH, "Bubbly",
                    per_body={0: BIRU, 1: BIRU, 2: MERAH, 3: MERAH}),
         "Dua blok warna dengan fontName opsional kosong."),
        ("keycap nama RIO, R warna putih, I warna merah, O warna putih, huruf hitam, dasar hitam, mono, kecil, smooth",
         make_draft("RIO", "Mono", "Kecil", HITAM, None, HITAM, "Smooth",
                    per_body={0: PUTIH, 1: MERAH, 2: PUTIH}),
         "Tiga huruf dengan aksen merah di tengah, lengkap."),
        ("keycap nama GITA, huruf G warna ungu, I, T, A warna pink pastel, teks putih, base putih, casing casing bubbly, ukuran sedang",
         make_draft("GITA", None, "Sedang", PUTIH, None, PUTIH, "Bubbly",
                    per_body={0: UNGU, 1: PINK_PASTEL, 2: PINK_PASTEL, 3: PINK_PASTEL}),
         "Pengulangan kata ringan 'casing casing bubbly', warna per huruf jelas."),
    ]
    for prompt, d, note in per_letter_items:
        records.append(row(prompt, "CREATE_KEYCAP_DESIGN", "per_letter_color", d, note))

    # =========================================================================
    # 4. CREATE_KEYCAP_DESIGN — alphanumeric (22 sampel)
    # =========================================================================
    alphanum_items = [
        ("keycap nama X1 warna abu abu besar mono",
         make_draft("X1", "Mono", "Besar", None, ABU, None, None),
         "Alfanumerik 2 karakter; textColor, base, dan casing belum disebut."),
        ("Buatkan keycap kode R2D2 warna biru putih, dasar hitam, font mono, ukuran sedang, casing smooth",
         make_draft("R2D2", "Mono", "Sedang", HITAM, BIRU, PUTIH, "Smooth"),
         "Kombinasi huruf-angka lengkap 4 karakter."),
        ("min mau keycap tulisan B7 body merah huruf putih, base hitam, rounded, kecil, bubbly",
         make_draft("B7", "Rounded", "Kecil", HITAM, MERAH, PUTIH, "Bubbly"),
         "Kode 2 karakter B7 lengkap."),
        ("keycap angka 2026 warna hitam kuning, dasar kuning, font sans, ukuran besar, casing smooth",
         make_draft("2026", "Sans", "Besar", KUNING, HITAM, KUNING, "Smooth"),
         "Teks seluruhnya angka 4 digit valid (A-Z, 0-9)."),
        ("kak buatin keycap bertuliskan 'A1B2', badan hijau teks putih, alas putih, mono, sedang, bubbly",
         make_draft("A1B2", "Mono", "Sedang", PUTIH, HIJAU, PUTIH, "Bubbly"),
         "Alfanumerik dengan tanda kutip."),
        ("keycap nama K1M warna pink pastel huruf ungu, base putih",
         make_draft("K1M", None, None, PUTIH, PINK_PASTEL, UNGU, None),
         "Angka 1 di tengah huruf; size & casing kosong."),
        ("bikin keycap kode V8PRO warna hitam merah, dasar abu-abu, ukuran sedang, casing smooth, font mono",
         make_draft("V8PRO", "Mono", "Sedang", ABU, HITAM, MERAH, "Smooth"),
         "Alfanumerik 5 karakter lengkap."),
        ("mau keycap tulisan NO7, warna tombol putih tulisan hitam, base hitam, font serif, kecil, smooth",
         make_draft("NO7", "Serif", "Kecil", HITAM, PUTIH, HITAM, "Smooth"),
         "Kombinasi huruf dan angka di akhir."),
        ("keycap inisial 9A body biru",
         make_draft("9A", None, None, None, BIRU, None, None),
         "Parsial: hanya text 9A dan bodyColorHex biru."),
        ("order keycap tulisan '4U' tombol pink fanta huruf putih, dasar putih, rounded, sedang, bubbly",
         make_draft("4U", "Rounded", "Sedang", PUTIH, PINK_FANTA, PUTIH, "Bubbly"),
         "2 karakter alfanumerik lengkap."),
        ("keycap kode B16 warna abu-abu teks kuning, base hitam, ukuran besar, font sans, smooth",
         make_draft("B16", "Sans", "Besar", HITAM, ABU, KUNING, "Smooth"),
         "Alfanumerik 3 karakter lengkap."),
        ("min buatin keycap tulisan G5T warna kuning hitam",
         make_draft("G5T", None, None, None, KUNING, HITAM, None),
         "Alfanumerik parsial tanpa base, size, dan casing."),
        ("keycap angka 777 body merah huruf kuning, base hitam, font rounded, ukuran kecil, bubbly",
         make_draft("777", "Rounded", "Kecil", HITAM, MERAH, KUNING, "Bubbly"),
         "Angka saja 3 digit valid."),
        ("keycap nama R3N0 warna ungu putih, dasar putih, font mono, sedang, casing smooth",
         make_draft("R3N0", "Mono", "Sedang", PUTIH, UNGU, PUTIH, "Smooth"),
         "Gaya leetspeak valid (A-Z, 0-9)."),
        ("kak mau keycap tulisan 'ROOM101' warna hitam putih, base abu-abu",
         make_draft("ROOM101", None, None, ABU, HITAM, PUTIH, None),
         "Alfanumerik 7 karakter valid (<=8); size & casing kosong."),
        ("bikin keycap kode LAB24 warna hijau putih, dasar putih, font mono, kecil, bubbly",
         make_draft("LAB24", "Mono", "Kecil", PUTIH, HIJAU, PUTIH, "Bubbly"),
         "Alfanumerik 5 karakter lengkap."),
        ("keycap nama C4T warna pink pastel teks putih, ukuran kecil, font rounded, bubbly",
         make_draft("C4T", "Rounded", "Kecil", None, PINK_PASTEL, PUTIH, "Bubbly"),
         "Base belum disebut."),
        ("keycap kode 'TEAM99' warna biru kuning, base hitam, ukuran besar, smooth",
         make_draft("TEAM99", None, "Besar", HITAM, BIRU, KUNING, "Smooth"),
         "6 karakter alfanumerik, font opsional kosong."),
        ("order keycap tulisan 'M01' warna putih biru, dasar biru, mono, ukuran sedang, smooth",
         make_draft("M01", "Mono", "Sedang", BIRU, PUTIH, BIRU, "Smooth"),
         "3 karakter kode lengkap."),
        ("keycap nama A26CS059 warna hitam putih, base abu-abu, font mono, kecil, smooth",
         make_draft("A26CS059", "Mono", "Kecil", ABU, HITAM, PUTIH, "Smooth"),
         "Tepat 8 karakter (batas maksimum valid) campuran huruf-angka."),
        ("keycap tulisan 01 warna merah putih, casing bubbly",
         make_draft("01", None, None, None, MERAH, PUTIH, "Bubbly"),
         "Angka dengan leading zero tetap dipertahankan sebagai string."),
        ("min buatin keycap kode 'K9' huruf K warna biru, angka 9 warna kuning, teks putih, base hitam, sedang, bubbly",
         make_draft("K9", None, "Sedang", HITAM, None, PUTIH, "Bubbly",
                    per_body={0: BIRU, 1: KUNING}),
         "Alfanumerik 2 karakter dengan warna body berbeda per karakter."),
    ]
    for prompt, d, note in alphanum_items:
        records.append(row(prompt, "CREATE_KEYCAP_DESIGN", "alphanumeric", d, note))

    # =========================================================================
    # 5. CREATE_KEYCAP_DESIGN — ambiguous (22 sampel)
    # =========================================================================
    ambiguous_items = [
        ("Buatkan keycap buat kado pacar",
         None,
         "Prompt kado umum tanpa nama/warna/ukuran/casing; jangan mengarang nama.",
         None),
        ("min mau pesen puzzle keycap untuk hadiah ulang tahun sahabat",
         None,
         "Tidak ada spesifikasi visual maupun teks.",
         None),
        ("keycap nama LOVE warna pink",
         make_draft("LOVE", None, None, None, None, None, None),
         "Pink ambigu (Pink Pastel atau Pink Fanta); jangan tebak hex.",
         ["letters.bodyColorHex"]),
        ("bikin keycap nama DINA warna pink putih, base hitam, ukuran sedang, bubbly",
         make_draft("DINA", None, "Sedang", HITAM, None, PUTIH, "Bubbly"),
         "Body pink ambigu tanpa pastel/fanta.",
         ["letters.bodyColorHex"]),
        ("kak buatin keycap nama LUNA tulisan pink, body putih, dasar putih, rounded, kecil, smooth",
         make_draft("LUNA", "Rounded", "Kecil", PUTIH, PUTIH, None, "Smooth"),
         "Text color pink ambigu; harus tanya Pink Pastel atau Pink Fanta.",
         ["letters.textColorHex"]),
        ("keycap nama HANA warna putih, base pink, ukuran sedang, font serif, casing bubbly",
         make_draft("HANA", "Serif", "Sedang", None, PUTIH, None, "Bubbly"),
         "Base pink ambigu dan textColorHex belum disebut.",
         ["baseColorHex", "letters.textColorHex"]),
        ("mau keycap buat kado anniversary yg lucu",
         None,
         "Permintaan estetis umum tanpa detail konkret.",
         None),
        ("bikin keycap yang aesthetic buat ditaro di meja kerja dong",
         None,
         "Belum ada teks, warna, ukuran, maupun gaya casing.",
         None),
        ("keycap nama MAYA warna pink aja ya min, ukuran kecil",
         make_draft("MAYA", None, "Kecil", None, None, None, None),
         "Pink ambigu tanpa keterangan muda/tua.",
         ["letters.bodyColorHex"]),
        ("tolong buatin keycap buat kado wisuda adek",
         None,
         "Tidak ada slot konkret yang disebutkan.",
         None),
        ("keycap nama CITRA warna pink dan hitam, dasar pink",
         make_draft("CITRA", None, None, None, None, HITAM, None),
         "Baik body maupun base menyebut pink tanpa kualifikasi.",
         ["baseColorHex", "letters.bodyColorHex"]),
        ("kak mau pesan keycap yg cakep buat kado nikahan teman",
         None,
         "Vague gift prompt tanpa spesifikasi.",
         None),
        ("keycap nama SARI, body ungu, tulisan pink, base putih, ukuran besar, casing smooth",
         make_draft("SARI", None, "Besar", PUTIH, UNGU, None, "Smooth"),
         "Warna tulisan pink ambigu.",
         ["letters.textColorHex"]),
        ("bikinin puzzle keycap yang simple dan elegan",
         None,
         "Kata sifat subjektif tanpa nilai katalog.",
         None),
        ("keycap nama VELA warna pastel yang kalem",
         make_draft("VELA", None, None, None, None, None, None),
         "Warna pastel tidak spesifik (tidak jelas pink pastel atau lainnya).",
         ["letters.bodyColorHex"]),
        ("mau order keycap buat kado valentine cewek",
         None,
         "Tidak menyebutkan nama, warna katalog, ukuran, atau casing.",
         None),
        ("keycap nama GITA warna biru muda dan putih",
         make_draft("GITA", None, None, None, None, PUTIH, None),
         "Biru muda ambigu (katalog hanya menyediakan Biru Royal #2458E9).",
         ["letters.bodyColorHex"]),
        ("keycap nama NINA warna gelap ya min, jangan terang",
         make_draft("NINA", None, None, None, None, None, None),
         "Warna gelap tidak spesifik (bisa hitam, abu-abu, atau biru royal).",
         ["letters.bodyColorHex"]),
        ("buatin keycap nama RANI warna cerah aja",
         make_draft("RANI", None, None, None, None, None, None),
         "Warna cerah tidak spesifik; wajib klarifikasi.",
         ["letters.bodyColorHex"]),
        ("keycap nama MIA warna pink, base pink, font rounded, ukuran sedang, bubbly",
         make_draft("MIA", "Rounded", "Sedang", None, None, None, "Bubbly"),
         "Keduanya pink ambigu tanpa pastel/fanta.",
         ["baseColorHex", "letters.bodyColorHex"]),
        ("pengen keycap buat kenang-kenangan satu tim",
         None,
         "Belum ada teks/inisial maupun spesifikasi visual.",
         None),
        ("keycap nama FIRA warna merah atau biru ya bagusnya? terserah deh",
         make_draft("FIRA", None, None, None, None, None, None),
         "Pelanggan belum memilih pasti antara merah atau biru; jangan menebak.",
         ["letters.bodyColorHex"]),
    ]
    for prompt, d, note, extra in ambiguous_items:
        records.append(row(prompt, "CREATE_KEYCAP_DESIGN", "ambiguous", d, note, extra_clar=extra))

    # =========================================================================
    # 6. CREATE_KEYCAP_DESIGN — out_of_catalog_color (20 sampel)
    # =========================================================================
    ooc_color_items = [
        ("keycap nama ADAM warna coklat tulisan putih, base hitam, ukuran sedang, casing smooth",
         make_draft("ADAM", None, "Sedang", HITAM, None, PUTIH, "Smooth"),
         "Coklat di luar palet default; jangan keluarkan hex coklat.",
         ["letters.bodyColorHex"]),
        ("min buatin keycap nama DINA warna oranye huruf hitam, dasar putih",
         make_draft("DINA", None, None, PUTIH, None, HITAM, None),
         "Oranye tidak tersedia di katalog default 10 warna.",
         ["letters.bodyColorHex"]),
        ("keycap nama RAKA warna emas tulisan hitam, base hitam, font serif, besar, smooth",
         make_draft("RAKA", "Serif", "Besar", HITAM, None, HITAM, "Smooth"),
         "Emas/gold di luar katalog.",
         ["letters.bodyColorHex"]),
        ("mau keycap nama LUNA warna tosca dan putih, ukuran kecil, casing bubbly",
         make_draft("LUNA", None, "Kecil", None, None, PUTIH, "Bubbly"),
         "Tosca di luar katalog default.",
         ["letters.bodyColorHex"]),
        ("kak bikin keycap nama BIMA warna navy tulisan putih, base hitam, mono, sedang, smooth",
         make_draft("BIMA", "Mono", "Sedang", HITAM, None, PUTIH, "Smooth"),
         "Navy/biru dongker tidak tersedia di katalog default.",
         ["letters.bodyColorHex"]),
        ("keycap nama SINTA body putih huruf gold, dasar hitam, rounded, sedang, bubbly",
         make_draft("SINTA", "Rounded", "Sedang", HITAM, PUTIH, None, "Bubbly"),
         "Warna tulisan gold di luar katalog.",
         ["letters.textColorHex"]),
        ("keycap nama HANA warna krem, tulisan coklat, dasar putih",
         make_draft("HANA", None, None, PUTIH, None, None, None),
         "Krem dan coklat sama-sama di luar katalog default.",
         ["letters.bodyColorHex", "letters.textColorHex"]),
        ("bikin keycap nama TAMA body biru, huruf putih, base maroon, ukuran besar, smooth",
         make_draft("TAMA", None, "Besar", None, BIRU, PUTIH, "Smooth"),
         "Base maroon tidak ada di katalog.",
         ["baseColorHex"]),
        ("keycap nama ARIF warna silver tulisan hitam, dasar abu-abu, font mono, kecil, smooth",
         make_draft("ARIF", "Mono", "Kecil", ABU, None, HITAM, "Smooth"),
         "Silver tidak tersedia di katalog (tidak otomatis disamakan dengan abu-abu).",
         ["letters.bodyColorHex"]),
        ("order keycap nama VINA warna sage green huruf putih, base putih, sans, sedang, bubbly",
         make_draft("VINA", "Sans", "Sedang", PUTIH, None, PUTIH, "Bubbly"),
         "Sage green di luar katalog default.",
         ["letters.bodyColorHex"]),
        ("keycap nama MOMO body orange tulisan putih, base hitam, ukuran kecil, bubbly",
         make_draft("MOMO", None, "Kecil", HITAM, None, PUTIH, "Bubbly"),
         "Orange (Inggris) di luar katalog default.",
         ["letters.bodyColorHex"]),
        ("min keycap nama BAYU warna cyan dan hitam, dasar putih",
         make_draft("BAYU", None, None, PUTIH, None, HITAM, None),
         "Cyan tidak tersedia di katalog.",
         ["letters.bodyColorHex"]),
        ("keycap nama DEWI warna lilac huruf putih, base hitam, font rounded, ukuran sedang, smooth",
         make_draft("DEWI", "Rounded", "Sedang", HITAM, None, PUTIH, "Smooth"),
         "Lilac di luar katalog (katalog hanya menyediakan Ungu #8B5CF6).",
         ["letters.bodyColorHex"]),
        ("bikin keycap nama NINO warna beige, dasar putih, ukuran kecil",
         make_draft("NINO", None, "Kecil", PUTIH, None, None, None),
         "Beige di luar katalog default.",
         ["letters.bodyColorHex"]),
        ("keycap nama FIRA body hitam tulisan putih, base olive, font sans, sedang, smooth",
         make_draft("FIRA", "Sans", "Sedang", None, HITAM, PUTIH, "Smooth"),
         "Base olive di luar katalog.",
         ["baseColorHex"]),
        ("kak keycap nama CITRA warna mint huruf putih, base putih, rounded, besar, bubbly",
         make_draft("CITRA", "Rounded", "Besar", PUTIH, None, PUTIH, "Bubbly"),
         "Mint tidak tersedia di katalog.",
         ["letters.bodyColorHex"]),
        ("keycap nama JONI warna magenta teks hitam, dasar putih",
         make_draft("JONI", None, None, PUTIH, None, HITAM, None),
         "Magenta di luar katalog default.",
         ["letters.bodyColorHex"]),
        ("mau keycap nama ZARA warna peach huruf putih, dasar abu-abu, casing smooth",
         make_draft("ZARA", None, None, ABU, None, PUTIH, "Smooth"),
         "Peach di luar katalog default.",
         ["letters.bodyColorHex"]),
        ("keycap nama RENO warna turquoise dan kuning, base hitam, ukuran sedang, bubbly",
         make_draft("RENO", None, "Sedang", HITAM, None, KUNING, "Bubbly"),
         "Turquoise tidak tersedia di katalog.",
         ["letters.bodyColorHex"]),
        ("keycap nama GITA body kuning huruf merah marun, dasar putih, mono, kecil, smooth",
         make_draft("GITA", "Mono", "Kecil", PUTIH, KUNING, None, "Smooth"),
         "Warna tulisan merah marun di luar katalog.",
         ["letters.textColorHex"]),
    ]
    for prompt, d, note, extra in ooc_color_items:
        records.append(row(prompt, "CREATE_KEYCAP_DESIGN", "out_of_catalog_color", d, note, extra_clar=extra))

    # =========================================================================
    # 7. CREATE_KEYCAP_DESIGN — over_length (20 sampel)
    # =========================================================================
    over_length_items = [
        ("Buatkan keycap nama ALEXANDER warna merah",
         None,
         "ALEXANDER 9 huruf (>8); teks tidak boleh masuk draft dan harus masuk klarifikasi."),
        ("min mau keycap nama CHRISTINA warna biru putih, base hitam, ukuran sedang, font rounded, casing bubbly",
         make_draft(None, "Rounded", "Sedang", HITAM, None, None, "Bubbly"),
         "CHRISTINA 9 huruf (>8); font, size, base disimpan, tapi text & letters dihilangkan karena tanpa text."),
        ("kak buatin puzzle keycap tulisan NATHANIEL warna hitam",
         None,
         "NATHANIEL 9 huruf (>8); wajib ditolak dan tanya singkatan maks 8 karakter."),
        ("bikin keycap nama SEBASTIAN, font mono, ukuran besar, base putih",
         make_draft(None, "Mono", "Besar", PUTIH, None, None, None),
         "SEBASTIAN 9 huruf (>8); field valid non-text tetap dipertahankan."),
        ("keycap nama VALENTINA warna pink pastel tulisan putih, dasar putih",
         make_draft(None, None, None, PUTIH, None, None, None),
         "VALENTINA 9 huruf (>8); baseColorHex valid tetap dipertahankan, letters tidak boleh ada tanpa text."),
        ("order keycap tulisan 'FRANSISKA' warna ungu",
         None,
         "FRANSISKA 9 huruf (>8) bertanda kutip."),
        ("mau pesen keycap nama ELIZABETH, size small, font serif",
         make_draft(None, "Serif", "Kecil", None, None, None, None),
         "ELIZABETH 9 huruf (>8); size & font valid disimpan."),
        ("keycap nama CHARLOTTE warna kuning hitam, dasar abu-abu",
         make_draft(None, None, None, ABU, None, None, None),
         "CHARLOTTE 9 huruf (>8)."),
        ("tolong buatin keycap nama GABRIELLA ukuran sedang",
         make_draft(None, None, "Sedang", None, None, None, None),
         "GABRIELLA 9 huruf (>8); size disimpan."),
        ("keycap nama FERDINAND warna hijau",
         None,
         "FERDINAND 9 huruf (>8)."),
        ("min bikin keycap nama KATHERINE, base hitam, ukuran besar",
         make_draft(None, None, "Besar", HITAM, None, None, None),
         "KATHERINE 9 huruf (>8); base & size valid disimpan."),
        ("keycap bertuliskan ANASTASIA warna pink fanta",
         None,
         "ANASTASIA 9 huruf (>8)."),
        ("bikin keycap nama MAGDALENA warna putih biru, font rounded",
         make_draft(None, "Rounded", None, None, None, None, None),
         "MAGDALENA 9 huruf (>8)."),
        ("kak order keycap nama BENEDICTUS warna hitam putih",
         None,
         "BENEDICTUS 10 huruf (>8)."),
        ("keycap tulisan ALESSANDRA warna biru",
         None,
         "ALESSANDRA 10 huruf (>8)."),
        ("mau keycap nama MUHAMMADZ ukuran kecil, font sans",
         make_draft(None, "Sans", "Kecil", None, None, None, None),
         "MUHAMMADZ 9 huruf (>8)."),
        ("keycap nama PRISCILLA warna merah putih, dasar putih",
         make_draft(None, None, None, PUTIH, None, None, None),
         "PRISCILLA 9 huruf (>8)."),
        ("buatin keycap nama STEPHANIE warna ungu putih",
         None,
         "STEPHANIE 9 huruf (>8)."),
        ("keycap tulisan 'VERONIKAA' warna biru, base abu-abu, ukuran sedang",
         make_draft(None, None, "Sedang", ABU, None, None, None),
         "VERONIKAA 9 huruf (>8)."),
        ("keycap nama ILHAM12345 warna hitam kuning",
         None,
         "ILHAM12345 10 karakter alfanumerik (>8)."),
    ]
    for prompt, d, note in over_length_items:
        records.append(row(prompt, "CREATE_KEYCAP_DESIGN", "over_length", d, note, extra_clar=["text"]))

    # =========================================================================
    # 8. UPDATE_KEYCAP_DRAFT — multi_turn_update (48 sampel)
    # =========================================================================
    p_adam = make_draft("ADAM", "Rounded", "Sedang", PUTIH, BIRU, PUTIH, "Bubbly")
    p_dina = make_draft("DINA", "Sans", "Kecil", HITAM, PINK_PASTEL, PUTIH, "Smooth")
    p_raka = make_draft("RAKA", "Mono", "Besar", ABU, HITAM, KUNING, "Bubbly")
    p_gift = make_draft("GIFT", "Sans", "Sedang", HITAM, None, PUTIH, "Smooth",
                        per_body={0: PINK_PASTEL, 1: PINK_PASTEL, 2: UNGU, 3: UNGU})
    p_love = make_draft("LOVE", "Rounded", "Kecil", PUTIH, PINK_FANTA, PUTIH, "Bubbly")
    p_bima = make_draft("BIMA", "Serif", "Sedang", PUTIH, MERAH, HITAM, "Smooth")
    p_luna = make_draft("LUNA", "Rounded", "Besar", HITAM, UNGU, PUTIH, "Bubbly")
    p_x1 = make_draft("X1", "Mono", "Kecil", HITAM, ABU, KUNING, "Smooth")
    p_partial = make_draft("SINTA", None, None, None, HIJAU, None, None)
    p_hana = make_draft("HANA", "Sans", "Sedang", PUTIH, KUNING, HITAM, "Bubbly")
    p_tama = make_draft("TAMA", "Mono", "Besar", HITAM, HIJAU, PUTIH, "Smooth")
    p_momo = make_draft("MOMO", "Rounded", "Kecil", ABU, PUTIH, BIRU, "Bubbly")

    update_items = [
        ("ganti warna dasar jadi hitam, casingnya halus aja", p_adam,
         update_draft(p_adam, base=HITAM, casing="Smooth"),
         "Skenario wajib multi-turn: base berubah Hitam, casing Smooth, lainnya tetap.", None),
        ("ubah ukuran jadi besar ya min", p_adam,
         update_draft(p_adam, size="Besar"),
         "Hanya size berubah ke Besar.", None),
        ("ganti fontnya jadi mono dong", p_dina,
         update_draft(p_dina, font="Mono"),
         "Hanya fontName berubah ke Mono.", None),
        ("casingnya jadi bubbly aja kak", p_dina,
         update_draft(p_dina, casing="Bubbly"),
         "Hanya casingStyle semua huruf berubah Bubbly.", None),
        ("ubah warna tombolnya jadi merah", p_adam,
         update_draft(p_adam, body=MERAH),
         "Hanya bodyColorHex semua huruf berubah Merah.", None),
        ("warna tulisannya ganti hitam ya", p_adam,
         update_draft(p_adam, text_color=HITAM),
         "Hanya textColorHex semua huruf berubah Hitam.", None),
        ("ganti base jadi putih dan ukuran jadi sedang", p_raka,
         update_draft(p_raka, base=PUTIH, size="Sedang"),
         "Dua slot berubah: baseColorHex dan size.", None),
        ("ubah teksnya jadi ADIT dong, warna dll sama aja", p_adam,
         update_draft(p_adam, text="ADIT"),
         "Teks berubah jadi ADIT, seluruh warna/font/size/casing uniform terbawa.", None),
        ("ganti warna dasar jadi putih, warna huruf per kotaknya jangan diubah", p_gift,
         update_draft(p_gift, base=PUTIH),
         "Base berubah Putih; warna per huruf G,I pink pastel dan F,T ungu tetap utuh.", None),
        ("huruf G nya ganti warna biru aja ya", p_gift,
         update_draft(p_gift, per_body={0: BIRU}),
         "Hanya huruf G (indeks 0) berubah Biru Royal; I, F, T tidak berubah.", None),
        ("huruf F dan T ganti jadi kuning", p_gift,
         update_draft(p_gift, per_body={2: KUNING, 3: KUNING}),
         "Hanya huruf F dan T berubah Kuning; G dan I tetap Pink Pastel.", None),
        ("ganti font serif terus ukurannya kecilin jadi kecil", p_raka,
         update_draft(p_raka, font="Serif", size="Kecil"),
         "Font berubah Serif, size Kecil.", None),
        ("min ganti tulisan jadi 'R2D2' ya", p_raka,
         update_draft(p_raka, text="R2D2"),
         "Mengganti teks ke alfanumerik 4 karakter valid.", None),
        ("badannya ganti warna hijau, tulisannya jadi putih", p_bima,
         update_draft(p_bima, body=HIJAU, text_color=PUTIH),
         "Body berubah Hijau, text color berubah Putih.", None),
        ("dasarnya ganti abu-abu aja", p_love,
         update_draft(p_love, base=ABU),
         "Hanya baseColorHex berubah Abu-abu.", None),
        ("ganti casing jadi smooth, font jadi sans", p_love,
         update_draft(p_love, casing="Smooth", font="Sans"),
         "Casing Smooth dan font Sans berubah, lainnya tetap.", None),
        ("tolong ganti warna body jadi soft pink", p_luna,
         update_draft(p_luna, body=PINK_PASTEL),
         "Sinonim soft pink -> Pink Pastel.", None),
        ("ubah ukuran jadi medium ya kak", p_luna,
         update_draft(p_luna, size="Sedang"),
         "Sinonim medium -> Sedang.", None),
        ("tambahkan ukuran kecil, warna huruf putih, base putih, casing smooth", p_partial,
         update_draft(p_partial, size="Kecil", text_color=PUTIH, base=PUTIH, casing="Smooth"),
         "Melengkapi draf parsial sebelumnya dengan 4 field sekaligus.", None),
        ("ganti namanya jadi SARI, terus base-nya hitam", p_partial,
         update_draft(p_partial, text="SARI", base=HITAM),
         "Nama berubah SARI dengan body hijau terbawa; size, textColor, casing tetap diklarifikasi.", None),
        ("ubah semua huruf jadi warna kuning", p_gift,
         update_draft(p_gift, body=KUNING),
         "Menimpa seluruh warna per-huruf menjadi seragam Kuning.", None),
        ("ganti warna tombol jadi pink fanta", p_hana,
         update_draft(p_hana, body=PINK_FANTA),
         "Hanya body berubah Pink Fanta.", None),
        ("ubah teks jadi 'H4NA' dong", p_hana,
         update_draft(p_hana, text="H4NA"),
         "Revisi teks menjadi alfanumerik H4NA.", None),
        ("dasarnya ganti merah, casingnya jadi bubbly", p_tama,
         update_draft(p_tama, base=MERAH, casing="Bubbly"),
         "Base berubah Merah, casing berubah dari Smooth ke Bubbly.", None),
        ("ganti ukuran jadi kecil, hurufnya tetap ungu ya", p_luna,
         update_draft(p_luna, size="Kecil"),
         "Size berubah dari Besar ke Kecil; warna body ungu dan lainnya tetap.", None),
        ("tolong ubah warnanya jadi biru untuk body, base tetap abu-abu", p_momo,
         update_draft(p_momo, body=BIRU),
         "Body berubah Biru Royal; base tetap Abu-abu.", None),
        ("tulisan momo ganti warna hitam aja deh", p_momo,
         update_draft(p_momo, text_color=HITAM),
         "Hanya textColor berubah Hitam.", None),
        ("revisi kak, fontnya ganti rounded, ukurannya jadi besar", p_bima,
         update_draft(p_bima, font="Rounded", size="Besar"),
         "Font Rounded dan size Besar.", None),
        ("ganti warna dasar jadi kuning, terus warna tombol jadi biru", p_x1,
         update_draft(p_x1, base=KUNING, body=BIRU),
         "Multi-turn pada draf alfanumerik X1.", None),
        ("angka 1 di X1 ganti warna merah aja ya", p_x1,
         update_draft(p_x1, per_body={1: MERAH}),
         "Per-character update hanya pada indeks 1 ('1').", None),
        ("ganti teksnya jadi 'ALEXANDER' dong min", p_adam,
         copy.deepcopy(p_adam),
         "Revisi melebihi 8 karakter ditolak; teks lama ADAM dipertahankan dan 'text' diklarifikasi.",
         ["text"]),
        ("ubah nama jadi CHRISTINA aja kak", p_dina,
         copy.deepcopy(p_dina),
         "Revisi >8 karakter ditolak; teks lama DINA dipertahankan.",
         ["text"]),
        ("ganti warna dasar jadi coklat dong", p_adam,
         copy.deepcopy(p_adam),
         "Warna coklat di luar katalog; base lama Putih dipertahankan dan baseColorHex diklarifikasi.",
         ["baseColorHex"]),
        ("ubah warna tombolnya jadi oranye ya", p_bima,
         copy.deepcopy(p_bima),
         "Warna oranye di luar katalog; body lama Merah dipertahankan.",
         ["letters.bodyColorHex"]),
        ("ganti bodynya jadi pink aja min", p_raka,
         copy.deepcopy(p_raka),
         "Pink ambigu tanpa pastel/fanta; body lama Hitam dipertahankan dan diklarifikasi.",
         ["letters.bodyColorHex"]),
        ("ubah warna tulisannya jadi gold dong", p_luna,
         copy.deepcopy(p_luna),
         "Gold di luar katalog; textColor lama Putih dipertahankan.",
         ["letters.textColorHex"]),
        ("ganti warna huruf A yang pertama aja jadi merah", p_adam,
         update_draft(p_adam, per_body={0: MERAH}),
         "Perubahan hanya pada huruf A pertama (indeks 0), A kedua tetap Biru.", None),
        ("min ganti housing jadi hitam ya", p_hana,
         update_draft(p_hana, base=HITAM),
         "Sinonim housing -> baseColorHex Hitam.", None),
        ("ukurannya kecilin jadi small aja", p_tama,
         update_draft(p_tama, size="Kecil"),
         "Sinonim small -> Kecil.", None),
        ("fontnya ganti sans, casingnya jadi bubbly dong", p_bima,
         update_draft(p_bima, font="Sans", casing="Bubbly"),
         "Font Sans dan casing Bubbly.", None),
        ("ganti teks jadi 'BIMA99', warna sama persis", p_bima,
         update_draft(p_bima, text="BIMA99"),
         "Mengganti teks 4 huruf menjadi 6 karakter alfanumerik valid.", None),
        ("huruf L dan O ganti warna kuning, V dan E tetep pink fanta", p_love,
         update_draft(p_love, per_body={0: KUNING, 1: KUNING}),
         "Revisi sebagian huruf ke per-letter color; V dan E tetap Pink Fanta.", None),
        ("base-nya ganti jadi biru royal aja kak", p_dina,
         update_draft(p_dina, base=BIRU),
         "Biru royal -> #2458E9 pada baseColorHex.", None),
        ("ganti badan tombol jadi abu abu, tulisan jadi hitam", p_tama,
         update_draft(p_tama, body=ABU, text_color=HITAM),
         "Body Abu-abu, text color Hitam.", None),
        ("ubah nama jadi DARA ya, trs casing halus", p_luna,
         update_draft(p_luna, text="DARA", casing="Smooth"),
         "Nama berubah DARA dan casing Smooth.", None),
        ("warna tulisannya aja yg ganti merah, lainnya jangan", p_love,
         update_draft(p_love, text_color=MERAH),
         "Hanya textColorHex berubah Merah.", None),
        ("min ganti font jadi rounded, warna base jadi putih, ukuran sedang", p_raka,
         update_draft(p_raka, font="Rounded", base=PUTIH, size="Sedang"),
         "3 field berubah sekaligus, teks dan warna huruf/tombol tetap.", None),
        ("ganti warna tombol jadi navy dong kak", p_momo,
         copy.deepcopy(p_momo),
         "Navy di luar katalog; body lama Putih dipertahankan dan diklarifikasi.",
         ["letters.bodyColorHex"]),
    ]
    for prompt, prev, exp, note, extra in update_items:
        records.append(row(
            prompt, "UPDATE_KEYCAP_DRAFT", "multi_turn_update", exp, note,
            previous_draft=prev, extra_clar=extra,
        ))

    # =========================================================================
    # 9. ASK_RECOMMENDATION — recommendation (26 sampel)
    # =========================================================================
    rec_items = [
        ("min saran kombinasi warna keycap yang cocok buat kado cowok dong", None,
         "Minta rekomendasi warna tanpa nama maupun constraint eksplisit."),
        ("kak rekomendasi warna keycap yang aesthetic buat cewek dong", None,
         "Rekomendasi estetika umum, jangan mengarang nama."),
        ("bagusnya font apa ya buat puzzle keycap biar keliatan lucu?", None,
         "Minta saran font tanpa teks maupun warna."),
        ("mending casing smooth atau bubbly ya buat keycap harian?", None,
         "Pertanyaan perbandingan gaya casing."),
        ("ukuran kecil, sedang, atau besar yg paling pas buat gantungan meja?", None,
         "Minta rekomendasi ukuran."),
        ("ada rekomendasi kombinasi warna kontras yang gampang dibaca?", None,
         "Minta saran kombinasi warna kontras."),
        ("min kalau buat kado ulang tahun anak kecil enaknya warna apa ya?", None,
         "Rekomendasi warna untuk kado anak."),
        ("saran warna keycap tema monochrome dong kak", None,
         "Minta rekomendasi bertema monokrom tanpa mengarang nama."),
        ("bagusnya pakai warna dasar putih atau hitam ya?", None,
         "Minta saran pemilihan baseColorHex."),
        ("rekomendasi warna tulisan yg cocok kalau tombolnya warna biru royal?",
         make_draft(None, None, None, None, BIRU, None, None),
         "Minta saran textColor; tidak ada text sehingga letters tidak dibuat (body disebut biru royal)."),
        ("min kalau nama RAKA enaknya kombinasi warna apa ya?",
         make_draft("RAKA", None, None, None, None, None, None),
         "Nama eksplisit RAKA dipertahankan, warna/base/size/casing tidak dikarang."),
        ("kasih ide dong warna keycap nama LUNA yang kalem dan soft",
         make_draft("LUNA", None, None, None, None, None, None),
         "Nama LUNA eksplisit, warna tidak dikarang."),
        ("rekomendasi font untuk nama ADAM yg keliatan modern",
         make_draft("ADAM", None, None, None, None, None, None),
         "Nama ADAM eksplisit, font tidak dikarang."),
        ("kak kalau base hitam, warna tombol & huruf apa yang paling keren?",
         make_draft(None, None, None, HITAM, None, None, None),
         "Base hitam eksplisit dipertahankan."),
        ("lebih bagus pink pastel atau pink fanta ya buat kado pacar?", None,
         "Membandingkan dua varian pink katalog; jangan memilih sendiri."),
        ("saran warna keycap tema pastel dong min", None,
         "Minta saran tema pastel tanpa slot spesifik."),
        ("mending font sans, serif, mono, atau rounded buat inisial 2 huruf?", None,
         "Minta rekomendasi font."),
        ("tolong rekomendasiin perpaduan warna keycap biar ga norak", None,
         "Rekomendasi warna umum."),
        ("min kalau buat kado wisuda bagusnya pakai ukuran sedang atau besar?", None,
         "Rekomendasi ukuran untuk wisuda."),
        ("saran kombinasi warna buat keycap nama BIMA, base putih",
         make_draft("BIMA", None, None, PUTIH, None, None, None),
         "Text BIMA dan base putih eksplisit dipertahankan."),
        ("warna apa yang cocok dipadukan sama warna ungu di katalog kalian?", None,
         "Tanya rekomendasi pasangan warna untuk ungu."),
        ("kak ada saran gaya keycap buat meja setup gaming?", None,
         "Rekomendasi gaya umum tanpa slot spesifik."),
        ("mending warna huruf putih atau hitam kalau tombolnya warna kuning?", None,
         "Tanya saran kontras warna huruf untuk tombol kuning."),
        ("buat kado couple enaknya warna apa ya min? yg matching", None,
         "Rekomendasi tema couple tanpa mengarang nama pasangan."),
        ("rekomendasi ukuran dan casing buat keycap nama 4 huruf dong", None,
         "Minta rekomendasi size & casing."),
        ("font mono cocok ga buat tulisan angka kayak 2026?",
         make_draft("2026", None, None, None, None, None, None),
         "Angka 2026 eksplisit disebut, font masih ditanyakan (belum diputuskan)."),
    ]
    for prompt, d, note in rec_items:
        records.append(row(prompt, "ASK_RECOMMENDATION", "recommendation", d, note))

    # =========================================================================
    # 10. OUT_OF_SCOPE — out_of_scope (50 sampel: Web Generator Policy)
    #   - admin_shopee_tokopedia: harga detail, diskon/bulk, ongkir, COD, stok,
    #     komplain, retur, produk di luar katalog web, chat umum
    #   - web_other_product: produk GifteryArt lain di web (Clicker 3D/2D UV,
    #     Keychain UV, upload gambar PNG, kode desain GFT-XXXXXX)
    # =========================================================================
    oos_items = [
        # --- Produk / fitur lain di website (web_other_product) ---
        ("Buatkan fidget clicker gambar kucing", "web_other_product", "Produk Fidget Clicker di luar cakupan Puzzle Keycap."),
        ("mau desain fidget clicker 3D bentuk donat", "web_other_product", "Produk Fidget Clicker 3D."),
        ("bisa custom fidget clicker 2D UV pakai foto anjing?", "web_other_product", "Produk Fidget Clicker 2D UV."),
        ("order gantungan kunci UV bentuk bintang", "web_other_product", "Produk Keychain UV."),
        ("bikin keychain UV logo komunitas", "web_other_product", "Produk Keychain UV."),
        ("bikin fidget clicker isi 4 tombol", "web_other_product", "Produk Fidget Clicker."),
        ("cara upload gambar PNG buat clicker 3D gimana?", "web_other_product", "Pertanyaan fitur generator Clicker 3D."),
        ("kenapa gambar clicker 3D aku dialihkan ke clicker 2D UV?", "web_other_product", "Aturan batas 4 warna Clicker 3D di web."),
        ("di mana menu untuk bikin gantungan kunci UV?", "web_other_product", "Navigasi menu produk UV di website."),
        ("gimana cara pakai kode desain GFT-XXXXXX pas checkout?", "web_other_product", "Panduan alur kode desain di website."),
        ("bisa bikin fidget clicker pakai suara klik pelan?", "web_other_product", "Produk Fidget Clicker."),
        ("mau atur posisi dan rotasi gambar UV di base 3D", "web_other_product", "Fitur studio Clicker 2D / Keychain UV."),
        # --- Harga, komersial, pengiriman, & luar topik (admin_shopee_tokopedia) ---
        ("harga keycap custom itu mulai dari berapa sih?", "admin_shopee_tokopedia", "Pertanyaan harga → arahkan hubungi admin Shopee/Tokopedia."),
        ("kalau nama 6 huruf beda warna total harganya jadi berapa?", "admin_shopee_tokopedia", "Rincian harga per huruf → arahkan hubungi admin Shopee/Tokopedia."),
        ("biaya tambahan kalau pakai casing bubbly berapa rupiah?", "admin_shopee_tokopedia", "Pertanyaan biaya varian → arahkan hubungi admin Shopee/Tokopedia."),
        ("ada diskon buat pembelian di atas 10 unit?", "admin_shopee_tokopedia", "Pertanyaan diskon kuantitas → arahkan hubungi admin Shopee/Tokopedia."),
        ("kalau pesan 500 pcs untuk souvenir seminar dapat harga grosir berapa?", "admin_shopee_tokopedia", "Penawaran B2B/bulk → arahkan hubungi admin Shopee/Tokopedia."),
        ("ada harga khusus reseller atau dropship?", "admin_shopee_tokopedia", "Pertanyaan bisnis/reseller → arahkan hubungi admin Shopee/Tokopedia."),
        ("ongkir ke Surabaya berapa ya?", "admin_shopee_tokopedia", "Pertanyaan ongkir → arahkan hubungi admin Shopee/Tokopedia."),
        ("estimasi pengiriman ke Bandung berapa hari?", "admin_shopee_tokopedia", "Pertanyaan estimasi pengiriman → arahkan hubungi admin Shopee/Tokopedia."),
        ("bisa kirim pakai ekspedisi J&T atau SiCepat?", "admin_shopee_tokopedia", "Pertanyaan kurir → arahkan hubungi admin Shopee/Tokopedia."),
        ("bisa kirim ke luar negeri kayak Malaysia?", "admin_shopee_tokopedia", "Pengiriman internasional → arahkan hubungi admin Shopee/Tokopedia."),
        ("stok warna biru royal masih ready ga?", "admin_shopee_tokopedia", "Pertanyaan ketersediaan stok → arahkan hubungi admin Shopee/Tokopedia."),
        ("berapa lama proses produksi pre-order?", "admin_shopee_tokopedia", "Pertanyaan SLA produksi → arahkan hubungi admin Shopee/Tokopedia."),
        ("resi pesanan aku kok belum update?", "admin_shopee_tokopedia", "Pelacakan resi → arahkan hubungi admin Shopee/Tokopedia."),
        ("paketku nyangkut di gudang kurir nih", "admin_shopee_tokopedia", "Komplain pengiriman → arahkan hubungi admin Shopee/Tokopedia."),
        ("bisa bayar COD ga?", "admin_shopee_tokopedia", "Metode pembayaran COD → arahkan hubungi admin Shopee/Tokopedia."),
        ("pembayaran via transfer BCA atau ShopeePay bisa?", "admin_shopee_tokopedia", "Metode pembayaran → arahkan hubungi admin Shopee/Tokopedia."),
        ("bisa cicilan 0% pakai kartu kredit?", "admin_shopee_tokopedia", "Cicilan pembayaran → arahkan hubungi admin Shopee/Tokopedia."),
        ("bisa terbitkan faktur pajak untuk pembelian kantor?", "admin_shopee_tokopedia", "Faktur pajak → arahkan hubungi admin Shopee/Tokopedia."),
        ("ada promo gratis ongkir bulan ini?", "admin_shopee_tokopedia", "Promosi/voucher → arahkan hubungi admin Shopee/Tokopedia."),
        ("barang yang datang pecah, mau ajukan komplain dan refund", "admin_shopee_tokopedia", "Keluhan/refund → arahkan hubungi admin Shopee/Tokopedia."),
        ("pesanan kemarin salah warna, bisa tukar barang?", "admin_shopee_tokopedia", "Komplain salah kirim → arahkan hubungi admin Shopee/Tokopedia."),
        ("tolong batalkan pesanan nomor 12345", "admin_shopee_tokopedia", "Pembatalan pesanan → arahkan hubungi admin Shopee/Tokopedia."),
        ("toko offline-nya ada di mana dan buka jam berapa?", "admin_shopee_tokopedia", "Lokasi & jam operasional → arahkan hubungi admin Shopee/Tokopedia."),
        ("jual switch Outemu Blue atau Gateron Milky Yellow?", "admin_shopee_tokopedia", "Komponen keyboard mekanikal → arahkan hubungi admin Shopee/Tokopedia."),
        ("keycap ini profil Cherry atau OEM buat keyboard mechanical?", "admin_shopee_tokopedia", "Profil keycap mekanikal → arahkan hubungi admin Shopee/Tokopedia."),
        ("bisa cetak casing HP custom nama juga?", "admin_shopee_tokopedia", "Produk luar katalog → arahkan hubungi admin Shopee/Tokopedia."),
        ("bikin gantungan kunci akrilik nama dong", "admin_shopee_tokopedia", "Produk akrilik luar katalog → arahkan hubungi admin Shopee/Tokopedia."),
        ("custom sticker vinyl tahan air bisa?", "admin_shopee_tokopedia", "Produk stiker luar katalog → arahkan hubungi admin Shopee/Tokopedia."),
        ("mau pesan mousepad XL custom gambar anime", "admin_shopee_tokopedia", "Produk mousepad luar katalog → arahkan hubungi admin Shopee/Tokopedia."),
        ("bisa bikin fidget spinner bearing besi?", "admin_shopee_tokopedia", "Produk fidget spinner luar katalog → arahkan hubungi admin Shopee/Tokopedia."),
        ("jual totebag custom sablon satuan?", "admin_shopee_tokopedia", "Produk totebag luar katalog → arahkan hubungi admin Shopee/Tokopedia."),
        ("cara langsung bayar di website ini gimana?", "admin_shopee_tokopedia", "Checkout di luar website → arahkan hubungi/pesan lewat Shopee/Tokopedia."),
        ("halo", "admin_shopee_tokopedia", "Sapaan umum tanpa konteks desain keycap."),
        ("terima kasih infonya", "admin_shopee_tokopedia", "Ucapan terima kasih tanpa permintaan desain."),
        ("ok sip makasih", "admin_shopee_tokopedia", "Konfirmasi percakapan umum."),
        ("cuaca hari ini di Jakarta hujan ga?", "admin_shopee_tokopedia", "Obrolan di luar topik."),
        ("buatin kode Python untuk sorting list", "admin_shopee_tokopedia", "Permintaan coding unrelated."),
        ("rekomendasi resep nasi goreng enak dong", "admin_shopee_tokopedia", "Obrolan di luar topik."),
        ("siapa presiden Indonesia sekarang?", "admin_shopee_tokopedia", "Pengetahuan umum unrelated."),
    ]
    for prompt, redirect, note in oos_items:
        records.append(row(prompt, "OUT_OF_SCOPE", "out_of_scope", None, note, oos_redirect=redirect))

    # =========================================================================
    # 11. CREATE_KEYCAP_DESIGN — minimal_text_only (75 sampel)
    # Prompt ultra-simpel dari user awam yang hanya menyebut nama/kata.
    # =========================================================================
    minimal_text_items = [
        ("raka", "RAKA", "Hanya satu kata nama tanpa instruksi maupun detail visual."),
        ("buatkan desain untuk kata raka", "RAKA", "Prompt sederhana meminta desain hanya dari kata RAKA."),
        ("bikinin nama dina", "DINA", "Permintaan santai hanya menyebut nama DINA."),
        ("keycap bayu", "BAYU", "Prompt sangat singkat: keycap + nama BAYU."),
        ("kata sinta dong", "SINTA", "Hanya menyebut kata SINTA tanpa warna/ukuran/casing."),
        ("bkinin kycp arif", "ARIF", "Typo chat sehari-hari hanya menyebut nama ARIF."),
        ("tulisan kiki", "KIKI", "Hanya teks KIKI tanpa atribut lain."),
        ("nama lala", "LALA", "Prompt minimal hanya nama LALA."),
        ("desain nadia", "NADIA", "Hanya kata desain dan nama NADIA."),
        ("buatin maya aja", "MAYA", "Permintaan kasual tanpa spesifikasi visual."),
        ("cetak kata tama", "TAMA", "Hanya menyebut kata TAMA."),
        ("bikin Keycap ZAKI", "ZAKI", "Hanya nama ZAKI dengan kapitalisasi campur."),
        ("keycap buat nama fira", "FIRA", "Hanya menyebut nama FIRA."),
        ("dika", "DIKA", "Satu kata nama saja."),
        ("mira", "MIRA", "Satu kata nama saja."),
        ("nino", "NINO", "Satu kata nama saja."),
        ("budi", "BUDI", "Satu kata nama saja."),
        ("sari", "SARI", "Satu kata nama saja."),
        ("yoga", "YOGA", "Satu kata nama saja."),
        ("rana", "RANA", "Satu kata nama saja."),
        ("tio", "TIO", "Satu kata nama pendek 3 huruf."),
        ("kia", "KIA", "Satu kata nama pendek 3 huruf."),
        ("nia", "NIA", "Satu kata nama pendek 3 huruf."),
        ("riri", "RIRI", "Satu kata nama berulang."),
        ("joko", "JOKO", "Satu kata nama saja."),
        ("kata love", "LOVE", "Hanya kata bahasa Inggris umum LOVE."),
        ("kata gift dong", "GIFT", "Hanya kata GIFT tanpa warna."),
        ("tulisan smile", "SMILE", "Hanya kata SMILE."),
        ("bikinin tulisan cute", "CUTE", "Hanya kata CUTE."),
        ("desain kata hope", "HOPE", "Hanya kata HOPE."),
        ("buatkan kata calm", "CALM", "Hanya kata CALM."),
        ("mau nama vina dong", "VINA", "Hanya menyebut nama VINA."),
        ("mau kata alya", "ALYA", "Hanya menyebut kata ALYA."),
        ("pengen keycap nama dani", "DANI", "Hanya menyebut nama DANI."),
        ("pengen nama reza", "REZA", "Hanya menyebut nama REZA."),
        ("tolong buatin nama tiara", "TIARA", "Hanya menyebut nama TIARA."),
        ("tolong bikin kata bima", "BIMA", "Hanya menyebut kata BIMA."),
        ("buatin dong nama caca", "CACA", "Hanya menyebut nama CACA."),
        ("bikin dong kycp rina", "RINA", "Singkatan kycp dan hanya nama RINA."),
        ("bkinin nama farah", "FARAH", "Typo bkinin hanya menyebut nama FARAH."),
        ("bikin keycp nama gita", "GITA", "Typo keycp hanya menyebut nama GITA."),
        ("keykp nama hadi", "HADI", "Typo keykp hanya menyebut nama HADI."),
        ("kycap kata ilham", "ILHAM", "Typo kycap hanya menyebut kata ILHAM."),
        ("kcap nama jihan", "JIHAN", "Typo kcap hanya menyebut nama JIHAN."),
        ("inisial a", "A", "Hanya satu huruf inisial A."),
        ("inisial r dong", "R", "Hanya satu huruf inisial R."),
        ("keycap huruf m", "M", "Hanya satu huruf inisial M."),
        ("huruf d aja", "D", "Hanya satu huruf inisial D."),
        ("bikin inisial s", "S", "Hanya satu huruf inisial S."),
        ("buatkan inisial k", "K", "Hanya satu huruf inisial K."),
        ("nama putu aja dulu", "PUTU", "Hanya menyebut nama PUTU."),
        ("pakai kata star", "STAR", "Hanya menyebut kata STAR."),
        ("pake nama ocha", "OCHA", "Bahasa santai pake nama OCHA."),
        ("pkai kata luna", "LUNA", "Typo pkai kata LUNA."),
        ("coba desain kata neo", "NEO", "Minta coba desain hanya dari kata NEO."),
        ("coba bikinin nama rafa", "RAFA", "Minta coba bikinin nama RAFA."),
        ("buat desain tulisan zara", "ZARA", "Hanya menyebut tulisan ZARA."),
        ("design nama kevin", "KEVIN", "Campuran Indo-Inggris hanya nama KEVIN."),
        ("custom nama yuki", "YUKI", "Hanya custom nama YUKI."),
        ("custom kata mars", "MARS", "Hanya custom kata MARS."),
        ("order nama salsa", "SALSA", "Hanya order nama SALSA."),
        ("psn kycp nama elsa", "ELSA", "Singkatan psn kycp nama ELSA."),
        ("mau pesen kata dodi", "DODI", "Bahasa kasual hanya nama DODI."),
        ("desain utk kata eka", "EKA", "Singkatan utk hanya kata EKA."),
        ("utk nama fajar", "FAJAR", "Hanya menyebut nama FAJAR."),
        ("buat kata lia", "LIA", "Prompt pendek buat kata lia."),
        ("kata 2026 dong", "2026", "Hanya menyebut angka 2026."),
        ("tulisan 99", "99", "Hanya menyebut angka 99."),
        ("nama nisa1", "NISA1", "Alfanumerik singkat tanpa warna/size/casing."),
        ("kode ab12", "AB12", "Alfanumerik singkat tanpa detail visual."),
        ("keycap nama putri", "PUTRI", "Hanya menyebut nama PUTRI."),
        ("kata bagus", "BAGUS", "Hanya menyebut nama BAGUS."),
        ("nama melati", "MELATI", "Hanya menyebut nama MELATI."),
        ("bikinin buat nama riska", "RISKA", "Hanya menyebut nama RISKA."),
        ("desain simpel kata ari", "ARI", "Minta simpel tapi hanya menyebut kata ARI, tanpa slot visual."),
    ]
    for prompt, text_val, note in minimal_text_items:
        records.append(row(prompt, "CREATE_KEYCAP_DESIGN", "minimal_text_only", make_draft(text_val), note))

    # =========================================================================
    # 12. CREATE_KEYCAP_DESIGN — partial_casual (45 sampel)
    # Prompt santai/low-effort dengan 1–2 petunjuk, singkatan, typo, atau vibe.
    # =========================================================================
    partial_casual_items = [
        ("raka biru aja", make_draft("RAKA", None, None, None, BIRU, None, None),
         "Sangat singkat: nama RAKA dan bodyColorHex biru."),
        ("bkinin nama lala wrna item", make_draft("LALA", None, None, None, HITAM, None, None),
         "Typo chat: bkinin/wrna/item → nama LALA, body hitam."),
        ("raka yg bulet2", make_draft("RAKA", "Rounded", None, None, None, None, "Bubbly"),
         "Bahasa santai bulet2 → Rounded & Bubbly."),
        ("nama mira warna pink pastel buat cewek", make_draft("MIRA", None, None, None, PINK_PASTEL, None, None),
         "Kata vibe 'buat cewek' diabaikan; slot eksplisit hanya text dan body pink pastel."),
        ("bima ukuran gede", make_draft("BIMA", None, "Besar", None, None, None, None),
         "Bahasa santai gede → size Besar."),
        ("keycap dika dasar hitam aja", make_draft("DIKA", None, None, HITAM, None, None, None),
         "Hanya text DIKA dan baseColorHex hitam."),
        ("dina ungu ya", make_draft("DINA", None, None, None, UNGU, None, None),
         "Sangat singkat: nama DINA dan body ungu."),
        ("sinta merah putih", make_draft("SINTA", None, None, None, MERAH, PUTIH, None),
         "Dua warna polos: pertama body merah, kedua tulisan putih."),
        ("arif yg halus dong", make_draft("ARIF", None, None, None, None, None, "Smooth"),
         "Bahasa santai halus → casingStyle Smooth."),
        ("budi kecil aja", make_draft("BUDI", None, "Kecil", None, None, None, None),
         "Hanya text BUDI dan size Kecil."),
        ("tama wrna kuning", make_draft("TAMA", None, None, None, KUNING, None, None),
         "Singkatan wrna → body kuning."),
        ("nino item putih", make_draft("NINO", None, None, None, HITAM, PUTIH, None),
         "Bahasa kasual item putih → body hitam, huruf putih."),
        ("vina ijo aja", make_draft("VINA", None, None, None, HIJAU, None, None),
         "Bahasa kasual ijo → body hijau."),
        ("caca pink fanta yg lucu", make_draft("CACA", None, None, None, PINK_FANTA, None, None),
         "Vibe lucu tidak mengarang casing/font; slot valid text + body pink fanta."),
        ("maya base putih aja", make_draft("MAYA", None, None, PUTIH, None, None, None),
         "Hanya text MAYA dan base putih."),
        ("zaki abu abu dong", make_draft("ZAKI", None, None, None, ABU, None, None),
         "Hanya text ZAKI dan body abu-abu."),
        ("yoga font mono aja", make_draft("YOGA", "Mono", None, None, None, None, None),
         "Hanya text YOGA dan font Mono."),
        ("kiki ukuran sedang", make_draft("KIKI", None, "Sedang", None, None, None, None),
         "Hanya text KIKI dan size Sedang."),
        ("bayu yg bubbly", make_draft("BAYU", None, None, None, None, None, "Bubbly"),
         "Hanya text BAYU dan casingStyle Bubbly."),
        ("rina soft pink aja", make_draft("RINA", None, None, None, PINK_PASTEL, None, None),
         "Sinonim soft pink → PINK_PASTEL."),
        ("fajar biru dasar putih", make_draft("FAJAR", None, None, PUTIH, BIRU, None, None),
         "Text, body biru, base putih."),
        ("reza hitam buat cowok", make_draft("REZA", None, None, None, HITAM, None, None),
         "Konteks buat cowok tidak mengarang slot; hanya text + body hitam."),
        ("tiara font rounded", make_draft("TIARA", "Rounded", None, None, None, None, None),
         "Hanya text TIARA dan font Rounded."),
        ("sari yg mulus", make_draft("SARI", None, None, None, None, None, "Smooth"),
         "Sinonim mulus → casingStyle Smooth."),
        ("gita pink muda ya", make_draft("GITA", None, None, None, PINK_PASTEL, None, None),
         "Sinonim pink muda → PINK_PASTEL."),
        ("hadi gede warna biru", make_draft("HADI", None, "Besar", None, BIRU, None, None),
         "Bahasa santai gede → Besar + body biru."),
        ("joko dasar abu aja", make_draft("JOKO", None, None, ABU, None, None, None),
         "Singkatan abu → base abu-abu."),
        ("alya font sans kecil", make_draft("ALYA", "Sans", "Kecil", None, None, None, None),
         "Hanya text, font Sans, dan size Kecil."),
        ("dani tulisan putih", make_draft("DANI", None, None, None, None, PUTIH, None),
         "Hanya text DANI dan textColorHex putih."),
        ("elsa ungu putih ya", make_draft("ELSA", None, None, None, UNGU, PUTIH, None),
         "Dua warna polos: body ungu, huruf putih."),
        ("putri wrna merah", make_draft("PUTRI", None, None, None, MERAH, None, None),
         "Typo wrna → body merah."),
        ("farah casing gembung", make_draft("FARAH", None, None, None, None, None, "Bubbly"),
         "Sinonim gembung → casingStyle Bubbly."),
        ("ilham medium hitam", make_draft("ILHAM", None, "Sedang", None, HITAM, None, None),
         "Campuran Inggris medium → Sedang + body hitam."),
        ("kevin small biru", make_draft("KEVIN", None, "Kecil", None, BIRU, None, None),
         "Campuran Inggris small → Kecil + body biru."),
        ("nisa large ungu", make_draft("NISA", None, "Besar", None, UNGU, None, None),
         "Campuran Inggris large → Besar + body ungu."),
        ("ocha alas hitam", make_draft("OCHA", None, None, HITAM, None, None, None),
         "Sinonim alas → baseColorHex hitam."),
        ("rafa bg kuning", make_draft("RAFA", None, None, None, KUNING, None, None),
         "Singkatan bg → bodyColorHex kuning."),
        ("salsa tinta hitam", make_draft("SALSA", None, None, None, None, HITAM, None),
         "Sinonim tinta → textColorHex hitam."),
        ("tio font serif", make_draft("TIO", "Serif", None, None, None, None, None),
         "Hanya text TIO dan font Serif."),
        ("zara pink tua aja", make_draft("ZARA", None, None, None, PINK_FANTA, None, None),
         "Sinonim pink tua → PINK_FANTA."),
        ("dodi tombol hijau", make_draft("DODI", None, None, None, HIJAU, None, None),
         "Sinonim tombol → body hijau."),
        ("eka latar putih", make_draft("EKA", None, None, None, PUTIH, None, None),
         "Sinonim latar → body putih."),
        ("lia hot pink dong", make_draft("LIA", None, None, None, PINK_FANTA, None, None),
         "Sinonim hot pink → PINK_FANTA."),
        ("nia royal blue", make_draft("NIA", None, None, None, BIRU, None, None),
         "Sinonim royal blue → BIRU."),
        ("riri violet aja", make_draft("RIRI", None, None, None, UNGU, None, None),
         "Sinonim violet → UNGU."),
    ]
    for prompt, d, note in partial_casual_items:
        records.append(row(prompt, "CREATE_KEYCAP_DESIGN", "partial_casual", d, note))

    # =========================================================================
    # 13. ASK_RECOMMENDATION — vague_recommendation (35 sampel)
    # Permintaan saran/rekomendasi sangat polos atau bingung dari user awam.
    # =========================================================================
    vague_rec_items = [
        ("berikan saya rekomendasi desain untuk chat ?", None,
         "Prompt sangat umum/awam meminta rekomendasi desain tanpa slot."),
        ("rekomendasi desain dong", None,
         "Minta rekomendasi umum tanpa teks maupun warna."),
        ("bingung mau bikin apa", None,
         "User bingung; tidak boleh mengarang nama/warna."),
        ("kasih ide desain yg bagus", None,
         "Minta ide desain umum."),
        ("terserah yg lucu aja", None,
         "Tidak menyebut teks atau warna spesifik; arahkan ke template/clarification."),
        ("buat nama raka bagusnya gimana?", make_draft("RAKA"),
         "Nama RAKA eksplisit dipertahankan, sisanya tidak dikarang."),
        ("saran desain buat kado cowok", None,
         "Minta saran desain untuk kado cowok tanpa teks/warna."),
        ("saran desain buat cewek dong", None,
         "Minta saran desain untuk cewek tanpa teks/warna."),
        ("yg bagus apa ya?", None,
         "Pertanyaan sangat polos tanpa slot."),
        ("pilihin desain yg cocok dong", None,
         "Meminta AI memilihkan desain."),
        ("rekomendasi dong", None,
         "Satu frasa sangat singkat meminta rekomendasi."),
        ("ada inspirasi desain ga?", None,
         "Minta inspirasi desain umum."),
        ("bingung pilih warna nih", None,
         "User bingung memilih warna."),
        ("bagusnya warna apa ya?", None,
         "Minta saran warna tanpa konteks."),
        ("desain apa yg lagi rame?", None,
         "Minta ide desain populer."),
        ("contoh desain dong", None,
         "Minta contoh/inspirasi desain."),
        ("kasih saran buat kado ultah", None,
         "Minta saran kado ulang tahun tanpa nama/warna."),
        ("minta rekomendasi warna pastel", None,
         "Minta rekomendasi bernuansa pastel tanpa slot katalog pasti."),
        ("buat kata dina enaknya gimana?", make_draft("DINA"),
         "Nama DINA eksplisit dipertahankan, warna/size/casing tidak dikarang."),
        ("rekomendasi desain buat nama bima", make_draft("BIMA"),
         "Nama BIMA eksplisit dipertahankan."),
        ("ide warna lucu buat nama lala", make_draft("LALA"),
         "Nama LALA eksplisit dipertahankan."),
        ("saran desain simpel aja", None,
         "Minta saran gaya simpel tanpa slot."),
        ("enaknya yg gimana ya buat pemula?", None,
         "User awam bingung memilih."),
        ("tolong pilihin yg aesthetic", None,
         "Minta saran estetik tanpa teks/warna."),
        ("apa yg cocok buat hadiah pacar?", None,
         "Minta saran hadiah pacar."),
        ("rekomendasi warna gelap dong", None,
         "Preferensi vibe gelap tanpa warna katalog eksplisit."),
        ("saran warna cerah yg bagus", None,
         "Preferensi vibe cerah tanpa warna katalog eksplisit."),
        ("mau bikin tapi bingung warnanya", None,
         "User bingung menentukan warna."),
        ("kasih 3 ide desain dong", None,
         "Meminta beberapa opsi desain."),
        ("rekomendasi desain keycap dong", None,
         "Minta rekomendasi desain keycap umum."),
        ("yang keren yg mana ya?", None,
         "Pertanyaan sangat umum tanpa slot."),
        ("desain yg manis cocok buat apa?", None,
         "Minta saran bernuansa manis."),
        ("buat nama sinta bagusnya warna apa?", make_draft("SINTA"),
         "Nama SINTA eksplisit dipertahankan."),
        ("saran template yg bagus dong", None,
         "Meminta saran template tanpa mengarang slot."),
        ("inspirasi warna buat keycap arif", make_draft("ARIF"),
         "Nama ARIF eksplisit dipertahankan."),
    ]
    for prompt, d, note in vague_rec_items:
        records.append(row(prompt, "ASK_RECOMMENDATION", "vague_recommendation", d, note))

    return records


def stratified_split(records: List[Dict[str, Any]], seed: int = SEED) -> List[Dict[str, Any]]:
    """Stratified split 70% train / 15% val / 15% test per (intent, scenario_type)."""
    rng = random.Random(seed)
    groups: Dict[Tuple[str, str], List[Dict[str, Any]]] = defaultdict(list)
    for rec in records:
        groups[(rec["intent"], rec["scenario_type"])].append(rec)

    result: List[Dict[str, Any]] = []
    for key in sorted(groups):
        bucket = list(groups[key])
        rng.shuffle(bucket)
        n = len(bucket)
        n_val = max(1, round(n * 0.15))
        n_test = max(1, round(n * 0.15))
        if n_val + n_test >= n:
            n_val = max(1, n // 4)
            n_test = max(1, n // 4)
        n_train = n - n_val - n_test

        for i, rec in enumerate(bucket):
            if i < n_train:
                rec["split"] = "train"
            elif i < n_train + n_val:
                rec["split"] = "val"
            else:
                rec["split"] = "test"
            result.append(rec)

    # Urutkan deterministik berdasarkan split lalu intent/scenario agar ID stabil
    split_order = {"train": 0, "val": 1, "test": 2}
    result.sort(key=lambda r: (split_order[r["split"]], r["intent"], r["scenario_type"], r["prompt"]))
    for idx, rec in enumerate(result, start=1):
        rec["id"] = f"KC-{idx:04d}"
    return result


def write_jsonl(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    ordered_keys = [
        "id", "prompt", "previous_draft", "intent", "scenario_type",
        "expected_draft", "expected_clarification_fields", "oos_redirect", "notes",
        "is_synthetic", "split",
    ]
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            ordered = {k: r[k] for k in ordered_keys}
            f.write(json.dumps(ordered, ensure_ascii=False) + "\n")


def write_data_dictionary(path: Path, records: List[Dict[str, Any]]) -> None:
    total = len(records)
    by_intent = Counter(r["intent"] for r in records)
    by_split = Counter(r["split"] for r in records)
    by_intent_split = Counter((r["intent"], r["split"]) for r in records)
    by_scenario_split = Counter((r["intent"], r["scenario_type"], r["split"]) for r in records)

    intent_rows = "\n".join(
        f"| `{intent}` | {by_intent_split[(intent, 'train')]} | {by_intent_split[(intent, 'val')]} | "
        f"{by_intent_split[(intent, 'test')]} | **{by_intent[intent]}** ({by_intent[intent] / total * 100:.1f}%) |"
        for intent in ["CREATE_KEYCAP_DESIGN", "UPDATE_KEYCAP_DRAFT", "ASK_RECOMMENDATION", "OUT_OF_SCOPE"]
    )

    scenario_keys = sorted({(r["intent"], r["scenario_type"]) for r in records})
    scenario_rows = "\n".join(
        f"| `{intent}` | `{sc}` | {by_scenario_split[(intent, sc, 'train')]} | "
        f"{by_scenario_split[(intent, sc, 'val')]} | {by_scenario_split[(intent, sc, 'test')]} | "
        f"**{sum(by_scenario_split[(intent, sc, s)] for s in ('train', 'val', 'test'))}** |"
        for intent, sc in scenario_keys
    )

    color_rows = "\n".join(
        f"| `{code}` | {name} | `{hex_val}` |" for code, name, hex_val in CATALOG_COLORS
    )

    content = f"""# Kamus Data (*Data Dictionary*) — Dataset Intent & Slot Puzzle Keycap

Dokumen ini mendeskripsikan struktur, aturan pelabelan, palet katalog resmi, distribusi split, keterbatasan data sintetis, serta cara memuat dataset berlabel untuk pengembangan dan evaluasi model AI Engineer **Giftery Art (`A26-CS059`)**.

> [!IMPORTANT]
> **Status Data Sintetis**: 100% baris pada dataset ini (`{total}` sampel) adalah **data sintetis** yang ditandai eksplisit dengan `"is_synthetic": true` dan **tidak mengandung PII pelanggan nyata** (tanpa nomor telepon, email, alamat, maupun identitas transaksi UMKM).

---

## 1. Berkas Dataset

| Berkas | Isi | Jumlah Sampel |
| :--- | :--- | ---: |
| `data/keycap_dataset_full.jsonl` | Seluruh sampel gabungan (dengan kolom `split`) | **{total}** |
| `data/train.jsonl` | Data latih / *prompt examples* (70% stratified) | **{by_split['train']}** ({by_split['train']/total*100:.1f}%) |
| `data/val.jsonl` | Data validasi / tuning hyperparameter (15% stratified) | **{by_split['val']}** ({by_split['val']/total*100:.1f}%) |
| `data/test.jsonl` | Data uji akhir *held-out* (15% stratified) | **{by_split['test']}** ({by_split['test']/total*100:.1f}%) |

Seluruh berkas dihasilkan secara deterministik (`SEED = {SEED}`) melalui [`scripts/build_dataset.py`](../scripts/build_dataset.py) dan divalidasi ketat dengan [`scripts/validate_dataset.py`](../scripts/validate_dataset.py).

---

## 2. Skema Record (JSONL)

Setiap baris pada file `.jsonl` adalah satu objek JSON dengan 10 field berikut:

| Field | Tipe | Deskripsi |
| :--- | :--- | :--- |
| `id` | `string` | Pengenal unik deterministik berformat `KC-XXXX` (`KC-0001` s.d. `KC-{total:04d}`). |
| `prompt` | `string` | Pesan pelanggan berbahasa Indonesia (gaya bahasa sehari-hari pengguna web, singkatan, typo ringan, campuran Indo–Inggris). Dijamin unik tanpa duplikasi lintas split. |
| `previous_draft` | `object \\| null` | Draf konfigurasi sebelumnya untuk skenario revisi multi-turn (`UPDATE_KEYCAP_DRAFT`). Bernilai `null` untuk giliran pertama / single-turn. |
| `intent` | `string` (enum) | Salah satu dari 4 label: `CREATE_KEYCAP_DESIGN`, `UPDATE_KEYCAP_DRAFT`, `ASK_RECOMMENDATION`, atau `OUT_OF_SCOPE`. |
| `scenario_type` | `string` (enum) | Sub-kategori skenario untuk keperluan *stratified split* dan analisis error per kasus (mencakup skenario awam/low-effort: `minimal_text_only`, `partial_casual`, dan `vague_recommendation`). |
| `expected_draft` | `object \\| null` | Ground truth objek `Draft` valid (field bernilai `None` / tidak disebut **dihilangkan** sesuai `_OmitNone` di `app/schemas.py`). Bernilai `null` untuk `OUT_OF_SCOPE` atau prompt tanpa spesifikasi valid. |
| `expected_clarification_fields` | `string[]` | Daftar terurut dan unik nama field yang wajib diklarifikasi karena hilang, ambigu, di luar katalog, atau melanggar batas `> 8` karakter. Selalu `[]` untuk `OUT_OF_SCOPE` dan prompt lengkap. |
| `oos_redirect` | `string \\| null` | Tujuan pengalihan khusus untuk `OUT_OF_SCOPE`: `"admin_shopee_tokopedia"` (pertanyaan harga, stok, ongkir, pembayaran, bulk, komplain, produk non-katalog, atau obrolan umum) atau `"web_other_product"` (produk/fitur GifteryArt lain di website seperti Clicker 3D/2D UV, Keychain UV, upload PNG, kode desain). Bernilai `null` untuk intent selain `OUT_OF_SCOPE`. |
| `notes` | `string` | Penjelasan singkat Bahasa Indonesia mengenai alasan pelabelan ground truth. |
| `is_synthetic` | `boolean` | Penanda eksplisit sumber data. Selalu `true` pada versi ini. |
| `split` | `string` (enum) | Penugasan split: `"train"`, `"val"`, atau `"test"`. |

### Aturan Konsistensi `expected_draft` & `expected_clarification_fields`

- Prinsip utama: **jangan mengarang nilai yang tidak disebut pelanggan**.
- `draft.text`: hanya huruf kapital `A-Z` dan/atau angka `0-9`, panjang `1–8` karakter. Jika user meminta `> 8` karakter (`over_length`), teks tersebut **tidak** boleh muncul di `expected_draft.text` maupun `expected_draft.letters`, dan `"text"` **wajib** muncul di `expected_clarification_fields`.
- `draft.letters`: hanya disertakan jika `text` valid dan minimal satu atribut per-huruf (`bodyColorHex`, `textColorHex`, `casingStyle`) diketahui; panjang array wajib sama dengan `len(text)` dan `letters[i].character == text[i]`.
- Field klarifikasi mengikuti konvensi `app/engine.py` dan `AI_ENGINEER_BRIEF.md`:
  - `"text"` — teks belum ada atau `> 8` karakter.
  - `"baseColorHex"` — warna dasar belum disebut, ambigu (mis. `"pink"` polos), atau di luar katalog.
  - `"size"` — ukuran belum disebut.
  - `"letters.bodyColorHex"` — warna badan tombol belum disebut (termasuk ketika *keduanya* warna tombol & huruf belum disebut, mengikuti `app/engine.py`), ambigu, atau di luar katalog.
  - `"letters.textColorHex"` — warna huruf belum disebut (saat warna tombol sudah diketahui), ambigu, atau di luar katalog.
  - `"letters.casingStyle"` — gaya casing belum disebut.
  - Catatan: `fontName` bersifat opsional pada pengecekan klarifikasi wajib di `app/engine.py` dan `tests/test_scenarios.py`, namun `complete` selalu mengisi seluruh 7 slot termasuk `fontName`.

---

## 3. Definisi Intent

| Intent | Definisi | `previous_draft` | `expected_draft` |
| :--- | :--- | :--- | :--- |
| `CREATE_KEYCAP_DESIGN` | Pelanggan ingin membuat desain Puzzle Keycap baru (lengkap, parsial, per-huruf, alfanumerik, ambigu, warna di luar katalog, atau `> 8` karakter). | `null` | Objek `Draft` berisi slot valid yang disebut, atau `null` bila belum ada slot valid. |
| `UPDATE_KEYCAP_DRAFT` | Pelanggan merevisi draf desain keycap yang sudah ada (multi-turn). Field yang tidak diminta diubah **wajib dipertahankan**. | Objek `Draft` valid (non-null) | Objek `Draft` hasil penggabungan; perubahan invalid (`> 8` char, warna di luar katalog, `"pink"` ambigu) tidak menimpa nilai valid sebelumnya. |
| `ASK_RECOMMENDATION` | Pelanggan meminta saran kombinasi warna, font, ukuran, casing, atau tema kado tanpa langsung menetapkan seluruh desain. | `null` | `null` atau hanya constraint yang eksplisit disebut (tidak pernah mengarang `text`). |
| `OUT_OF_SCOPE` | Permintaan di luar perancangan Puzzle Keycap pada website. **Kebijakan respons**: jika `oos_redirect = "admin_shopee_tokopedia"` (harga detail, diskon/bulk, ongkir, COD, stok, komplain, atau hal di luar keycap), jelaskan bahwa asisten ini hanya untuk draf Puzzle Keycap di web dan arahkan **hubungi admin di Shopee/Tokopedia**; jika `oos_redirect = "web_other_product"`, arahkan ke menu generator lain di website (*Fidget Clicker 3D / Clicker 2D UV / Gantungan Kunci UV*). | `null` | Selalu `null`, `expected_clarification_fields: []`. |

---

## 4. Nilai Katalog Resmi (`app/schemas.py`)

- **Panjang Teks (`maxLength`)**: `1–8` karakter (`A-Z`, `0-9`, tanpa spasi/simbol).
- **Font (`fontName`)**: `"Sans"`, `"Serif"`, `"Mono"`, `"Rounded"` *(tanpa prefix `"Giftery "`)*.
- **Gaya Casing (`casingStyle`)**: `"Smooth"`, `"Bubbly"`.
- **Ukuran (`size`)**: `"Kecil"`, `"Sedang"`, `"Besar"`.
- **Palet Warna Default (`DEFAULT_COLORS`)**:

| Kode | Nama | Hex |
| :--- | :--- | :--- |
{color_rows}

Sinonim umum yang dicakup: *pink muda / soft pink / merah muda* → `PINK_PASTEL`, *pink tua / hot pink* → `PINK_FANTA`, *royal blue* → `BIRU`, *purple / violet* → `UNGU`, *grey / gray / abu* → `ABU_ABU`, *halus / mulus* → `Smooth`, *bulat / membulat / gembung* → `Bubbly`, *small/medium/large* → `Kecil/Sedang/Besar`, *alas/housing/dasar* → `base`, *body/badan/tombol/latar/bg* → `body`, *tulisan/teks/tinta* → `text`.

---

## 5. Distribusi Dataset

### Per Intent & Split

| Intent | Train | Val | Test | Total |
| :--- | ---: | ---: | ---: | ---: |
{intent_rows}
| **TOTAL** | **{by_split['train']}** | **{by_split['val']}** | **{by_split['test']}** | **{total}** |

### Per `(intent, scenario_type)` & Split

| Intent | `scenario_type` | Train | Val | Test | Total |
| :--- | :--- | ---: | ---: | ---: | ---: |
{scenario_rows}

---

## 6. Keterbatasan & Catatan Etika Data

1. **Data Sintetis**: Pola bahasa dirancang meniru gaya bahasa sehari-hari pengguna web Indonesia (singkatan, typo ringan, campuran Indo–Inggris), namun tetap belum sepenuhnya menangkap noise dunia nyata. Saat contoh nyata tersedia dari tim Data Science (Jeremy & Arya), wajib dilakukan anonimisasi PII sebelum ditambahkan dan dievaluasi terpisah.
2. **Ukuran Dataset**: Dengan `{total}` sampel (`{by_split['test']}` sampel uji), dataset ini ideal untuk benchmark baseline (mis. TF-IDF + Logistic Regression / Linear SVM + ekstraksi slot), evaluasi *few-shot LLM*, dan uji regresi pipeline. Untuk fine-tuning Transformer penuh, disarankan augmentasi terkendali hanya pada `train.jsonl` (tanpa menyentuh `val.jsonl` / `test.jsonl`).
3. **Zero Leakage**: Pemisahan dilakukan terstratifikasi per `(intent, scenario_type)` dengan `SEED = {SEED}` serta pemeriksaan normalisasi teks agar tidak ada duplikasi antar-split.
4. **Cakupan Bahasa**: Fokus Bahasa Indonesia sehari-hari + istilah desain berbahasa Inggris; tidak mencakup bahasa daerah penuh.

---

## 7. Cara Memuat & Mengevaluasi

```python
import json
from pathlib import Path

def load_jsonl(path: str):
    with Path(path).open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]

train_data = load_jsonl("data/train.jsonl")
val_data = load_jsonl("data/val.jsonl")
test_data = load_jsonl("data/test.jsonl")

# Contoh evaluasi intent & slot pada test set
for sample in test_data[:3]:
    print(sample["id"], sample["intent"], sample["scenario_type"], sample["prompt"])
    print("  prev:", sample["previous_draft"])
    print("  gold:", sample["expected_draft"], "clar:", sample["expected_clarification_fields"])
```

- **Pemodelan & Prompt Engineering**: gunakan **hanya** `data/train.jsonl` untuk melatih model klasik atau memilih contoh *few-shot*.
- **Pemilihan Model / Threshold**: gunakan `data/val.jsonl`.
- **Laporan Akhir (Deliverable #2 & #5)**: jalankan evaluasi final satu kali pada `data/test.jsonl` dengan metrik seragam (Intent Accuracy & Macro-F1, Slot P/R/F1 & Exact Match, Clarification F1, Schema Validity %, dan Latency P50/P95).

### Reproduksi & Validasi

```powershell
# Bangun ulang seluruh dataset + Kamus Data secara deterministik
python scripts/build_dataset.py

# Jalankan validator skema, integritas aturan, dan anti-kebocoran split
python scripts/validate_dataset.py
```
"""
    path.write_text(content, encoding="utf-8")


def main() -> None:
    raw = build_raw_records()

    # Pastikan tidak ada duplikasi prompt ternormalisasi
    seen: Dict[str, str] = {}
    for rec in raw:
        key = norm_prompt(rec["prompt"])
        if key in seen:
            raise ValueError(f"Duplikat prompt terdeteksi: {rec['prompt']!r} vs {seen[key]!r}")
        seen[key] = rec["prompt"]

    records = stratified_split(raw, seed=SEED)
    train_rows = [r for r in records if r["split"] == "train"]
    val_rows = [r for r in records if r["split"] == "val"]
    test_rows = [r for r in records if r["split"] == "test"]

    write_jsonl(DATA_DIR / "keycap_dataset_full.jsonl", records)
    write_jsonl(DATA_DIR / "train.jsonl", train_rows)
    write_jsonl(DATA_DIR / "val.jsonl", val_rows)
    write_jsonl(DATA_DIR / "test.jsonl", test_rows)
    write_data_dictionary(DATA_DIR / "DATA_DICTIONARY.md", records)

    print(f"Berhasil membuat dataset: total={len(records)} "
          f"(train={len(train_rows)}, val={len(val_rows)}, test={len(test_rows)})")


if __name__ == "__main__":
    main()
