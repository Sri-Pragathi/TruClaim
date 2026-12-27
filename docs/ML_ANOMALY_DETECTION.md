# TruClaim — Machine Learning & Anomaly Detection

Implemented in `backend/app/engines/anomaly/` and `backend/app/services/anomaly_service.py`.

## 1. Unsupervised Isolation Forest Architecture

Because CMS DE-SynPUF and early synthetic datasets do not contain real-world confirmed fraud labels, TruClaim uses **unsupervised anomaly detection (`IsolationForest`)** rather than a supervised fraud classifier.

- **Pipeline:** `SimpleImputer(strategy="median")` → `StandardScaler()` → `IsolationForest(n_estimators=150, contamination=0.1, random_state=42)`.
- **Score Normalization:** `decision_function(X)` is mapped monotonically onto `[0.00, 100.00]` via a centered sigmoid (`decision == 0.0` → `50.0`).
- **Classification Thresholds:**
  - `< 50.00` → `Normal Pattern` (`Low`)
  - `50.00 – 74.99` → `Moderately Anomalous` (`Medium`)
  - `>= 75.00` → `Highly Anomalous` (`High`)

## 2. Explainability (SHAP) & Limitations

- Uses `shap.TreeExplainer(model)` on scaled feature vectors to surface the top 5 contributing features with observed values (with a standardized z-score fallback if `TreeExplainer` fails on an edge case).
- **Mandatory Integrity Limitations:**
  - Anomaly scores measure statistical deviation from training claims and **never** represent fraud probability.
  - Feature contributions describe Isolation Forest split behavior and do not establish causation or confirmed fraud.
  - Model outputs never automatically reject, approve, or close claims.
