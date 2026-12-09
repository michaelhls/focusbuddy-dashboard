"""Muat model scikit-learn dan prediksi satu window.

Format file yang dibaca (models/classifier.joblib), dibuat oleh tim ML:
    joblib.dump({"model": pipeline, "features": FEATURES, "note": "..."}, path)
Estimator biasa (tanpa dict) juga diterima; urutan fitur lalu diambil dari
`feature_names_in_` atau config.FEATURES.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from .config import CLASSES, FEATURES

DEFAULT_MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "classifier.joblib"


@dataclass
class LoadedModel:
    estimator: object
    features: list[str]
    note: str = ""

    def predict(self, rows: pd.DataFrame) -> pd.DataFrame:
        """Kembalikan kolom label, confidence, dan p_<KELAS> untuk tiap baris."""
        X = rows[self.features]
        out = pd.DataFrame(index=rows.index)
        if hasattr(self.estimator, "predict_proba"):
            proba = self.estimator.predict_proba(X)
            classes = [str(c) for c in self.estimator.classes_]
            for cls in CLASSES:
                out[f"p_{cls}"] = proba[:, classes.index(cls)] if cls in classes else 0.0
            out["label"] = [classes[i] for i in proba.argmax(axis=1)]
            out["confidence"] = proba.max(axis=1)
        else:
            out["label"] = [str(v) for v in self.estimator.predict(X)]
            out["confidence"] = float("nan")
            for cls in CLASSES:
                out[f"p_{cls}"] = (out["label"] == cls).astype(float)
        return out


def load_model(path: str | Path = DEFAULT_MODEL_PATH) -> LoadedModel | None:
    path = Path(path)
    if not path.exists():
        return None
    import joblib

    obj = joblib.load(path)
    if isinstance(obj, dict):
        return LoadedModel(obj["model"], list(obj.get("features", FEATURES)), obj.get("note", ""))
    features = list(getattr(obj, "feature_names_in_", FEATURES))
    return LoadedModel(obj, features)
