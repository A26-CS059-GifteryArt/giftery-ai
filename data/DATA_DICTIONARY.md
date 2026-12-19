# Kamus Data (*Data Dictionary*) — Dataset Intent & Slot Puzzle Keycap

Dokumen ini mendeskripsikan struktur, aturan pelabelan, palet katalog resmi, distribusi split, keterbatasan data sintetis, serta cara memuat dataset berlabel untuk pengembangan dan evaluasi model AI Engineer **Giftery Art (`A26-CS059`)**.

> [!IMPORTANT]
> **Status Data Sintetis**: 100% baris pada dataset ini (`466` sampel) adalah **data sintetis** yang ditandai eksplisit dengan `"is_synthetic": true` dan **tidak mengandung PII pelanggan nyata** (tanpa nomor telepon, email, alamat, maupun identitas transaksi UMKM).

---

## 1. Berkas Dataset

| Berkas | Isi | Jumlah Sampel |
| :--- | :--- | ---: |
| `data/keycap_dataset_full.jsonl` | Seluruh sampel gabungan (dengan kolom `split`) | **466** |
| `data/train.jsonl` | Data latih / *prompt examples* (70% stratified) | **328** (70.4%) |
| `data/val.jsonl` | Data validasi / tuning hyperparameter (15% stratified) | **69** (14.8%) |
| `data/test.jsonl` | Data uji akhir *held-out* (15% stratified) | **69** (14.8%) |

Seluruh berkas dihasilkan secara deterministik (`SEED = 42`) melalui [`scripts/build_dataset.py`](../scripts/build_dataset.py) dan divalidasi ketat dengan [`scripts/validate_dataset.py`](../scripts/validate_dataset.py).

---

## 2. Skema Record (JSONL)

Setiap baris pada file `.jsonl` adalah satu objek JSON dengan 10 field berikut:

| Field | Tipe | Deskripsi |
| :--- | :--- | :--- |
| `id` | `string` | Pengenal unik deterministik berformat `KC-XXXX` (`KC-0001` s.d. `KC-0466`). |
| `prompt` | `string` | Pesan pelanggan berbahasa Indonesia (gaya bahasa sehari-hari pengguna web, singkatan, typo ringan, campuran Indo–Inggris). Dijamin unik tanpa duplikasi lintas split. |
| `previous_draft` | `object \| null` | Draf konfigurasi sebelumnya untuk skenario revisi multi-turn (`UPDATE_KEYCAP_DRAFT`). Bernilai `null` untuk giliran pertama / single-turn. |
| `intent` | `string` (enum) | Salah satu dari 4 label: `CREATE_KEYCAP_DESIGN`, `UPDATE_KEYCAP_DRAFT`, `ASK_RECOMMENDATION`, atau `OUT_OF_SCOPE`. |
| `scenario_type` | `string` (enum) | Sub-kategori skenario untuk keperluan *stratified split* dan analisis error per kasus (mencakup skenario awam/low-effort: `minimal_text_only`, `partial_casual`, dan `vague_recommendation`). |
| `expected_draft` | `object \| null` | Ground truth objek `Draft` valid (field bernilai `None` / tidak disebut **dihilangkan** sesuai `_OmitNone` di `app/schemas.py`). Bernilai `null` untuk `OUT_OF_SCOPE` atau prompt tanpa spesifikasi valid. |
| `expected_clarification_fields` | `string[]` | Daftar terurut dan unik nama field yang wajib diklarifikasi karena hilang, ambigu, di luar katalog, atau melanggar batas `> 8` karakter. Selalu `[]` untuk `OUT_OF_SCOPE` dan prompt lengkap. |
| `oos_redirect` | `string \| null` | Tujuan pengalihan khusus untuk `OUT_OF_SCOPE`: `"admin_shopee_tokopedia"` (pertanyaan harga, stok, ongkir, pembayaran, bulk, komplain, produk non-katalog, atau obrolan umum) atau `"web_other_product"` (produk/fitur GifteryArt lain di website seperti Clicker 3D/2D UV, Keychain UV, upload PNG, kode desain). Bernilai `null` untuk intent selain `OUT_OF_SCOPE`. |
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
| `PUTIH` | Putih | `#FFFFFF` |
| `HITAM` | Hitam | `#000000` |
| `PINK_PASTEL` | Pink Pastel | `#FCC7D5` |
| `PINK_FANTA` | Pink Fanta | `#F5547C` |
| `BIRU` | Biru Royal | `#2458E9` |
| `MERAH` | Merah | `#C52C18` |
| `KUNING` | Kuning | `#F6DA5A` |
| `HIJAU` | Hijau | `#34A853` |
| `UNGU` | Ungu | `#8B5CF6` |
| `ABU_ABU` | Abu-abu | `#A6A9AA` |

Sinonim umum yang dicakup: *pink muda / soft pink / merah muda* → `PINK_PASTEL`, *pink tua / hot pink* → `PINK_FANTA`, *royal blue* → `BIRU`, *purple / violet* → `UNGU`, *grey / gray / abu* → `ABU_ABU`, *halus / mulus* → `Smooth`, *bulat / membulat / gembung* → `Bubbly`, *small/medium/large* → `Kecil/Sedang/Besar`, *alas/housing/dasar* → `base`, *body/badan/tombol/latar/bg* → `body`, *tulisan/teks/tinta* → `text`.

---

## 5. Distribusi Dataset

### Per Intent & Split

| Intent | Train | Val | Test | Total |
| :--- | ---: | ---: | ---: | ---: |
| `CREATE_KEYCAP_DESIGN` | 216 | 45 | 45 | **306** (65.7%) |
| `UPDATE_KEYCAP_DRAFT` | 34 | 7 | 7 | **48** (10.3%) |
| `ASK_RECOMMENDATION` | 43 | 9 | 9 | **61** (13.1%) |
| `OUT_OF_SCOPE` | 35 | 8 | 8 | **51** (10.9%) |
| **TOTAL** | **328** | **69** | **69** | **466** |

### Per `(intent, scenario_type)` & Split

| Intent | `scenario_type` | Train | Val | Test | Total |
| :--- | :--- | ---: | ---: | ---: | ---: |
| `ASK_RECOMMENDATION` | `recommendation` | 18 | 4 | 4 | **26** |
| `ASK_RECOMMENDATION` | `vague_recommendation` | 25 | 5 | 5 | **35** |
| `CREATE_KEYCAP_DESIGN` | `alphanumeric` | 16 | 3 | 3 | **22** |
| `CREATE_KEYCAP_DESIGN` | `ambiguous` | 16 | 3 | 3 | **22** |
| `CREATE_KEYCAP_DESIGN` | `complete` | 24 | 5 | 5 | **34** |
| `CREATE_KEYCAP_DESIGN` | `minimal_text_only` | 53 | 11 | 11 | **75** |
| `CREATE_KEYCAP_DESIGN` | `out_of_catalog_color` | 14 | 3 | 3 | **20** |
| `CREATE_KEYCAP_DESIGN` | `over_length` | 14 | 3 | 3 | **20** |
| `CREATE_KEYCAP_DESIGN` | `partial` | 30 | 6 | 6 | **42** |
| `CREATE_KEYCAP_DESIGN` | `partial_casual` | 31 | 7 | 7 | **45** |
| `CREATE_KEYCAP_DESIGN` | `per_letter_color` | 18 | 4 | 4 | **26** |
| `OUT_OF_SCOPE` | `out_of_scope` | 35 | 8 | 8 | **51** |
| `UPDATE_KEYCAP_DRAFT` | `multi_turn_update` | 34 | 7 | 7 | **48** |

---

## 6. Keterbatasan & Catatan Etika Data

1. **Data Sintetis**: Pola bahasa dirancang meniru gaya bahasa sehari-hari pengguna web Indonesia (singkatan, typo ringan, campuran Indo–Inggris), namun tetap belum sepenuhnya menangkap noise dunia nyata. Saat contoh nyata tersedia dari tim Data Science (Jeremy & Arya), wajib dilakukan anonimisasi PII sebelum ditambahkan dan dievaluasi terpisah.
2. **Ukuran Dataset**: Dengan `466` sampel (`69` sampel uji), dataset ini ideal untuk benchmark baseline (mis. TF-IDF + Logistic Regression / Linear SVM + ekstraksi slot), evaluasi *few-shot LLM*, dan uji regresi pipeline. Untuk fine-tuning Transformer penuh, disarankan augmentasi terkendali hanya pada `train.jsonl` (tanpa menyentuh `val.jsonl` / `test.jsonl`).
3. **Zero Leakage**: Pemisahan dilakukan terstratifikasi per `(intent, scenario_type)` dengan `SEED = 42` serta pemeriksaan normalisasi teks agar tidak ada duplikasi antar-split.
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
