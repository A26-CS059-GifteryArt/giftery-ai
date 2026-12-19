from app.schemas import Constraints, Draft, DraftLetter
from app.validator import find_problems, sanitize

C = Constraints()


def test_teks_9_karakter_ditolak():
    assert find_problems(Draft(text="ABCDEFGHI"), C)


def test_warna_di_luar_katalog_ditolak():
    assert find_problems(Draft(baseColorHex="#123456"), C)


def test_letters_harus_cocok_dengan_text():
    assert find_problems(Draft(text="AB", letters=[DraftLetter(character="A"), DraftLetter(character="X")]), C)


def test_sanitize_membuang_teks_dan_letters_yang_tidak_valid():
    dirty = Draft(text="ALEXANDER", letters=[DraftLetter(character="A")], fontName="Comic", baseColorHex="#FFFFFF")
    clean = sanitize(dirty, C)
    assert clean.text is None and clean.letters is None and clean.fontName is None
    assert clean.baseColorHex == "#FFFFFF"
    assert find_problems(clean, C) == []


def test_sanitize_draft_kosong_menjadi_none():
    assert sanitize(Draft(text="TOOLONGTEXT"), C) is None