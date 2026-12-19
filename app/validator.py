"""Aturan konfigurasi Puzzle Keycap. Dipakai sebagai jaring pengaman untuk semua keluaran."""
import re
from typing import List, Optional

from .schemas import Constraints, Draft, DraftLetter

_TEXT_RE = re.compile(r"[A-Z0-9]+")
_HEX_RE = re.compile(r"#[0-9A-Fa-f]{6}")


def _palette(constraints: Constraints) -> set:
    return {color.hex.upper() for color in constraints.colors}


def _hex_ok(value: Optional[str], constraints: Constraints) -> bool:
    return bool(value) and _HEX_RE.fullmatch(value) is not None and value.upper() in _palette(constraints)


def _text_ok(text: Optional[str], constraints: Constraints) -> bool:
    return bool(text) and _TEXT_RE.fullmatch(text) is not None and len(text) <= constraints.maxLength


def find_problems(draft: Optional[Draft], constraints: Constraints) -> List[str]:
    """Daftar pelanggaran aturan. List kosong berarti draft valid."""
    if draft is None:
        return []
    problems: List[str] = []
    if draft.text is not None and not _text_ok(draft.text, constraints):
        problems.append(f"text harus 1-{constraints.maxLength} karakter A-Z/0-9")
    if draft.fontName is not None and draft.fontName not in constraints.fonts:
        problems.append("fontName di luar katalog")
    if draft.size is not None and draft.size not in constraints.sizes:
        problems.append("size di luar katalog")
    if draft.baseColorHex is not None and not _hex_ok(draft.baseColorHex, constraints):
        problems.append("baseColorHex bukan warna katalog")
    if draft.letters is not None:
        if not draft.text:
            problems.append("letters tidak boleh ada tanpa text")
        elif len(draft.letters) != len(draft.text):
            problems.append("jumlah letters harus sama dengan panjang text")
        else:
            for i, letter in enumerate(draft.letters):
                if letter.character != draft.text[i]:
                    problems.append(f"letters[{i}].character harus sama dengan text[{i}]")
                for name in ("textColorHex", "bodyColorHex"):
                    value = getattr(letter, name)
                    if value is not None and not _hex_ok(value, constraints):
                        problems.append(f"letters[{i}].{name} bukan warna katalog")
                if letter.casingStyle is not None and letter.casingStyle not in constraints.casingStyles:
                    problems.append(f"letters[{i}].casingStyle di luar katalog")
    return problems


def sanitize(draft: Optional[Draft], constraints: Constraints) -> Optional[Draft]:
    """Buang nilai yang melanggar aturan. Mengembalikan None bila draft menjadi kosong."""
    if draft is None:
        return None
    text = draft.text if _text_ok(draft.text, constraints) else None
    letters = None
    if text and draft.letters is not None and len(draft.letters) == len(text):
        letters = []
        for i, letter in enumerate(draft.letters):
            letters.append(DraftLetter(
                character=text[i],
                textColorHex=letter.textColorHex.upper() if _hex_ok(letter.textColorHex, constraints) else None,
                bodyColorHex=letter.bodyColorHex.upper() if _hex_ok(letter.bodyColorHex, constraints) else None,
                casingStyle=letter.casingStyle if letter.casingStyle in constraints.casingStyles else None,
            ))
    clean = Draft(
        text=text,
        fontName=draft.fontName if draft.fontName in constraints.fonts else None,
        size=draft.size if draft.size in constraints.sizes else None,
        baseColorHex=draft.baseColorHex.upper() if _hex_ok(draft.baseColorHex, constraints) else None,
        letters=letters,
    )
    return None if clean == Draft() else clean