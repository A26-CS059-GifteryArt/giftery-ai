# Giftery AI — Puzzle Keycap Assistant (`A26-CS059`)

FastAPI service yang mengubah prompt teks bebas di `/generator/puzzle-keycap` menjadi draft konfigurasi **`PUZZLE_KEYCAP`** terstruktur + `summary`, `clarifications`, dan saran template dinamis (*Show & Ask*).

- **Scope**: khusus draft `PUZZLE_KEYCAP` di web (bukan CS Shopee/WA); output tidak pernah langsung jadi `APPROVED_FINAL`.
- **Secrets**: wajib lewat env/`.env` (di-ignore Git). Lihat [`.env.example`](.env.example).

## Architecture

```mermaid
flowchart LR
    BE["Backend Proxy\nPOST /api/v1/ai/keycap-draft"] --> API["FastAPI\nPOST /keycap/draft"]
    API --> P{"AI_MODEL_PROVIDER"}
    P -- "groq_llm" --> LLM["groq-gpt-oss-120b\n(Guided LLM + Strict JSON Schema)"]
    P -- "tfidf_hybrid" --> TF["tfidf-hybrid-v1\n(TF-IDF + Logistic Regression)"]
    P -- "rules" --> RB["rules-baseline-v0\n(Regex + Lexicon)"]
    LLM -. "fallback" .-> TF
    LLM & TF & RB --> VAL["app/validator.py\nsanitize() Guardrail"]
    VAL --> TPL["Dynamic Template Matcher\nconstraints.templates"]
    TPL --> RES["DraftResponse JSON"]
```

**Dynamic Templates (zero retraining)**: `constraints.templates[]` (opsional, *backward-compatible*) berisi `id, title, tone, tags, baseColorHex, capColors, casingStyle, size`. Untuk `ASK_RECOMMENDATION` atau prompt tanpa warna, sistem mencocokkan token prompt ke metadata template lalu menampilkannya di `summary` tanpa mengarang field `draft`.

## Dataset (`466` Synthetic Samples, Zero Leakage)

Dibangun deterministik (`SEED=42`) via [`scripts/build_dataset.py`](scripts/build_dataset.py) — tanpa PII (`is_synthetic: true`). Skema lengkap: [`data/DATA_DICTIONARY.md`](data/DATA_DICTIONARY.md).

| Split | Samples | Ratio | Role |
| :--- | ---: | ---: | :--- |
| `data/train.jsonl` | **328** | 70.4% | Training & *few-shot examples* |
| `data/val.jsonl` | **69** | 14.8% | Model selection & tuning |
| `data/test.jsonl` | **69** | 14.8% | Held-out evaluation |
| **Total** | **466** | **100%** | **0 schema error, 0 duplicate, 0 leakage** |

Komposisi: **~47.9%** low-effort/vague (`minimal_text_only`: 75, `partial_casual`: 45, `partial`: 42, `vague_recommendation`: 35, `recommendation`: 26; bebas `kak`/`min`/`mimin`), **~34.5%** multi-turn & edge cases (`multi_turn_update`: 48, `ambiguous`: 22, `out_of_catalog_color`: 20, `over_length`: 20, `out_of_scope`: 51), **~17.6%** detail (`complete`: 34, `per_letter_color`: 26, `alphanumeric`: 22).

## Models & Methods

| Model | Method | Catatan |
| :--- | :--- | :--- |
| **`rules-baseline-v0`** ([`engine.py`](app/engine.py)) | Rule-based (Regex + *lexicon*) | Lower-bound benchmark & guardrail aturan bisnis (maks. 8 karakter, `"pink"` ambigu, warna per huruf). |
| **`tfidf-hybrid-v1`** ([`tfidf_engine.py`](app/tfidf_engine.py)) | **Hybrid**: `TF-IDF` (`word 1–2` + `char_wb 3–5`) + **Logistic Regression** (`C=5.0`, balanced) untuk intent; rule-based untuk slot | Dipilih atas `LinearSVC + Calibrated` (skor seri, `LogReg` native `predict_proba`). `char_wb` tahan typo (`"bkinin"`, `"kycp"`). Model linear dipakai karena jauh lebih akurat & tahan *overfitting* pada teks *sparse high-dimensional* dibanding *tree-based* seperti Decision Tree. |
| **`groq-gpt-oss-120b`** ([`llm_engine.py`](app/llm_engine.py)) | **Guided LLM** (`openai/gpt-oss-120b` via Groq) + *strict JSON Schema*, *dynamic context injection*, & *few-shot prompting* (`train.jsonl`) | Output selalu disaring `sanitize()`. Otomatis **fallback** ke `tfidf-hybrid-v1` saat timeout/error/rate-limit. |

## Evaluation

**Validation (`data/val.jsonl`, `n=69`):** `LogReg(C=2.0)` Acc 95.7% / Macro-F1 95.2% · **`LogReg(C=5.0)`** Acc **97.1%** / Macro-F1 **96.7%** *(selected)* · `LinearSVC(C=0.5/1.0)+Calibrated` Acc 97.1% / Macro-F1 96.7%.

**Held-out Test (`data/test.jsonl`, `n=69`):**

| Model | Intent Acc | Macro-F1 | Slot Micro-F1 | Draft EM | Clarif F1 | Schema Valid | P50 (ms) | P95 (ms) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `rules-baseline-v0` | 87.0% | 84.5% | 88.0% | 71.0% | 84.3% | **100.0%** | 0.4 | 1.0 |
| **`tfidf-hybrid-v1`** | **97.1%** | **95.3%** | 87.7% | 69.6% | **89.5%** | **100.0%** | 8.4 | 11.9 |
| `groq-gpt-oss-120b` *(API)* | *429 limit* | *429 limit* | — | — | — | **100.0%** *(guardrail)* | ~1438 *(smoke)* | — |

> `groq-gpt-oss-120b` lolos *live smoke test* (`"buatkan desain untuk kata raka"` → `{"text":"RAKA"}`, **1438 ms**). Evaluasi penuh dihentikan di `60/69` karena `429 rate-limit` free tier (`retry-after: 864s`); jalankan `python scripts/evaluate.py` saat kuota tersedia.

**Key Findings**:
- Intent Acc naik **87.0% → 97.1%** (`minimal_text_only`: **54.6% → 90.9%**; `ambiguous` & `recommendation`: **100%**).
- Bottleneck rule/hybrid ada di slot `text` recall (**64.6–66.7%**), mis. `"keycap angka 2026"`, `"tulisan DARA"`, atau nama 1 kata polos.
- Rekomendasi deploy: `groq-gpt-oss-120b` sebagai utama + `tfidf-hybrid-v1` (*fallback*, P95 **11.9 ms**).

## Quick Start

```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt -r requirements-dev.txt
Copy-Item .env.example .env            # isi AI_MODEL_PROVIDER & GROQ_API_KEY (jika groq_llm)

python scripts/validate_dataset.py     # validasi skema, duplikat, & split leakage
python scripts/train_intent_model.py   # latih ulang tfidf-hybrid-v1
python scripts/evaluate.py --skip-llm  # benchmark lokal (<1s); hapus flag untuk ikut Groq
pytest                                 # unit & scenario tests (28/28)
uvicorn app.main:app --reload --port 8000  # Swagger UI: http://localhost:8000/docs
```

**Deploy HTTPS**: `uvicorn app.main:app --host 0.0.0.0 --port $PORT` dengan env `AI_KEYCAP_API_KEY`, `AI_MODEL_PROVIDER` (`groq_llm` | `tfidf_hybrid` | `rules`), serta `GROQ_API_KEY` & `GROQ_MODEL=openai/gpt-oss-120b` (jika `groq_llm`).
