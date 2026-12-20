"""7 skenario uji wajib dari AI_ENGINEER_BRIEF.md bagian 5 (skenario 7 diuji di sisi backend)."""
import time

from app.schemas import Constraints, Draft
from app.validator import find_problems

BIRU, PUTIH, HITAM = "#2458E9", "#FFFFFF", "#000000"
PINK_PASTEL, UNGU, MERAH = "#FCC7D5", "#8B5CF6", "#C52C18"


def ask(client, prompt, previous=None, constraints=None):
    body = {"prompt": prompt, "previousDraft": previous}
    if constraints is not None:
        body["constraints"] = constraints
    response = client.post("/keycap/draft", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def fields(result):
    return [item["field"] for item in result["clarifications"]]


# --- Skenario 1 ---
def test_1_prompt_lengkap(client):
    result = ask(client, "Buatkan keycap nama ADAM warna biru putih, font rounded, ukuran sedang, "
                         "casing bubbly, dasar putih")
    draft = result["draft"]
    assert result["intent"] == "CREATE_KEYCAP_DESIGN"
    assert (draft["text"], draft["fontName"], draft["size"], draft["baseColorHex"]) == \
        ("ADAM", "Rounded", "Sedang", PUTIH)
    assert [letter["character"] for letter in draft["letters"]] == list("ADAM")
    for letter in draft["letters"]:
        assert letter["bodyColorHex"] == BIRU
        assert letter["textColorHex"] == PUTIH
        assert letter["casingStyle"] == "Bubbly"
    assert result["clarifications"] == []


# --- Skenario 2 ---
def test_2_warna_berbeda_per_huruf(client):
    result = ask(client, "Nama GIFT, huruf G dan I warna pink pastel, F dan T warna ungu, tulisan putih, base hitam")
    draft = result["draft"]
    assert draft["text"] == "GIFT"
    assert [letter["bodyColorHex"] for letter in draft["letters"]] == [PINK_PASTEL, PINK_PASTEL, UNGU, UNGU]
    assert all(letter["textColorHex"] == PUTIH for letter in draft["letters"])
    assert draft["baseColorHex"] == HITAM


# --- Skenario 3 ---
def test_3_prompt_ambigu_tidak_mengarang(client):
    result = ask(client, "Buatkan keycap buat kado pacar")
    assert result["draft"] is None
    assert {"text", "size", "baseColorHex", "letters.bodyColorHex", "letters.casingStyle"} <= set(fields(result))
    text_question = next(i["question"] for i in result["clarifications"] if i["field"] == "text")
    assert "8" in text_question


# --- Skenario 4 ---
def test_4_melebihi_8_karakter(client):
    result = ask(client, "Buatkan keycap nama ALEXANDER warna merah")
    assert ((result["draft"] or {}).get("text")) != "ALEXANDER"
    assert "text" in fields(result)
    assert "ALEXANDER" not in str(result["draft"])


# --- Skenario 5 ---
def test_5_revisi_multi_turn(client):
    previous = {
        "text": "ADAM", "fontName": "Rounded", "size": "Sedang", "baseColorHex": PUTIH,
        "letters": [{"character": c, "textColorHex": PUTIH, "bodyColorHex": BIRU, "casingStyle": "Bubbly"}
                    for c in "ADAM"],
    }
    result = ask(client, "ganti warna dasar jadi hitam, casingnya halus aja", previous=previous)
    draft = result["draft"]
    assert result["intent"] == "UPDATE_KEYCAP_DRAFT"
    assert (draft["text"], draft["fontName"], draft["size"]) == ("ADAM", "Rounded", "Sedang")
    assert draft["baseColorHex"] == HITAM
    for letter in draft["letters"]:
        assert letter["casingStyle"] == "Smooth"
        assert letter["bodyColorHex"] == BIRU and letter["textColorHex"] == PUTIH


# --- Skenario 6 ---
def test_6_di_luar_cakupan(client):
    result = ask(client, "Buatkan fidget clicker gambar kucing")
    assert result["intent"] == "OUT_OF_SCOPE"
    assert result["draft"] is None
    assert "Puzzle Keycap" in result["summary"] and "Fidget Clicker" in result["summary"]


# --- Skenario 7: timeout/layanan mati adalah perilaku backend. Di sisi AI kita jaga batas waktu. ---
def test_7_respons_jauh_di_bawah_batas_8_detik(client):
    start = time.perf_counter()
    ask(client, "Buatkan keycap nama ADAM warna biru putih gaya membulat")
    assert (time.perf_counter() - start) * 1000 < 8000


# --- Kontrak umum ---
def test_bentuk_response_sesuai_kontrak(client):
    result = ask(client, "Buatkan keycap nama ADAM warna biru putih gaya membulat")
    assert set(result) == {"intent", "modelName", "confidence", "summary", "draft", "clarifications"}
    assert 0.0 <= result["confidence"] <= 1.0
    draft = result["draft"]
    assert (draft["fontName"], draft["letters"][0]["casingStyle"]) == ("Rounded", "Bubbly")
    # Field yang tidak disebut pelanggan tidak boleh dikarang.
    assert "size" not in draft and "baseColorHex" not in draft
    assert {"size", "baseColorHex"} <= set(fields(result))


def test_nama_huruf_kecil_dan_hanya_warna_yang_disebut(client):
    result = ask(client, "keycap nama adam warna hijau")
    draft = result["draft"]
    assert draft["text"] == "ADAM"
    assert all(letter["bodyColorHex"] == "#34A853" and "textColorHex" not in letter for letter in draft["letters"])
    assert "letters.textColorHex" in fields(result)


def test_warna_di_luar_katalog_tidak_dikarang(client):
    constraints = {"colors": [{"code": "PUTIH", "name": "Putih", "hex": "#FFFFFF"}]}
    result = ask(client, "keycap nama GIFT warna ungu", constraints=constraints)
    assert UNGU not in str(result["draft"])
    assert any("tidak tersedia" in item["question"] for item in result["clarifications"])


def test_pink_tanpa_keterangan_ditanyakan(client):
    result = ask(client, "keycap nama LOVE warna pink")
    assert PINK_PASTEL not in str(result["draft"]) and "#F5547C" not in str(result["draft"])
    assert any("Pink Pastel" in item["question"] for item in result["clarifications"])


def test_semua_keluaran_lolos_validasi_skema(client):
    prompts = [
        "Buatkan keycap nama ADAM warna biru putih, font rounded, ukuran sedang, casing bubbly, dasar putih",
        "Nama GIFT, huruf G dan I warna pink pastel, F dan T warna ungu, tulisan putih, base hitam",
        "Buatkan keycap buat kado pacar", "Buatkan keycap nama ALEXANDER warna merah",
        "Buatkan fidget clicker gambar kucing", "halo", "keycap nama X1 warna abu abu besar mono",
    ]
    for prompt in prompts:
        result = ask(client, prompt)
        draft = Draft(**result["draft"]) if result["draft"] else None
        assert find_problems(draft, Constraints()) == [], prompt


# --- Autentikasi ---
def test_bearer_token_wajib_bila_dikonfigurasi(monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import app

    monkeypatch.setenv("AI_KEYCAP_API_KEY", "rahasia-uji")
    monkeypatch.setenv("AI_MODEL_PROVIDER", "rules")
    client = TestClient(app)
    body = {"prompt": "keycap nama ADAM"}
    assert client.post("/keycap/draft", json=body).status_code == 401
    assert client.post("/keycap/draft", json=body, headers={"Authorization": "Bearer salah"}).status_code == 401
    assert client.post("/keycap/draft", json=body, headers={"Authorization": "Bearer rahasia-uji"}).status_code == 200
    assert client.get("/health").json() == {"status": "ok", "model": "rules-baseline-v0"}


def test_health(client):
    assert client.get("/health").status_code == 200


def test_prompt_kosong_ditolak(client):
    assert client.post("/keycap/draft", json={"prompt": "   "}).status_code == 422


# --- Dynamic constraints.templates & Show & Ask ---
SAMPLE_TEMPLATES = [
    {"id": "hi-biru", "title": "HI biru", "tone": "blue", "tags": ["simpel", "biru", "cowok"]},
    {"id": "you-pastel", "title": "YOU pastel", "tone": "lavender", "tags": ["pastel", "lucu", "cewek"]},
    {"id": "nana-mint", "title": "NANA mint", "tone": "mint", "tags": ["mint", "segar", "lembut"]},
    {"id": "love-peach", "title": "LOVE peach", "tone": "peach", "tags": ["peach", "manis", "kado"]},
]


def test_rekomendasi_dengan_templates(client):
    result = ask(
        client,
        "berikan saya rekomendasi desain untuk chat ?",
        constraints={"templates": SAMPLE_TEMPLATES},
    )
    assert result["intent"] == "ASK_RECOMMENDATION"
    assert result["draft"] is None
    assert "HI biru" in result["summary"]
    assert "YOU pastel" in result["summary"]


def test_prompt_minimal_nama_dengan_templates_tidak_mengarang_warna(client):
    result = ask(
        client,
        "buatkan desain untuk kata raka",
        constraints={"templates": SAMPLE_TEMPLATES},
    )
    assert result["intent"] == "CREATE_KEYCAP_DESIGN"
    draft = result["draft"]
    assert draft["text"] == "RAKA"
    assert "size" not in draft and "baseColorHex" not in draft and "fontName" not in draft
    for letter in draft.get("letters", []):
        assert "bodyColorHex" not in letter and "textColorHex" not in letter and "casingStyle" not in letter
    assert "Inspirasi template" in result["summary"]
    assert "HI biru" in result["summary"]
    assert {"size", "baseColorHex", "letters.bodyColorHex", "letters.casingStyle"} <= set(fields(result))


def test_pencocokan_vibe_pastel_memprioritaskan_template_pastel(client):
    result = ask(
        client,
        "rekomendasi desain tema pastel dong",
        constraints={"templates": SAMPLE_TEMPLATES},
    )
    assert result["intent"] == "ASK_RECOMMENDATION"
    assert result["draft"] is None
    idx_pastel = result["summary"].index("YOU pastel")
    idx_biru = result["summary"].index("HI biru")
    assert idx_pastel < idx_biru


def test_tanpa_templates_tetap_kompatibel(client):
    result = ask(client, "buatkan desain untuk kata raka")
    assert result["intent"] == "CREATE_KEYCAP_DESIGN"
    draft = result["draft"]
    assert draft["text"] == "RAKA"
    assert "size" not in draft and "baseColorHex" not in draft and "fontName" not in draft
    assert "Inspirasi template" not in result["summary"]


def test_noise_p_dianggap_out_of_scope(client):
    result = ask(client, "p")
    assert result["intent"] == "OUT_OF_SCOPE"
    assert result["draft"] is None


def test_bare_name_raka(client):
    result = ask(client, "raka")
    assert result["intent"] == "CREATE_KEYCAP_DESIGN"
    assert result["draft"]["text"] == "RAKA"


def test_multiturn_ganti_hurufnya_jadi_dina(client):
    result = ask(
        client,
        "ganti hurufnya jadi DINA aja, yang lain tetep, terus tambahin casing bubbly",
        previous={"text": "RAKA", "size": "Sedang", "baseColorHex": "#FFFFFF"},
    )
    assert result["intent"] == "UPDATE_KEYCAP_DRAFT"
    draft = result["draft"]
    assert draft["text"] == "DINA"
    assert draft["size"] == "Sedang"
    assert draft["baseColorHex"] == "#FFFFFF"
    assert all(letter["casingStyle"] == "Bubbly" for letter in draft["letters"])


def test_nama_lengkap_tidak_dipotong_diam_diam(client):
    result = ask(client, "nama MUHAMMAD RIZKI PRATAMA")
    assert result["draft"] is None or result["draft"].get("text") != "MUHAMMAD"
    assert "text" in fields(result)


def test_emoji_mixed_nama_raka(client):
    result = ask(client, "tulisan ❤️RAKA🔥 dong warna biru")
    assert result["draft"]["text"] == "RAKA"
    assert all(letter["bodyColorHex"] == "#2458E9" for letter in result["draft"]["letters"])


def test_angka_2026(client):
    result = ask(client, "buatkan angka 2026 warna biru putih")
    assert result["draft"]["text"] == "2026"
    assert all(letter["bodyColorHex"] == "#2458E9" for letter in result["draft"]["letters"])
    assert all(letter["textColorHex"] == "#FFFFFF" for letter in result["draft"]["letters"])