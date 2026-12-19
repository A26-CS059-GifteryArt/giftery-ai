"""Validator ketat dataset Intent & Slot Puzzle Keycap.

Memeriksa:
1. Seluruh berkas JSONL ada dan dapat diparse bersih.
2. Field wajib lengkap, enum `intent`/`scenario_type`/`split` valid, `is_synthetic is True`.
3. Setiap `previous_draft` dan `expected_draft` non-null lolos `Draft(**draft)` dan
   `app.validator.find_problems(Draft(**draft), Constraints()) == []`, serta bebas nilai `None`.
4. Baris `over_length` tidak pernah membocorkan teks >8 karakter ke `expected_draft` dan
   selalu memuat `"text"` pada `expected_clarification_fields`.
5. Baris `OUT_OF_SCOPE` selalu memiliki `expected_draft is None` dan `expected_clarification_fields == []`.
6. Baris `UPDATE_KEYCAP_DRAFT` selalu memiliki `previous_draft` non-null.
7. Nol duplikasi prompt ternormalisasi pada full dataset dan nol kebocoran antar split
   `train`/`val`/`test`, serta konsistensi penuh antara full file dan file split.
8. Mencetak tabel distribusi per `intent`, `scenario_type`, dan `split`.

Jalankan dari root repo `giftery-ai/`:
    .venv\\Scripts\\python.exe scripts\\validate_dataset.py
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.schemas import Constraints, Draft  # noqa: E402
from app.validator import find_problems  # noqa: E402

DATA_DIR = ROOT / "data"
REQUIRED_KEYS = {
    "id", "prompt", "previous_draft", "intent", "scenario_type",
    "expected_draft", "expected_clarification_fields", "oos_redirect", "notes",
    "is_synthetic", "split",
}
VALID_OOS_REDIRECTS = {"admin_shopee_tokopedia", "web_other_product"}
VALID_INTENTS = {
    "CREATE_KEYCAP_DESIGN",
    "UPDATE_KEYCAP_DRAFT",
    "ASK_RECOMMENDATION",
    "OUT_OF_SCOPE",
}
VALID_SCENARIOS = {
    "complete",
    "partial",
    "minimal_text_only",
    "partial_casual",
    "per_letter_color",
    "alphanumeric",
    "ambiguous",
    "out_of_catalog_color",
    "over_length",
    "multi_turn_update",
    "recommendation",
    "vague_recommendation",
    "out_of_scope",
}
VALID_SPLITS = {"train", "val", "test"}


def norm_prompt(text: str) -> str:
    s = text.lower().strip()
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"^[\s.,!?;:\"'`]+|[\s.,!?;:\"'`]+$", "", s)
    return s


def has_none_value(obj: Any) -> bool:
    if isinstance(obj, dict):
        return any(v is None or has_none_value(v) for v in obj.values())
    if isinstance(obj, list):
        return any(v is None or has_none_value(v) for v in obj)
    return False


def load_jsonl(path: Path, errors: List[str]) -> List[Dict[str, Any]]:
    if not path.exists():
        errors.append(f"Berkas tidak ditemukan: {path}")
        return []
    rows: List[Dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line_no, raw in enumerate(f, start=1):
            line = raw.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                errors.append(f"{path.name}:{line_no} JSON invalid: {exc}")
                continue
            if not isinstance(obj, dict):
                errors.append(f"{path.name}:{line_no} baris bukan objek JSON")
                continue
            rows.append(obj)
    return rows


def check_draft(label: str, draft_dict: Any, constraints: Constraints, errors: List[str]) -> None:
    if draft_dict is None:
        return
    if not isinstance(draft_dict, dict):
        errors.append(f"{label} bukan dict atau null")
        return
    if has_none_value(draft_dict):
        errors.append(f"{label} mengandung field bernilai None (seharusnya dihilangkan)")
    try:
        model = Draft(**draft_dict)
    except Exception as exc:
        errors.append(f"{label} gagal validasi Draft schema: {exc}")
        return
    problems = find_problems(model, constraints)
    if problems:
        errors.append(f"{label} melanggar find_problems: {problems}")


def validate_record(rec: Dict[str, Any], constraints: Constraints, ctx: str, errors: List[str]) -> None:
    missing_keys = REQUIRED_KEYS - set(rec.keys())
    if missing_keys:
        errors.append(f"{ctx} field wajib kurang: {sorted(missing_keys)}")
        return
    extra_keys = set(rec.keys()) - REQUIRED_KEYS
    if extra_keys:
        errors.append(f"{ctx} field tak dikenal: {sorted(extra_keys)}")

    rid = rec["id"]
    if not isinstance(rid, str) or not re.fullmatch(r"KC-\d{4}", rid):
        errors.append(f"{ctx} id tidak valid: {rid!r}")

    prompt = rec["prompt"]
    if not isinstance(prompt, str) or not prompt.strip():
        errors.append(f"{ctx} prompt kosong/bukan string")

    intent = rec["intent"]
    if intent not in VALID_INTENTS:
        errors.append(f"{ctx} intent tidak valid: {intent!r}")

    scenario = rec["scenario_type"]
    if scenario not in VALID_SCENARIOS:
        errors.append(f"{ctx} scenario_type tidak valid: {scenario!r}")

    split = rec["split"]
    if split not in VALID_SPLITS:
        errors.append(f"{ctx} split tidak valid: {split!r}")

    if rec["is_synthetic"] is not True:
        errors.append(f"{ctx} is_synthetic harus boolean True, dapat: {rec['is_synthetic']!r}")

    if not isinstance(rec["notes"], str) or not rec["notes"].strip():
        errors.append(f"{ctx} notes kosong/bukan string")

    clar = rec["expected_clarification_fields"]
    if not isinstance(clar, list) or not all(isinstance(x, str) and x for x in clar):
        errors.append(f"{ctx} expected_clarification_fields harus list[str]")
    elif clar != sorted(set(clar)):
        errors.append(f"{ctx} expected_clarification_fields harus terurut & unik: {clar}")

    check_draft(f"{ctx}.previous_draft", rec["previous_draft"], constraints, errors)
    check_draft(f"{ctx}.expected_draft", rec["expected_draft"], constraints, errors)

    exp = rec["expected_draft"]
    if intent == "OUT_OF_SCOPE":
        if rec["oos_redirect"] not in VALID_OOS_REDIRECTS:
            errors.append(f"{ctx} OUT_OF_SCOPE wajib memiliki oos_redirect valid: {rec['oos_redirect']!r}")
        if exp is not None:
            errors.append(f"{ctx} OUT_OF_SCOPE harus memiliki expected_draft=None")
        if clar != []:
            errors.append(f"{ctx} OUT_OF_SCOPE harus memiliki expected_clarification_fields=[]")
    elif rec["oos_redirect"] is not None:
        errors.append(f"{ctx} non-OUT_OF_SCOPE harus memiliki oos_redirect=None: {rec['oos_redirect']!r}")

    if intent == "UPDATE_KEYCAP_DRAFT" and rec["previous_draft"] is None:
        errors.append(f"{ctx} UPDATE_KEYCAP_DRAFT wajib memiliki previous_draft non-null")

    if scenario == "complete" and clar != []:
        errors.append(f"{ctx} scenario complete harus memiliki expected_clarification_fields=[] (dapat {clar})")

    if scenario == "over_length":
        if isinstance(clar, list) and "text" not in clar:
            errors.append(f"{ctx} over_length wajib mencantumkan 'text' di expected_clarification_fields")
        if isinstance(exp, dict):
            if exp.get("text") is not None:
                errors.append(f"{ctx} over_length tidak boleh memiliki expected_draft.text ({exp.get('text')!r})")
            if exp.get("letters") is not None:
                errors.append(f"{ctx} over_length tidak boleh memiliki expected_draft.letters")
        # Pastikan tidak ada token >8 karakter alfanumerik dari prompt yang bocor ke draft
        exp_str = json.dumps(exp or {})
        for tok in re.findall(r"[A-Za-z0-9]{9,}", prompt):
            if tok.upper() in exp_str.upper():
                errors.append(f"{ctx} token >8 karakter {tok!r} bocor ke expected_draft")


def print_distributions(records: List[Dict[str, Any]]) -> None:
    total = len(records)
    by_split = Counter(r["split"] for r in records)
    by_intent = Counter(r["intent"] for r in records)
    by_intent_split = Counter((r["intent"], r["split"]) for r in records)
    by_scenario_split = Counter((r["intent"], r["scenario_type"], r["split"]) for r in records)

    print("\n=== DISTRIBUSI PER INTENT & SPLIT ===")
    print(f"{'Intent':<24} {'train':>7} {'val':>7} {'test':>7} {'total':>7} {'pct':>7}")
    print("-" * 64)
    for intent in sorted(VALID_INTENTS):
        t = by_intent_split[(intent, "train")]
        v = by_intent_split[(intent, "val")]
        te = by_intent_split[(intent, "test")]
        tot = by_intent[intent]
        print(f"{intent:<24} {t:>7} {v:>7} {te:>7} {tot:>7} {tot / total * 100:>6.1f}%")
    print("-" * 64)
    print(
        f"{'TOTAL':<24} {by_split['train']:>7} {by_split['val']:>7} {by_split['test']:>7} "
        f"{total:>7} {'100.0%':>7}"
    )

    print("\n=== DISTRIBUSI PER (INTENT, SCENARIO_TYPE) & SPLIT ===")
    print(f"{'Intent':<22} {'scenario_type':<22} {'train':>6} {'val':>5} {'test':>5} {'total':>6}")
    print("-" * 70)
    for intent, sc in sorted({(r["intent"], r["scenario_type"]) for r in records}):
        t = by_scenario_split[(intent, sc, "train")]
        v = by_scenario_split[(intent, sc, "val")]
        te = by_scenario_split[(intent, sc, "test")]
        print(f"{intent:<22} {sc:<22} {t:>6} {v:>5} {te:>5} {t + v + te:>6}")


def main() -> int:
    constraints = Constraints()
    errors: List[str] = []

    files = {
        "full": DATA_DIR / "keycap_dataset_full.jsonl",
        "train": DATA_DIR / "train.jsonl",
        "val": DATA_DIR / "val.jsonl",
        "test": DATA_DIR / "test.jsonl",
    }
    loaded = {name: load_jsonl(path, errors) for name, path in files.items()}

    # Validasi setiap record di setiap file
    for name, rows in loaded.items():
        for i, rec in enumerate(rows, start=1):
            validate_record(rec, constraints, f"{name}[{rec.get('id', i)}]", errors)

    full = loaded["full"]
    if len(full) < 240:
        errors.append(f"Total sampel kurang dari 240: {len(full)}")

    # Cek OUT_OF_SCOPE >= 35
    oos_count = sum(1 for r in full if r.get("intent") == "OUT_OF_SCOPE")
    if oos_count < 35:
        errors.append(f"Sampel OUT_OF_SCOPE kurang dari 35: {oos_count}")

    # Cek ID unik & prompt unik ternormalisasi di full dataset
    seen_ids: Set[str] = set()
    seen_prompts: Dict[str, str] = {}
    for rec in full:
        rid = rec.get("id", "")
        if rid in seen_ids:
            errors.append(f"Duplikat ID pada full: {rid}")
        seen_ids.add(rid)
        np = norm_prompt(rec.get("prompt", ""))
        if np in seen_prompts:
            errors.append(f"Duplikat prompt ternormalisasi: {rid} vs {seen_prompts[np]}")
        else:
            seen_prompts[np] = rid

    # Cek konsistensi split & zero leakage antar train/val/test
    split_prompts: Dict[str, Set[str]] = {}
    split_ids: Dict[str, Set[str]] = {}
    for sp in ("train", "val", "test"):
        rows = loaded[sp]
        wrong_split = [r.get("id") for r in rows if r.get("split") != sp]
        if wrong_split:
            errors.append(f"File {sp}.jsonl memiliki record dengan split salah: {wrong_split[:5]}")
        split_prompts[sp] = {norm_prompt(r.get("prompt", "")) for r in rows}
        split_ids[sp] = {r.get("id", "") for r in rows}

    for a, b in (("train", "val"), ("train", "test"), ("val", "test")):
        prompt_leak = split_prompts[a] & split_prompts[b]
        if prompt_leak:
            errors.append(f"Kebocoran prompt antara {a} dan {b}: {len(prompt_leak)} contoh")
        id_leak = split_ids[a] & split_ids[b]
        if id_leak:
            errors.append(f"Kebocoran ID antara {a} dan {b}: {sorted(id_leak)[:5]}")

    expected_split_total = len(loaded["train"]) + len(loaded["val"]) + len(loaded["test"])
    if expected_split_total != len(full):
        errors.append(f"Jumlah gabungan split ({expected_split_total}) != full ({len(full)})")

    if split_ids["train"] | split_ids["val"] | split_ids["test"] != seen_ids:
        errors.append("Himpunan ID pada train+val+test tidak identik dengan full dataset")

    dict_path = DATA_DIR / "DATA_DICTIONARY.md"
    if not dict_path.exists():
        errors.append(f"Berkas kamus data tidak ditemukan: {dict_path}")

    print_distributions(full)

    if errors:
        print(f"\nGAGAL VALIDASI: {len(errors)} error ditemukan:")
        for err in errors:
            print(f"  - {err}")
        return 1

    print("\nVALIDASI SUKSES: 0 error, 0 pelanggaran skema, 0 duplikat, 0 kebocoran split.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
