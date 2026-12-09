"""Contoh training + format file model yang dibaca dashboard & inference service.

Pakai sebagai template oleh tim ML. Poin penting:
- split per SESI (bukan acak per baris), supaya window yang mirip tidak bocor ke data test
- simpan {"model", "features", "note"} ke models/classifier.joblib

    python tools/train_example.py data/dataset_asli.csv
    python tools/train_example.py            # pakai data contoh sintetis
"""

from __future__ import annotations

import sys
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.pipeline import make_pipeline

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from focusbuddy.config import CLASSES, FEATURES  # noqa: E402

DEMO = ROOT / "data" / "demo_synthetic_dev_only.csv"
OUT = ROOT / "models" / "classifier.joblib"


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEMO
    df = pd.read_csv(path)
    synthetic = path.resolve() == DEMO.resolve()

    # Per kelas: sepertiga sesi terakhir jadi data test
    test_sessions: list[str] = []
    for cls in CLASSES:
        sessions = sorted(df.loc[df["label"] == cls, "session_id"].unique())
        test_sessions += sessions[-max(1, len(sessions) // 3):]
    test = df["session_id"].isin(test_sessions)

    model = make_pipeline(
        SimpleImputer(strategy="median"),
        RandomForestClassifier(n_estimators=200, max_depth=6, random_state=0),
    )
    model.fit(df.loc[~test, FEATURES], df.loc[~test, "label"])
    pred = model.predict(df.loc[test, FEATURES])

    y = df.loc[test, "label"]
    print(f"Train {int((~test).sum())} window, test {int(test.sum())} window ({len(test_sessions)} sesi)")
    print(f"Accuracy: {accuracy_score(y, pred):.3f}")
    print(classification_report(y, pred, labels=CLASSES, digits=3))
    print("Confusion matrix (baris = asli, kolom = prediksi):", CLASSES)
    print(confusion_matrix(y, pred, labels=CLASSES))

    OUT.parent.mkdir(exist_ok=True)
    note = "contoh, dilatih dari data sintetis" if synthetic else f"dilatih dari {path.name}"
    joblib.dump({"model": model, "features": FEATURES, "note": note}, OUT)
    print(f"Model disimpan -> {OUT}")


if __name__ == "__main__":
    main()
