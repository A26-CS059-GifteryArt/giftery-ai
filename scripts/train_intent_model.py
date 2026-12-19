"""Latih model klasifikasi intent TF-IDF (word + char_wb) untuk Kandidat A (`tfidf-hybrid-v1`).

Hanya menggunakan `data/train.jsonl` untuk pelatihan dan `data/val.jsonl` untuk pemilihan
model/hyperparameter. `data/test.jsonl` TIDAK pernah disentuh pada skrip ini.

Jalankan dari root repo `giftery-ai/`:
    .venv\\Scripts\\python.exe scripts\\train_intent_model.py
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Tuple

import joblib
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
MODELS_DIR = ROOT / "models"
MODEL_PATH = MODELS_DIR / "intent_tfidf.joblib"


def load_jsonl(path: Path) -> List[Dict]:
    with path.open("r", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def featurize_input(prompt: str, has_previous: bool) -> str:
    prefix = "__HAS_PREV__ " if has_previous else ""
    return f"{prefix}{prompt.strip()}"


def build_vectorizer() -> FeatureUnion:
    return FeatureUnion([
        ("word", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, lowercase=True, min_df=1)),
        ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, lowercase=True, min_df=1)),
    ])


def main() -> None:
    train_rows = load_jsonl(DATA_DIR / "train.jsonl")
    val_rows = load_jsonl(DATA_DIR / "val.jsonl")

    x_train = [featurize_input(r["prompt"], r["previous_draft"] is not None) for r in train_rows]
    y_train = [r["intent"] for r in train_rows]
    x_val = [featurize_input(r["prompt"], r["previous_draft"] is not None) for r in val_rows]
    y_val = [r["intent"] for r in val_rows]

    candidates: List[Tuple[str, Pipeline]] = [
        (
            "LogReg(C=2.0, balanced)",
            Pipeline([
                ("tfidf", build_vectorizer()),
                ("clf", LogisticRegression(C=2.0, class_weight="balanced", max_iter=1000, random_state=42)),
            ]),
        ),
        (
            "LogReg(C=5.0, balanced)",
            Pipeline([
                ("tfidf", build_vectorizer()),
                ("clf", LogisticRegression(C=5.0, class_weight="balanced", max_iter=1000, random_state=42)),
            ]),
        ),
        (
            "LinearSVC(C=0.5, balanced)+Calibrated",
            Pipeline([
                ("tfidf", build_vectorizer()),
                ("clf", CalibratedClassifierCV(LinearSVC(C=0.5, class_weight="balanced", random_state=42), cv=3)),
            ]),
        ),
        (
            "LinearSVC(C=1.0, balanced)+Calibrated",
            Pipeline([
                ("tfidf", build_vectorizer()),
                ("clf", CalibratedClassifierCV(LinearSVC(C=1.0, class_weight="balanced", random_state=42), cv=3)),
            ]),
        ),
    ]

    best_name = ""
    best_pipe: Pipeline | None = None
    best_macro_f1 = -1.0
    best_acc = -1.0

    print(f"Melatih kandidat intent model pada train={len(train_rows)}, validasi val={len(val_rows)}\n")
    print(f"{'Kandidat':<40} {'Val Acc':>10} {'Val Macro-F1':>14}")
    print("-" * 66)

    for name, pipe in candidates:
        pipe.fit(x_train, y_train)
        preds = pipe.predict(x_val)
        acc = accuracy_score(y_val, preds)
        macro_f1 = f1_score(y_val, preds, average="macro")
        print(f"{name:<40} {acc:>9.4f} {macro_f1:>13.4f}")
        if (macro_f1, acc) > (best_macro_f1, best_acc):
            best_macro_f1 = macro_f1
            best_acc = acc
            best_name = name
            best_pipe = pipe

    assert best_pipe is not None
    print("\n" + "=" * 66)
    print(f"Model terpilih: {best_name} (Val Acc={best_acc:.4f}, Val Macro-F1={best_macro_f1:.4f})")
    print("\nClassification Report (Validation Set):")
    print(classification_report(y_val, best_pipe.predict(x_val), digits=4))

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "name": best_name,
            "model_tag": "tfidf-hybrid-v1",
            "pipeline": best_pipe,
            "val_accuracy": round(float(best_acc), 4),
            "val_macro_f1": round(float(best_macro_f1), 4),
        },
        MODEL_PATH,
    )
    print(f"Model disimpan ke: {MODEL_PATH}")


if __name__ == "__main__":
    main()
