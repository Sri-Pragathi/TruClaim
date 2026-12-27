"""Unsupervised Isolation Forest anomaly detection & SHAP explainability package."""

from app.engines.anomaly.features import (
    FEATURE_COLUMNS,
    FEATURE_DESCRIPTIONS,
    FEATURE_SCHEMA_VERSION,
    build_feature_dataframe,
    extract_claim_feature_dict,
)
from app.engines.anomaly.model import (
    AnomalyPrediction,
    classify_anomaly_score,
    load_verified_bundle,
    score_and_explain_claim,
    train_isolation_forest_bundle,
)

__all__ = [
    "AnomalyPrediction",
    "FEATURE_COLUMNS",
    "FEATURE_DESCRIPTIONS",
    "FEATURE_SCHEMA_VERSION",
    "build_feature_dataframe",
    "classify_anomaly_score",
    "extract_claim_feature_dict",
    "load_verified_bundle",
    "score_and_explain_claim",
    "train_isolation_forest_bundle",
]
