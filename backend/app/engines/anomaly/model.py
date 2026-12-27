"""Isolation Forest anomaly detection model, artifact security, and SHAP explainability."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import math
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import shap
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from app.engines.anomaly.features import (
    FEATURE_COLUMNS,
    FEATURE_DESCRIPTIONS,
    FEATURE_SCHEMA_VERSION,
)

REPO_ROOT = Path(__file__).resolve().parents[4]
DEFAULT_MODELS_DIR = REPO_ROOT / "data" / "models"


@dataclass(frozen=True)
class AnomalyPrediction:
    """Structured Isolation Forest prediction with SHAP feature explanations."""

    anomaly_score: float
    raw_decision_score: float
    anomaly_classification: str
    severity: str
    model_name: str
    model_version: str
    feature_schema_version: str
    explanation_method: str
    explanation_summary: str
    limitations_note: str
    top_contributing_features: list[dict[str, Any]]


def compute_file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _normalize_decision_score(decision_val: float) -> float:
    """
    Map IsolationForest decision_function (negative = more anomalous)
    monotonically onto [0.0, 100.0] where 50.0 is the decision boundary (0.0).
    """
    # Sigmoid centered at decision_val == 0.0; negative decision -> > 50.
    scaled = max(-10.0, min(10.0, -decision_val * 8.0))
    prob_like = 1.0 / (1.0 + math.exp(-scaled))
    return round(prob_like * 100.0, 2)


def classify_anomaly_score(score: float) -> tuple[str, str]:
    """Return (anomaly_classification, severity) for a 0-100 anomaly score."""
    if score >= 75.0:
        return "Highly Anomalous", "High"
    if score >= 50.0:
        return "Moderately Anomalous", "Medium"
    return "Normal Pattern", "Low"


def train_isolation_forest_bundle(
    df: pd.DataFrame,
    *,
    contamination: float = 0.1,
    n_estimators: int = 150,
    random_state: int = 42,
    model_name: str = "inpatient_isolation_forest",
    version: str | None = None,
    models_dir: Path | None = None,
) -> dict[str, Any]:
    """Train preprocessing + IsolationForest pipeline and persist safely."""
    if len(df) < 5:
        raise ValueError("At least 5 hospitalization claims are required to train Isolation Forest.")

    X = df[list(FEATURE_COLUMNS)].astype(float)
    preprocessor = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )
    X_scaled = preprocessor.fit_transform(X)

    model = IsolationForest(
        n_estimators=n_estimators,
        contamination=contamination,
        random_state=random_state,
    )
    model.fit(X_scaled)

    decision_vals = model.decision_function(X_scaled)
    raw_preds = model.predict(X_scaled)
    anomaly_count = int(np.sum(raw_preds == -1))

    resolved_version = version or datetime.now(timezone.utc).strftime("v%Y%m%d%H%M%S")
    target_dir = models_dir or DEFAULT_MODELS_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    artifact_path = (target_dir / f"{model_name}_{resolved_version}.joblib").resolve()

    bundle = {
        "model_name": model_name,
        "version": resolved_version,
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "feature_columns": list(FEATURE_COLUMNS),
        "preprocessor": preprocessor,
        "model": model,
        "training_stats": {
            "sample_count": int(len(X)),
            "flagged_outlier_count": anomaly_count,
            "contamination": contamination,
            "n_estimators": n_estimators,
            "random_state": random_state,
            "decision_mean": round(float(np.mean(decision_vals)), 6),
            "decision_std": round(float(np.std(decision_vals)), 6),
        },
    }
    joblib.dump(bundle, artifact_path)
    artifact_sha256 = compute_file_sha256(artifact_path)

    return {
        "model_name": model_name,
        "version": resolved_version,
        "algorithm": "IsolationForest",
        "artifact_path": str(artifact_path),
        "artifact_sha256": artifact_sha256,
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "training_stats": bundle["training_stats"],
    }


def load_verified_bundle(
    *,
    artifact_path: Path,
    expected_sha256: str | None = None,
) -> dict[str, Any]:
    """Load a persisted model bundle after verifying path and SHA-256 integrity."""
    resolved = artifact_path.resolve()
    if not resolved.exists() or not resolved.is_file():
        raise FileNotFoundError(f"Model artifact not found: {resolved}")
    if expected_sha256:
        actual_sha = compute_file_sha256(resolved)
        if actual_sha != expected_sha256:
            raise ValueError("Model artifact checksum verification failed.")

    bundle: dict[str, Any] = joblib.load(resolved)
    if bundle.get("feature_schema_version") != FEATURE_SCHEMA_VERSION:
        raise ValueError("Incompatible feature schema version in model artifact.")
    return bundle


def score_and_explain_claim(
    *,
    bundle: dict[str, Any],
    feature_row: dict[str, float],
) -> AnomalyPrediction:
    """Score a single claim feature dict and compute SHAP feature attributions."""
    cols: list[str] = bundle["feature_columns"]
    df = pd.DataFrame([feature_row], columns=cols).fillna(0.0).astype(float)

    preprocessor: Pipeline = bundle["preprocessor"]
    model: IsolationForest = bundle["model"]

    X_scaled = preprocessor.transform(df)
    raw_decision = float(model.decision_function(X_scaled)[0])
    anomaly_score = _normalize_decision_score(raw_decision)
    classification, severity = classify_anomaly_score(anomaly_score)

    explanation_method = "SHAP TreeExplainer"
    contributions: list[dict[str, Any]] = []

    try:
        explainer = shap.TreeExplainer(model)
        shap_vals = explainer.shap_values(X_scaled)
        # TreeExplainer returns shape (1, n_features)
        vals = np.asarray(shap_vals)[0]
        for idx, col in enumerate(cols):
            # More negative SHAP on IsolationForest decision_function pushes toward anomaly.
            impact = float(-vals[idx])
            contributions.append(
                {
                    "feature": col,
                    "description": FEATURE_DESCRIPTIONS.get(col, col),
                    "observed_value": round(float(feature_row.get(col, 0.0)), 4),
                    "shap_impact": round(impact, 4),
                    "abs_impact": abs(impact),
                }
            )
    except Exception:
        explanation_method = "Standardized Z-Score Fallback"
        for idx, col in enumerate(cols):
            z_val = float(X_scaled[0, idx])
            contributions.append(
                {
                    "feature": col,
                    "description": FEATURE_DESCRIPTIONS.get(col, col),
                    "observed_value": round(float(feature_row.get(col, 0.0)), 4),
                    "shap_impact": round(abs(z_val), 4),
                    "abs_impact": abs(z_val),
                }
            )

    contributions.sort(key=lambda c: c["abs_impact"], reverse=True)
    top_features = [
        {
            "feature": c["feature"],
            "description": c["description"],
            "observed_value": c["observed_value"],
            "contribution": c["shap_impact"],
        }
        for c in contributions[:5]
    ]

    top_names = ", ".join(f["feature"] for f in top_features[:3])
    summary = (
        f"Isolation Forest classified this claim as '{classification}' "
        f"(anomaly score {anomaly_score:.2f}/100, model {bundle['version']}). "
        f"Primary contributing features: {top_names}."
    )
    limitations = (
        "Unsupervised anomaly scores measure statistical deviation from training claims "
        "and do not represent fraud probability. Feature contributions describe model "
        "split behavior and do not establish causation or confirmed fraud."
    )

    return AnomalyPrediction(
        anomaly_score=anomaly_score,
        raw_decision_score=round(raw_decision, 6),
        anomaly_classification=classification,
        severity=severity,
        model_name=str(bundle["model_name"]),
        model_version=str(bundle["version"]),
        feature_schema_version=str(bundle["feature_schema_version"]),
        explanation_method=explanation_method,
        explanation_summary=summary,
        limitations_note=limitations,
        top_contributing_features=top_features,
    )
