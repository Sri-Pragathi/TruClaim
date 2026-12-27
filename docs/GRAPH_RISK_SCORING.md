# TruClaim — Graph Risk Scoring Methodology

**Phase:** 12 (Graph-Based Fraud Network Analysis)
**Implementation:** `backend/app/engines/graph/schema.py`, `analyzer.py`

## 1. Risk Categories
Each `GraphNetworkFinding` maps its `0–100` `network_score` to TruClaim's four standard risk categories via `classify_network_score`:

- **Low:** `< 40.0`
- **Medium:** `40.0 – 64.99`
- **High:** `65.0 – 84.99`
- **Critical:** `>= 85.0`

## 2. Separation from Rules & ML Anomaly Engines
- **Phase 10 Rule Signals** (`engine_type="rule"`), **Phase 11 ML Anomaly Assessments** (`engine_type="anomaly"`), and **Phase 12 Graph Network Findings** (`graph_network_findings`) are stored and displayed separately.
- Network scores are not blindly added to rule or ML scores, preventing double-counting of correlated claim volume indicators.
- Every finding preserves `observed_value`, `threshold_value`, `supporting_evidence`, and an explicit disclaimer that graph connectivity is an investigative lead only.
