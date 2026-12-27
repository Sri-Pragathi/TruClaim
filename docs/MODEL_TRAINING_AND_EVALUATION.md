# TruClaim — Model Training, Versioning & Artifact Security

## 1. Controlled Training Workflow

- Training is restricted to Administrators via `POST /api/v1/ml/models/train` (`Permission.ADMIN_CONFIG_MANAGE`).
- Requires at least 5 hospitalization claims in the database.
- Uses fixed `random_state` (default `42`) for reproducibility.

## 2. Artifact Storage & Integrity

- Trained bundles (`model_name`, `version`, `feature_schema_version`, `feature_columns`, `preprocessor`, `model`, `training_stats`) are saved via `joblib` under gitignored `data/models/`.
- SHA-256 checksums are recorded in `ml_models.metrics_json` and verified by `load_verified_bundle()` before loading.
- Incompatible `feature_schema_version` or checksum mismatches fail safely (`503 model_artifact_unavailable`).

## 3. Evaluation Honesty Policy

- Without real-world ground-truth fraud labels, TruClaim records only unsupervised `training_stats` (`sample_count`, `flagged_outlier_count`, `contamination`, `decision_mean`, `decision_std`) and **never** fabricates supervised accuracy, precision, or recall metrics.
