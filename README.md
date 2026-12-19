# Giftery AI — Asisten Puzzle Keycap (`A26-CS059`)

Layanan REST API berbasis FastAPI untuk menerjemahkan prompt teks bebas pengguna website **GifteryArt** (`/generator/puzzle-keycap`) menjadi draf konfigurasi **`PUZZLE_KEYCAP`** terstruktur, lengkap dengan ringkasan Bahasa Indonesia (*summary*), pertanyaan klarifikasi (*clarifications*), serta rekomendasi template dinamis (*Show & Ask*).

> **Catatan Keamanan & Cakupan**:
> - Layanan ini khusus untuk merancang draf **`PUZZLE_KEYCAP`** di website (bukan chatbot CS Shopee/WhatsApp).
> - Draf AI tidak pernah langsung dikunci sebagai desain final (`APPROVED_FINAL`).
> - Semua kredensial hanya disimpan melalui environment variable / `.env` (di-ignore Git). Lihat [`.env.example`](.env.example).

---

## 1. Arsitektur Pipeline

```mermaid
flowchart LR
    BE["Backend Proxy\n(POST /api/v1/ai/keycap-draft)"] --> API["FastAPI\n(POST /keycap/draft)"]
    API --> P{"AI_MODEL_PROVIDER"}
    P -- "groq_llm" --> LLM["Kandidat B\ngroq-gpt-oss-120b\n(strict JSON Schema)"]
    P -- "tfidf_hybrid" --> TF["Kandidat A\ntfidf-hybrid-v1\n(LogReg TF-IDF + Hybrid Slot)"]
    P -- "rules" --> RB["Baseline\nrules-baseline-v0\n(Rule-based)"]
    LLM -. "timeout / error fallback" .-> TF
    LLM --> VAL["app/validator.py\nsanitize() Guardrail"]
    TF --> VAL
    RB --> VAL
    VAL --> TPL["Dynamic Template Matcher\n(constraints.templates)"]
    TPL --> RES["DraftResponse JSON\n(100% Schema Valid)"]
```

### Template Dinamis Tanpa Inject ke Bobot Model
Template desain (`lib/design-templates.mjs` di frontend) dapat terus bertambah tanpa perlu melatih ulang model:
- `POST /keycap/draft` menerima field **opsional & backward-compatible** `constraints.templates[]` (`id`, `title`, `tone`, `tags`, `baseColorHex`, `capColors`, `casingStyle`, `size`).
- Untuk `ASK_RECOMMENDATION` atau prompt yang belum menyebutkan warna (mis. *"buatkan desain untuk kata raka"*), layanan menerapkan pola **"Show & Ask"**: mencocokkan token prompt dengan `title`, `tone`, dan `tags` template secara dinamis lalu menambahkan saran template di `summary` **tanpa mengarang** field warna/font/ukuran di `draft`.

---

## 2. Dataset Sintetis (`466` Sampel, Zero Leakage)

Seluruh dataset bersifat sintetis (`is_synthetic: true`, tanpa PII) dan dibangun secara deterministik (`SEED = 42`) oleh [`scripts/build_dataset.py`](scripts/build_dataset.py). Detail lengkap ada di [`data/DATA_DICTIONARY.md`](data/DATA_DICTIONARY.md).

| Split | Jumlah | Porsi | Fungsi |
| :--- | ---: | ---: | :--- |
| `data/train.jsonl` | **328** | 70.4% | Pelatihan model klasik & contoh *few-shot* |
| `data/val.jsonl` | **69** | 14.8% | Pemilihan model & tuning hyperparameter |
| `data/test.jsonl` | **69** | 14.8% | Evaluasi akhir *held-out* (terkunci) |
| **Total** | **466** | **100.0%** | **0 error skema, 0 duplikat, 0 kebocoran split** |

**Fokus Perilaku Pengguna Web Nyata**:
- **~47.9% Low-Effort / Awam / Vague** (`minimal_text_only`: 75, `partial_casual`: 45, `partial`: 42, `vague_recommendation`: 35, `recommendation`: 26) — bebas sapaan admin (`kak`/`min`/`mimin`).
- **~34.5% Multi-turn & Edge-case** (`multi_turn_update`: 48, `ambiguous`: 22, `out_of_catalog_color`: 20, `over_length`: 20, `out_of_scope`: 51).
- **~17.6% Detail / Kompleks** (`complete`: 34, `per_letter_color`: 26, `alphanumeric`: 22).

---

## 3. Perbandingan Model & Evaluasi Seragam

Seluruh kandidat lokal dievaluasi pada **`data/test.jsonl` (`n = 69`)** menggunakan skrip tunggal [`scripts/evaluate.py`](scripts/evaluate.py) (tersimpan di [`reports/evaluation_results.json`](reports/evaluation_results.json)).

### A. Pemilihan Model Intent pada `data/val.jsonl` (`scripts/train_intent_model.py`)

| Kandidat Klasifikasi Intent | Val Accuracy | Val Macro-F1 |
| :--- | ---: | ---: |
| `LogReg(C=2.0, balanced)` (word 1–2 + char_wb 3–5) | 95.7% | 95.2% |
| **`LogReg(C=5.0, balanced)` (terpilih)** | **97.1%** | **96.7%** |
| `LinearSVC(C=0.5, balanced)+Calibrated` | 97.1% | 96.7% |
| `LinearSVC(C=1.0, balanced)+Calibrated` | 97.1% | 96.7% |

### B. Hasil Evaluasi Held-Out Test Set (`data/test.jsonl`, `n = 69`)

| Model | Intent Acc | Intent Macro-F1 | Slot Micro-F1 | Draft EM | Clarif F1 | Schema Valid | P50 (ms) | P95 (ms) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `rules-baseline-v0` | 87.0% | 84.5% | 88.0% | 71.0% | 84.3% | **100.0%** | 0.4 | 1.0 |
| **`tfidf-hybrid-v1`** | **97.1%** | **95.3%** | 87.7% | 69.6% | **89.5%** | **100.0%** | 8.4 | 11.9 |
| `groq-gpt-oss-120b` *(API)* | *terbatas 429* | *terbatas 429* | — | — | — | **100.0%** *(guardrail)* | ~1438 *(smoke test)* | — |

> **Catatan `groq-gpt-oss-120b`**: Integrasi penuh dengan strict JSON Schema (`response_format: json_schema`), dynamic grounding, dan fallback otomatis ke `tfidf-hybrid-v1` sudah aktif di [`app/llm_engine.py`](app/llm_engine.py). Pada *live smoke test* (`"buatkan desain untuk kata raka"`), Groq mengembalikan respons valid dalam **1438 ms** tanpa mengarang slot (`{"text": "RAKA"}`). Evaluasi penuh 69 sampel pada *free tier* Groq dihentikan setelah **60/69 sampel** karena batas kuota token harian (`429 rate-limit`, `retry-after: 864s`). Jalankan `python scripts/evaluate.py` (tanpa `--skip-llm`) saat kuota tersedia untuk melengkapi skor murni 69/69 sampel.

### C. Akurasi Intent per `scenario_type` (`test.jsonl`)

| `scenario_type` | `rules-baseline-v0` | `tfidf-hybrid-v1` |
| :--- | ---: | ---: |
| `minimal_text_only` | 54.6% | **90.9%** |
| `ambiguous` | 66.7% | **100.0%** |
| `recommendation` | 75.0% | **100.0%** |
| `out_of_scope` | 75.0% | **87.5%** |
| `partial` / `partial_casual` / `complete` / `per_letter_color` / `alphanumeric` / `over_length` / `out_of_catalog_color` / `multi_turn_update` / `vague_recommendation` | 100.0% | **100.0%** |

---

## 4. Analisis Error & Keterbatasan

1. **Keunggulan `tfidf-hybrid-v1` dibanding Baseline**:
   - Intent Accuracy melonjak dari **87.0% → 97.1%** (+10.1%), terutama pada prompt super-singkat `minimal_text_only` (`"dika"`, `"nia"`, `"raka"`, `"tio"`, `"bikin dong kycp rina"`) dari **54.6% → 90.9%**, serta `ambiguous` & `recommendation` mencapai **100%**.
   - Clarification F1 meningkat dari **84.3% → 89.5%** (+5.2%) dengan latency P95 sangat cepat (**11.9 ms**).
2. **Bottleneck Slot Extraction pada Rule/Hybrid (`text` recall 64.6–66.7%)**:
   - Pola regex `_NAME_RE` di `app/engine.py` belum menangkap awalan `"angka"` / `"tulisan"` tertentu (mis. `"keycap angka 2026"`, `"tulisan DARA"`) maupun satu kata nama polos tanpa kata kunci (`"raka"`, `"dika"`).
   - Ini sebabnya **Kandidat B (`groq-gpt-oss-120b`)** sangat ideal sebagai provider utama untuk memahami variasi teks bebas/typo, dengan **`tfidf-hybrid-v1`** sebagai fallback cepat saat API Groq timeout atau terkena rate limit.
3. **Keterbatasan Dataset**:
   - 100% data masih sintetis (`466` sampel, `69` sampel uji). Evaluasi terpisah pada prompt nyata pengguna website (setelah anonimisasi PII bersama tim DS) disarankan untuk kalibrasi berikutnya.

---

## 5. Cara Menjalankan di Lokal & Evaluasi

```powershell
# 1. Buat virtualenv dan install dependensi
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt -r requirements-dev.txt

# 2. Konfigurasi environment (salin dari .env.example)
Copy-Item .env.example .env
# Isi AI_MODEL_PROVIDER (groq_llm | tfidf_hybrid | rules) dan GROQ_API_KEY bila memakai groq_llm

# 3. Validasi dataset
python scripts/validate_dataset.py

# 4. Latih ulang Kandidat A (TF-IDF + LogReg)
python scripts/train_intent_model.py

# 5. Evaluasi lokal (rules-baseline-v0 vs tfidf-hybrid-v1)
python scripts/evaluate.py --skip-llm
# Atau termasuk Groq LLM (saat kuota API tersedia):
python scripts/evaluate.py

# 6. Jalankan seluruh unit & scenario test
pytest

# 7. Jalankan server API lokal
uvicorn app.main:app --reload --port 8000
```

### Deployment HTTPS
Deploy layanan ini ke platform container/PaaS (mis. Railway, Render, atau Hugging Face Spaces) dengan start command:
```bash
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```
Atur environment variable di dashboard hosting:
- `AI_KEYCAP_API_KEY`: token Bearer rahasia yang cocok dengan backend Express (`AI_KEYCAP_API_KEY`).
- `AI_MODEL_PROVIDER`: `groq_llm` *(rekomendasi jika menggunakan Groq berbayar/kuota longgar)* atau `tfidf_hybrid` *(super cepat, P95 ~12 ms, tanpa ketergantungan kuota eksternal)*.
- `GROQ_API_KEY` & `GROQ_MODEL=openai/gpt-oss-120b` *(jika memakai `groq_llm`)*.
