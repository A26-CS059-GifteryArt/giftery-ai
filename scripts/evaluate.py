"""Evaluasi seragam semua kandidat model pada held-out test set (`data/test.jsonl`).

Kandidat yang dibandingkan:
1. `rules-baseline-v0` — app.engine.build_draft
2. `tfidf-hybrid-v1`   — app.tfidf_engine.build_draft
3. `groq-gpt-oss-120b` — app.llm_engine.build_draft (fallback=False agar skor murni)

Metrik sesuai `AI_ENGINEER_BRIEF.md`:
- Intent Accuracy & Macro-F1 (serta akurasi per `scenario_type`)
- Slot Extraction Precision / Recall / F1 per field & Draft Exact Match
- Clarification Detection Micro-F1 & Exact Match
- Schema Validity % (`find_problems(draft, Constraints()) == []`)
- Latency P50 & P95 (ms)

Jalankan dari root repo `giftery-ai/`:
    .venv\\Scripts\\python.exe scripts\\evaluate.py
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

import httpx
from dotenv import load_dotenv
from sklearn.metrics import accuracy_score, f1_score

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from app import engine, llm_engine, tfidf_engine  # noqa: E402
from app.schemas import Constraints, Draft, DraftRequest, DraftResponse  # noqa: E402
from app.validator import find_problems  # noqa: E402

DATA_DIR = ROOT / "data"
REPORTS_DIR = ROOT / "reports"
TEST_PATH = DATA_DIR / "test.jsonl"
OUT_PATH = REPORTS_DIR / "evaluation_results.json"

SLOT_FIELDS = [
    "text",
    "fontName",
    "size",
    "baseColorHex",
    "letters.bodyColorHex",
    "letters.textColorHex",
    "letters.casingStyle",
]


def load_jsonl(path: Path) -> List[Dict[str, Any]]:
    with path.open("r", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def percentile(values: List[float], p: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    k = (len(s) - 1) * p
    f = int(k)
    c = min(f + 1, len(s) - 1)
    if f == c:
        return s[f]
    return s[f] + (s[c] - s[f]) * (k - f)


def _norm_draft_dict(d: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Normalisasi draft dict untuk perbandingan Exact Match (abaikan letters kosong tanpa atribut)."""
    if not d:
        return None
    out: Dict[str, Any] = {}
    for k in ("text", "fontName", "size", "baseColorHex"):
        if d.get(k) is not None:
            out[k] = d[k].upper() if k.endswith("Hex") or k == "text" else d[k]
    letters = d.get("letters")
    if letters:
        has_attr = any(
            item.get("textColorHex") or item.get("bodyColorHex") or item.get("casingStyle")
            for item in letters
        )
        if has_attr:
            norm_letters = []
            for item in letters:
                nl: Dict[str, Any] = {"character": str(item.get("character", "")).upper()}
                for attr in ("textColorHex", "bodyColorHex", "casingStyle"):
                    val = item.get(attr)
                    if val is not None:
                        nl[attr] = val.upper() if attr.endswith("Hex") else val
                norm_letters.append(nl)
            out["letters"] = norm_letters
    return out or None


def _extract_slots(d: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Ekstrak nilai per slot untuk perhitungan Precision/Recall/F1."""
    slots: Dict[str, Any] = {}
    if not d:
        return slots
    for k in ("text", "fontName", "size", "baseColorHex"):
        if d.get(k) is not None:
            slots[k] = d[k].upper() if k.endswith("Hex") or k == "text" else d[k]
    letters = d.get("letters") or []
    for attr in ("bodyColorHex", "textColorHex", "casingStyle"):
        vals = tuple(
            (item.get(attr).upper() if (attr.endswith("Hex") and isinstance(item.get(attr), str)) else item.get(attr))
            for item in letters
        )
        if any(v is not None for v in vals):
            slots[f"letters.{attr}"] = vals
    return slots


def _micro_prf(tp: int, fp: int, fn: int) -> Tuple[float, float, float]:
    prec = tp / (tp + fp) if (tp + fp) else 1.0
    rec = tp / (tp + fn) if (tp + fn) else 1.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
    return prec, rec, f1


def evaluate_candidate(
    label: str,
    rows: List[Dict[str, Any]],
    runner: Callable[[DraftRequest], DraftResponse],
) -> Dict[str, Any]:
    constraints = Constraints()
    y_true_intent: List[str] = []
    y_pred_intent: List[str] = []
    scenario_stats: Dict[str, List[int]] = defaultdict(lambda: [0, 0])  # [correct, total]

    slot_counts = {f: {"tp": 0, "fp": 0, "fn": 0} for f in SLOT_FIELDS}
    draft_em_correct = 0

    clar_tp = 0
    clar_fp = 0
    clar_fn = 0
    clar_em_correct = 0

    schema_valid = 0
    latencies_ms: List[float] = []
    errors: List[Dict[str, Any]] = []

    print(f"\n>>> Mengevaluasi {label} pada {len(rows)} sampel test...")
    for idx, rec in enumerate(rows, start=1):
        prev_draft = Draft(**rec["previous_draft"]) if rec["previous_draft"] else None
        req = DraftRequest(prompt=rec["prompt"], previousDraft=prev_draft, constraints=constraints)

        t0 = time.perf_counter()
        resp = runner(req)
        dt_ms = (time.perf_counter() - t0) * 1000.0
        latencies_ms.append(dt_ms)

        # Intent
        true_intent = rec["intent"]
        pred_intent = resp.intent
        y_true_intent.append(true_intent)
        y_pred_intent.append(pred_intent)
        sc = rec["scenario_type"]
        scenario_stats[sc][1] += 1
        if pred_intent == true_intent:
            scenario_stats[sc][0] += 1

        # Schema Validity
        problems = find_problems(resp.draft, constraints)
        if not problems:
            schema_valid += 1

        # Draft Exact Match & Slots
        gold_norm = _norm_draft_dict(rec["expected_draft"])
        pred_raw = resp.draft.model_dump(exclude_none=True) if resp.draft else None
        pred_norm = _norm_draft_dict(pred_raw)
        is_draft_em = (gold_norm == pred_norm)
        if is_draft_em:
            draft_em_correct += 1

        gold_slots = _extract_slots(gold_norm)
        pred_slots = _extract_slots(pred_norm)
        for field in SLOT_FIELDS:
            g_val = gold_slots.get(field)
            p_val = pred_slots.get(field)
            if g_val is not None and p_val is not None:
                if g_val == p_val:
                    slot_counts[field]["tp"] += 1
                else:
                    slot_counts[field]["fp"] += 1
                    slot_counts[field]["fn"] += 1
            elif p_val is not None:
                slot_counts[field]["fp"] += 1
            elif g_val is not None:
                slot_counts[field]["fn"] += 1

        # Clarification Detection
        gold_clar: Set[str] = set(rec["expected_clarification_fields"])
        pred_clar: Set[str] = {c.field for c in resp.clarifications}
        clar_tp += len(gold_clar & pred_clar)
        clar_fp += len(pred_clar - gold_clar)
        clar_fn += len(gold_clar - pred_clar)
        is_clar_em = (gold_clar == pred_clar)
        if is_clar_em:
            clar_em_correct += 1

        if (pred_intent != true_intent or not is_draft_em or not is_clar_em) and len(errors) < 15:
            errors.append({
                "id": rec["id"],
                "scenario_type": sc,
                "prompt": rec["prompt"],
                "true_intent": true_intent,
                "pred_intent": pred_intent,
                "gold_draft": gold_norm,
                "pred_draft": pred_norm,
                "gold_clar": sorted(gold_clar),
                "pred_clar": sorted(pred_clar),
            })

        if idx % 15 == 0 or idx == len(rows):
            print(f"    progres {idx}/{len(rows)} (last={dt_ms:.0f} ms)")

    intent_acc = accuracy_score(y_true_intent, y_pred_intent)
    intent_macro_f1 = f1_score(y_true_intent, y_pred_intent, average="macro")

    slot_metrics: Dict[str, Dict[str, float]] = {}
    tot_tp = tot_fp = tot_fn = 0
    for f_name, c in slot_counts.items():
        tot_tp += c["tp"]
        tot_fp += c["fp"]
        tot_fn += c["fn"]
        p, r, f1 = _micro_prf(c["tp"], c["fp"], c["fn"])
        slot_metrics[f_name] = {
            "precision": round(p, 4),
            "recall": round(r, 4),
            "f1": round(f1, 4),
        }
    slot_p, slot_r, slot_f1 = _micro_prf(tot_tp, tot_fp, tot_fn)
    cp, cr, cf1 = _micro_prf(clar_tp, clar_fp, clar_fn)

    return {
        "model": label,
        "n_test": len(rows),
        "intent_accuracy": round(float(intent_acc), 4),
        "intent_macro_f1": round(float(intent_macro_f1), 4),
        "slot_micro_precision": round(slot_p, 4),
        "slot_micro_recall": round(slot_r, 4),
        "slot_micro_f1": round(slot_f1, 4),
        "slot_per_field": slot_metrics,
        "draft_exact_match": round(draft_em_correct / len(rows), 4),
        "clarification_precision": round(cp, 4),
        "clarification_recall": round(cr, 4),
        "clarification_f1": round(cf1, 4),
        "clarification_exact_match": round(clar_em_correct / len(rows), 4),
        "schema_validity_pct": round(schema_valid / len(rows) * 100.0, 2),
        "latency_p50_ms": round(percentile(latencies_ms, 0.50), 1),
        "latency_p95_ms": round(percentile(latencies_ms, 0.95), 1),
        "scenario_intent_acc": {
            sc: round(ok / tot, 4) for sc, (ok, tot) in sorted(scenario_stats.items())
        },
        "sample_errors": errors,
    }


def _call_groq_with_retry(req: DraftRequest, max_retries: int = 4) -> DraftResponse:
    delay = 2.0
    for attempt in range(max_retries):
        try:
            # Beri jeda kecil agar ramah terhadap rate limit TPM/RPM Groq
            time.sleep(0.35)
            return llm_engine.build_draft(req, fallback=False, timeout_s=15.0)
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 429 and attempt < max_retries - 1:
                retry_after = exc.response.headers.get("retry-after")
                wait = float(retry_after) if retry_after else delay
                print(f"    [429 rate-limit] menunggu {wait:.1f}s lalu coba lagi...")
                time.sleep(wait)
                delay *= 2
                continue
            raise


def print_summary_table(results: List[Dict[str, Any]]) -> None:
    print("\n=== TABEL PERBANDINGAN MODEL (HELD-OUT TEST SET, n=69) ===\n")
    print(
        f"| Model | Intent Acc | Intent Macro-F1 | Slot Micro-F1 | Draft EM | Clarif F1 | Schema Valid | P50 (ms) | P95 (ms) |"
    )
    print(
        f"| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"
    )
    for r in results:
        print(
            f"| `{r['model']}` | {r['intent_accuracy']*100:.1f}% | {r['intent_macro_f1']*100:.1f}% | "
            f"{r['slot_micro_f1']*100:.1f}% | {r['draft_exact_match']*100:.1f}% | "
            f"{r['clarification_f1']*100:.1f}% | {r['schema_validity_pct']:.1f}% | "
            f"{r['latency_p50_ms']:.1f} | {r['latency_p95_ms']:.1f} |"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluasi seragam model AI Puzzle Keycap pada data/test.jsonl")
    parser.add_argument(
        "--skip-llm",
        action="store_true",
        help="Lewati evaluasi API Groq LLM (hanya jalankan rules-baseline-v0 dan tfidf-hybrid-v1 secara lokal).",
    )
    args = parser.parse_args()

    rows = load_jsonl(TEST_PATH)
    results = [
        evaluate_candidate("rules-baseline-v0", rows, engine.build_draft),
        evaluate_candidate("tfidf-hybrid-v1", rows, tfidf_engine.build_draft),
    ]
    if not args.skip_llm:
        results.append(evaluate_candidate(llm_engine.get_model_name(), rows, _call_groq_with_retry))

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print_summary_table(results)
    print(f"\nLaporan lengkap disimpan ke: {OUT_PATH}")


if __name__ == "__main__":
    main()
