# Panduan & Draf Pekerjaan AI Engineer — Giftery Art (`A26-CS059`)

Dokumen ini berisi spesifikasi teknis, pembagian deliverable, kontrak REST API, standar evaluasi model, dan skenario uji wajib untuk bagian **AI Engineer (AE)** pada Capstone Project **Giftery Art** (`A26-CS059`).

---

## Daftar Isi

- [1. Konteks & Ruang Lingkup Pekerjaan](#1-konteks--ruang-lingkup-pekerjaan)
- [2. Target Hasil Kerja (Deliverables)](#2-target-hasil-kerja-deliverables)
- [3. Kontrak REST API (Backend → Layanan AI)](#3-kontrak-rest-api-backend--layanan-ai)
- [4. Panduan Pemodelan & Evaluasi](#4-panduan-pemodelan--evaluasi)
- [5. Skenario Uji Wajib (Checklist Integrasi)](#5-skenario-uji-wajib-checklist-integrasi)
- [6. Alur Koordinasi & Hand-off Lintas Tim](#6-alur-koordinasi--hand-off-lintas-tim)
- [7. Panduan Uji Coba End-to-End untuk Tim AI](#7-panduan-uji-coba-end-to-end-untuk-tim-ai)

---

## 1. Konteks & Ruang Lingkup Pekerjaan

- **PIC Utama**: Diven Rahmat (`AE206B6Y0475`) — AI Engineer
- **Kategori yang Ditangani**: **Khusus `PUZZLE_KEYCAP`** (bukan `CLICKER_3D`, `CLICKER_2D_UV`, maupun `KEYCHAIN_UV`).
- **Tujuan Produk**: Membantu pelanggan menerjemahkan permintaan teks bebas (bahasa sehari-hari) menjadi **draf konfigurasi Puzzle Keycap**, disertai ringkasan (*summary*) dan pertanyaan klarifikasi (*clarifications*) apabila masih ada rincian yang ambigu atau melanggar aturan produksi.
- **Prinsip Keamanan Alur**:
  - Draf dari AI **tidak pernah** langsung disimpan sebagai desain final (`APPROVED_FINAL`).
  - Pelanggan selalu melihat ringkasan + klarifikasi di drawer **Asisten AI Keycap**, menekan **"Terapkan ke Editor"**, meninjau model 3D, melengkapi opsi yang kurang, lalu menekan **"Setujui Desain"** secara eksplisit.
  - Layanan AI harus mendukung revisi **multi-turn** melalui field `previousDraft`.

### Status Integrasi Sistem Saat Ini

| Komponen | Status Saat Ini | Lokasi Kode |
| :--- | :--- | :--- |
| **Frontend Drawer & Apply Draft** | Sudah siap memanggil `POST /api/v1/ai/keycap-draft`, mengirim `previousDraft` dan `templates[]` (`constraints.templates[]`) dengan hex warna yang sinkron katalog aktif, menampilkan `summary` & `clarifications[]`, menerapkan `draft` ke editor 3D, dan memiliki fallback ke mode manual. | [`frontend/components/fidget/keycap-assistant.tsx`](../frontend/components/fidget/keycap-assistant.tsx), [`frontend/lib/design-templates.mjs`](../frontend/lib/design-templates.mjs), [`frontend/components/puzzle-maker.tsx`](../frontend/components/puzzle-maker.tsx) |
| **Schema & Log Database** | Model `AiDraftLog` dan relasi `aiDraftLogId` pada `Design` (termasuk pengecekan `usedFallback`) sudah tersedia di Prisma PostgreSQL. | [`backend/prisma/schema.prisma`](../backend/prisma/schema.prisma) |
| **Proxy Endpoint Backend** | Sudah terpasang di `POST /api/v1/ai/keycap-draft` (meneruskan `prompt`, `previousDraft`, `colors` aktif dari DB, dan `constraints.templates[]` ke `AI_KEYCAP_API_URL/keycap/draft` dengan timeout `AI_REQUEST_TIMEOUT_MS`, logging `AiDraftLog`, dan fallback manual otomatis). | [`backend/src/services/ai-keycap.service.ts`](../backend/src/services/ai-keycap.service.ts), [`backend/src/routes/public.routes.ts`](../backend/src/routes/public.routes.ts) |

---

## 2. Target Hasil Kerja (Deliverables)

Mengacu pada `PLAN.md`, berikut daftar deliverable wajib dari tim AI Engineer:

| No. | Deliverable | Kriteria Selesai (Definition of Done) |
| :---: | :--- | :--- |
| 1 | **Dataset Berlabel Intent & Slot Keycap** | Dataset bersih berisi pasangan prompt pelanggan → `intent` + slot terstruktur keycap + label klarifikasi. Data sintetis ditandai eksplisit; jika memakai contoh chat/aset UMKM, identitas pelanggan disamarkan (koordinasi dengan tim DS: Jeremy & Arya). |
| 2 | **Perbandingan ≥ 2 Model / Konfigurasi** | Minimal dua model atau konfigurasi berbeda dilatih dan dievaluasi dengan **metrik yang sama pada data uji terpisah (*held-out test set*)**. |
| 3 | **Modul Generatif Ringkasan & Klarifikasi** | Menghasilkan `summary` dan `clarifications[]` berbahasa Indonesia yang natural, akurat terhadap slot yang dikenali, dan **tidak mengarang** nilai jika pelanggan belum menyebutkannya. |
| 4 | **REST API Layanan AI (Ter-deploy HTTPS)** | Menyediakan endpoint `GET /health` dan `POST /keycap/draft` yang stabil, mendukung Bearer token (`AI_KEYCAP_API_KEY`), dan merespons di bawah batas timeout backend (`< 8000 ms`). |
| 5 | **`README.md` Model & Laporan Evaluasi** | Menjelaskan arsitektur pipeline AI, sumber & pemisahan dataset, tabel perbandingan metrik ≥ 2 model/konfigurasi, analisis error, keterbatasan model, serta cara menjalankan di lokal & deploy. |

---

## 3. Kontrak REST API (Backend → Layanan AI)

Backend Express akan meneruskan permintaan pelanggan ke layanan AI melalui base URL `AI_KEYCAP_API_URL` dengan header autentikasi opsional dan batas waktu ketat.

### Konfigurasi Koneksi

- **Base URL**: diatur via env backend `AI_KEYCAP_API_URL` (wajib **HTTPS** di production).
- **Autentikasi**: header `Authorization: Bearer <AI_KEYCAP_API_KEY>` (disarankan aktif agar endpoint tidak terbuka ke publik).
- **Batas Waktu (Timeout)**: **maksimal `8000 ms`** (`AI_REQUEST_TIMEOUT_MS` di backend).
  - Target latency operasional disarankan **P95 `< 3000–4000 ms`**.
  - Jika timeout, koneksi gagal, atau status HTTP `>= 500`, backend otomatis mencatat `usedFallback = true` di `AiDraftLog` dan mengembalikan status fallback agar pelanggan dapat mengisi form secara manual tanpa memblokir pesanan.

### Endpoint 1: `GET /health`

Digunakan untuk verifikasi kesiapan layanan dan model yang aktif.

**Response `200 OK`:**
```json
{
  "status": "ok",
  "model": "keycap-ner-v2"
}
```

### Endpoint 2: `POST /keycap/draft`

#### Request Body (JSON)

Backend mengirimkan teks prompt pelanggan, konteks draf sebelumnya (`previousDraft`), serta batasan katalog aktif saat ini dari database:

```json
{
  "prompt": "Buatkan keycap nama ADAM warna biru putih gaya membulat",
  "previousDraft": null,
  "constraints": {
    "maxLength": 8,
    "allowedCharacters": "A-Z, 0-9",
    "fonts": ["Sans", "Serif", "Mono", "Rounded"],
    "casingStyles": ["Smooth", "Bubbly"],
    "sizes": ["Kecil", "Sedang", "Besar"],
    "colors": [
      { "code": "PUTIH", "name": "Putih", "hex": "#FFFFFF" },
      { "code": "HITAM", "name": "Hitam", "hex": "#000000" },
      { "code": "PINK_PASTEL", "name": "Pink Pastel", "hex": "#FCC7D5" },
      { "code": "PINK_FANTA", "name": "Pink Fanta", "hex": "#F5547C" },
      { "code": "BIRU", "name": "Biru Royal", "hex": "#2458E9" },
      { "code": "MERAH", "name": "Merah", "hex": "#C52C18" },
      { "code": "KUNING", "name": "Kuning", "hex": "#F6DA5A" },
      { "code": "HIJAU", "name": "Hijau", "hex": "#34A853" },
      { "code": "UNGU", "name": "Ungu", "hex": "#8B5CF6" },
      { "code": "ABU_ABU", "name": "Abu-abu", "hex": "#A6A9AA" }
    ],
    "templates": [
      {
        "id": "you-pastel",
        "title": "YOU pastel",
        "tone": "lavender",
        "tags": ["lavender", "you", "pastel"],
        "baseColorHex": "#FFFFFF",
        "capColors": ["#FCC7D5", "#8B5CF6", "#2458E9"],
        "casingStyle": "Smooth",
        "size": "Kecil"
      }
    ]
  }
}
```

> `constraints.templates[]` bersifat opsional (*Dynamic Context Injection*) dan dikirim otomatis oleh Frontend melalui proxy Backend agar AI dapat merekomendasikan template yang selalu sinkron tanpa pelatihan ulang.

#### Response Body `200 OK` (JSON)

Struktur response harus kompatibel langsung dengan `KeycapDraftResult` di [`frontend/lib/api/types.ts`](./frontend/lib/api/types.ts) dan `applyDraft()` di [`frontend/components/puzzle-maker.tsx`](./frontend/components/puzzle-maker.tsx):

```json
{
  "intent": "CREATE_KEYCAP_DESIGN",
  "modelName": "keycap-ner-v2+gpt-4o-mini",
  "confidence": 0.91,
  "summary": "Draf Puzzle Keycap 4 huruf \"ADAM\" dengan huruf putih, latar biru royal, dan casing membulat (Bubbly). Ukuran dan warna dasar belum ditentukan.",
  "draft": {
    "text": "ADAM",
    "fontName": "Rounded",
    "size": "Sedang",
    "baseColorHex": "#FFFFFF",
    "letters": [
      { "character": "A", "textColorHex": "#FFFFFF", "bodyColorHex": "#2458E9", "casingStyle": "Bubbly" },
      { "character": "D", "textColorHex": "#FFFFFF", "bodyColorHex": "#2458E9", "casingStyle": "Bubbly" },
      { "character": "A", "textColorHex": "#FFFFFF", "bodyColorHex": "#2458E9", "casingStyle": "Bubbly" },
      { "character": "M", "textColorHex": "#FFFFFF", "bodyColorHex": "#2458E9", "casingStyle": "Bubbly" }
    ]
  },
  "clarifications": [
    { "field": "size", "question": "Ukuran tombol apa yang diinginkan: Kecil, Sedang, atau Besar?" },
    { "field": "baseColorHex", "question": "Warna dasar (base) apa yang ingin dipakai?" }
  ]
}
```

#### Aturan Wajib Output Field

| Field | Aturan Validasi & Mapping |
| :--- | :--- |
| `intent` | Gunakan nilai konsisten, mis. `"CREATE_KEYCAP_DESIGN"`, `"UPDATE_KEYCAP_DRAFT"`, `"ASK_RECOMMENDATION"`, atau `"OUT_OF_SCOPE"`. |
| `modelName` | String pengenal model/konfigurasi aktif (disimpan backend ke `AiDraftLog.modelName`). |
| `confidence` | Angka `0.0` s.d. `1.0`. |
| `summary` | Ringkasan Bahasa Indonesia tentang apa yang sudah dikenali dan apa yang belum ditentukan. |
| `draft` | Objek draf, atau `null` jika prompt sama sekali tidak memiliki spesifikasi keycap (mis. `OUT_OF_SCOPE` atau terlalu umum tanpa teks). |
| `draft.text` | Huruf kapital `A-Z` dan/atau angka `0-9`, panjang **`1–8` karakter** (tanpa spasi/simbol). Jika permintaan user `> 8` huruf, **jangan** keluarkan teks 9+ huruf; biarkan `text` kosong/tidak diubah dan masukkan pesan batas 8 karakter ke `clarifications`. |
| `draft.fontName` | **Harus persis** salah satu dari `"Sans"`, `"Serif"`, `"Mono"`, `"Rounded"` *(tanpa prefix `"Giftery "` — frontend yang menambahkan prefix saat mapping)*. Abaikan jika tidak disebut. |
| `draft.size` | **Harus persis** salah satu dari `"Kecil"`, `"Sedang"`, `"Besar"`. Abaikan jika tidak disebut. |
| `draft.baseColorHex` | Format hex 6 digit `#RRGGBB`. Prioritaskan mapping dari `constraints.colors` (mis. "biru" → `#2458E9`, "pink muda" → `#FCC7D5`, "pink tua/fanta" → `#F5547C`, "putih" → `#FFFFFF`). |
| `draft.letters` | Array sepanjang `draft.text.length`; indeks ke-`i` wajib memiliki `character === draft.text[i]`. Tiap item dapat memuat `textColorHex` (`#RRGGBB`), `bodyColorHex` (`#RRGGBB`), dan `casingStyle` (**harus persis** `"Smooth"` atau `"Bubbly"`). |
| `clarifications` | Array `{ field, question }`; boleh `[]` jika semua detail utama lengkap. Tetap kembalikan field `draft` yang sudah diketahui meski ada `clarifications` agar pelanggan bisa menekan **"Terapkan ke Editor"** lalu melengkapi sisanya. |
| **Multi-turn (`previousDraft`)** | Jika `previousDraft` tidak `null` dan prompt berisi revisi (mis. *"ganti warna dasar jadi hitam"*), gabungkan perubahan dengan `previousDraft` tanpa menghapus field lama yang tidak diubah. |
| **Dynamic Context (`constraints.templates[]`)** | Array opsional `{ id, title, tone?, tags[], baseColorHex?, capColors[], casingStyle?, size? }` dengan hex warna sinkron katalog aktif. Dipakai untuk rekomendasi template di `summary` tanpa retrain dan tanpa mengarang nilai `draft`. |

---

## 4. Panduan Pemodelan & Evaluasi

Agar memenuhi indikator keberhasilan pada `PLAN.md`:

### 1. Pemisahan Dataset (*Strict Split*)
- Bagi dataset berlabel menjadi **Train / Validation / Test** (mis. 70% / 15% / 15%) dengan **stratified split** berdasarkan `intent` dan tingkat kelengkapan slot (lengkap, parsial, ambigu, melanggar batas, multi-turn, out-of-scope).
- Pastikan tidak ada duplikasi atau kebocoran contoh dari `test` ke `train`/`prompt examples`.

### 2. Perbandingan ≥ 2 Model / Konfigurasi
Evaluasi minimal dua pendekatan berbeda pada **test set yang sama**, misalnya:
- **Kandidat A (Baseline Terstruktur / Ringan)**: klasifikasi intent klasik (`TF-IDF + Logistic Regression / Linear SVM`) + ekstraksi entitas/slot (`CRF / regex-lexicon / IndoBERT NER`) + template/LLM ringkas untuk `summary` & `clarifications`.
- **Kandidat B (Transformer / LLM Terpandu)**: fine-tuned Transformer (`IndoBERT` / `XLM-RoBERTa` joint intent-slot) atau LLM dengan *structured JSON output* + *few-shot / constraint grounding* (`constraints.colors`, `fonts`, `sizes`, `casingStyles`).

### 3. Metrik Evaluasi Seragam

| Aspek | Metrik Wajib |
| :--- | :--- |
| **Intent Recognition** | Accuracy & Macro-F1 |
| **Slot Extraction** | Precision / Recall / F1 per field (`text`, `fontName`, `size`, `baseColorHex`, `letters[].*`) dan **Exact Match** (keseluruhan `draft`) |
| **Clarification Detection** | F1 pendeteksian field yang hilang/ambigu/melanggar aturan (`> 8` huruf) |
| **Validitas Schema** | Persentase response yang 100% lolos validasi schema & constraint katalog tanpa koreksi manual |
| **Kinerja Operasional** | Latency **P50 & P95** (wajib P95 `< 8000 ms`) |

---

## 5. Skenario Uji Wajib (Checklist Integrasi)

Layanan AI harus lulus seluruh skenario berikut sebelum integrasi penuh dan demo UMKM:

1. **Prompt Lengkap**:
   - *Input*: `"Buatkan keycap nama ADAM warna biru putih, font rounded, ukuran sedang, casing bubbly, dasar putih"`
   - *Harapan*: `text = "ADAM"`, `fontName = "Rounded"`, `size = "Sedang"`, `baseColorHex = "#FFFFFF"`, `letters` berisi 4 item dengan warna biru/putih & `casingStyle = "Bubbly"`, `clarifications = []`.
2. **Prompt Warna Berbeda per Huruf**:
   - *Input*: `"Nama GIFT, huruf G dan I warna pink pastel, F dan T warna ungu, tulisan putih, base hitam"`
   - *Harapan*: `letters[0..1]` memakai `bodyColorHex = "#FCC7D5"`, `letters[2..3]` memakai `"#8B5CF6"`, semua `textColorHex = "#FFFFFF"`, `baseColorHex = "#000000"`.
3. **Prompt Ambigu / Kurang Lengkap**:
   - *Input*: `"Buatkan keycap buat kado pacar"`
   - *Harapan*: `clarifications` menanyakan teks/nama yang diinginkan (maks. 8 karakter), warna, ukuran, dan gaya casing — **tidak mengarang** nama fiktif.
4. **Prompt Melanggar Batas Aturan (`> 8` Karakter)**:
   - *Input*: `"Buatkan keycap nama ALEXANDER warna merah"`
   - *Harapan*: tidak mengeluarkan `draft.text = "ALEXANDER"` (9 huruf); `clarifications` berisi pertanyaan pada field `"text"` agar pelanggan menyingkat maksimal 8 karakter `A-Z`/`0-9`.
5. **Revisi Multi-Turn (`previousDraft`)**:
   - *Input*: `previousDraft` berisi `"ADAM"` + prompt `"ganti warna dasar jadi hitam, casingnya halus aja"`.
   - *Harapan*: `text` tetap `"ADAM"`, `baseColorHex` berubah `"#000000"`, `casingStyle` pada `letters` berubah `"Smooth"`.
6. **Prompt Di Luar Cakupan (`OUT_OF_SCOPE`)**:
   - *Input*: `"Buatkan fidget clicker gambar kucing"`
   - *Harapan*: `intent = "OUT_OF_SCOPE"`, `draft = null`, `summary` menjelaskan bahwa asisten AI hanya melayani perancangan **Puzzle Keycap** dan mengarahkan pelanggan memilih menu **Fidget Clicker** di halaman generator.
7. **Simulasi Layanan Tidak Tersedia / Timeout**:
   - *Kondisi*: endpoint mati atau respon `> 8000 ms`.
   - *Harapan*: Backend mencatat `usedFallback = true` dan Frontend menampilkan pesan informatif agar pengguna melanjutkan konfigurasi secara manual di editor keycap.

---

## 6. Alur Koordinasi & Hand-off Lintas Tim

1. **Sinkronisasi dengan Tim Data Science (Jeremy & Arya)**:
   - Sepakati skema label dataset dan kamus data (format JSON/CSV contoh prompt, intent, slot ground truth, dan penanda `is_synthetic`).
   - Pastikan variasi gaya bahasa pelanggan Shopee/WhatsApp (singkatan, typo ringan, campuran Indo–Inggris seperti *"soft pink"*, *"membulat"*, *"smooth"*) tercakup di dataset uji.
2. **Hand-off ke Tim Backend & Frontend (Calvin, Taufiq, Farrel)**:
   - Serahkan hasil deploy layanan AI berupa:
     - Base URL HTTPS (`AI_KEYCAP_API_URL`)
     - Token autentikasi (`AI_KEYCAP_API_KEY`)
     - Contoh payload `curl` untuk `GET /health` dan `POST /keycap/draft` yang sudah berjalan.
   - Setelah diterima, tim Backend memasang proxy route `POST /api/v1/ai/keycap-draft` (terhubung ke `AiDraftLog`) dan memverifikasi alur end-to-end langsung di halaman `/generator/puzzle-keycap`.

---

## 7. Panduan Uji Coba End-to-End untuk Tim AI

UI chatbot sudah tersedia di halaman **`/generator/puzzle-keycap`** (tombol **"Buat draf dengan AI"**) dan proxy Backend sudah aktif di `POST /api/v1/ai/keycap-draft`.

### Opsi A — Uji Coba di Lokal (3 Terminal)

1. **Terminal 1 — Jalankan `ai-model` (`:8000`)**
   ```bash
   cd ai-model
   uvicorn app.main:app --reload --port 8000
   ```
   Cek cepat:
   ```bash
   curl http://localhost:8000/health
   ```

2. **Terminal 2 — Jalankan `backend` (`:4000`)**
   Tambahkan ke `backend/.env` (jangan di-commit):
   ```env
   AI_KEYCAP_API_URL=http://localhost:8000
   AI_KEYCAP_API_KEY= # isi sama dengan ai-model bila auth diaktifkan
   AI_REQUEST_TIMEOUT_MS=8000
   ```
   Lalu jalankan:
   ```bash
   cd backend
   npm run dev
   ```

3. **Terminal 3 — Jalankan `frontend` (`:3000`)**
   Pastikan `frontend/.env.local` mengarah ke `NEXT_PUBLIC_API_BASE_URL=http://localhost:4000/api/v1`, lalu:
   ```bash
   cd frontend
   npm run dev
   ```
   Buka `http://localhost:3000/generator/puzzle-keycap` → klik **"Buat draf dengan AI"** → coba prompt lengkap, ambigu, > 8 huruf, rekomendasi template, dan revisi multi-turn.

### Opsi B — Uji Coba di Produksi (Vercel)

1. Deploy `ai-model` ke layanan publik **HTTPS**.
2. Di **Vercel → Project `giftery-backend` → Settings → Environment Variables**, tambahkan:
   - `AI_KEYCAP_API_URL=https://<domain-ai-model>` *(tanpa trailing slash)*
   - `AI_KEYCAP_API_KEY=<token>` *(jika diaktifkan di `ai-model`)*
   - `AI_REQUEST_TIMEOUT_MS=8000`
3. **Redeploy** `giftery-backend`.
4. Buka `https://giftery-frontend.vercel.app/generator/puzzle-keycap` → klik **"Buat draf dengan AI"**.

### Cek Cepat via `curl` ke Proxy Backend

```bash
curl -X POST http://localhost:4000/api/v1/ai/keycap-draft \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Rekomendasi keycap pastel untuk kado",
    "sessionContext": {
      "previousDraft": null,
      "templates": [
        {
          "id": "you-pastel",
          "title": "YOU pastel",
          "tone": "lavender",
          "tags": ["lavender", "you", "pastel"],
          "baseColorHex": "#FFFFFF",
          "capColors": ["#FCC7D5", "#8B5CF6", "#2458E9"],
          "casingStyle": "Smooth",
          "size": "Kecil"
        }
      ]
    }
  }'
```

### Troubleshooting Singkat

- **Muncul pesan *"Asisten AI sedang tidak tersedia"* (`fallbackManual: true`)**: cek nilai `AI_KEYCAP_API_URL`, status `GET /health` layanan AI, kecocokan `AI_KEYCAP_API_KEY`, atau waktu respons > `8000 ms`. Detail error tercatat pada kolom `rawResponseJson` di tabel `AiDraftLog`.
- **Warna template/draf tidak muncul di editor**: pastikan hex warna sesuai 10 warna katalog aktif (`PUTIH` `#FFFFFF` s.d. `ABU_ABU` `#A6A9AA`).
