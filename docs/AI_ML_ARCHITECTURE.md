# TruClaim — AI & ML Architecture

## 1. Multi-Engine Detection Philosophy

TruClaim uses a **four-engine hybrid detection architecture** for hospitalization insurance claims. Each engine produces independent, auditable signals that are preserved separately and aggregated transparently:

1. **Never treat a single flag or suspicious graph link as proof of fraud.**
2. **Never confuse model confidence with fraud probability.**
3. **Always expose human-readable explanations and evidence references.**

---

## 2. The Four Detection Engines

### 2.1 Engine A — Rule-Based FWA Detection
Deterministic, domain-engineered rules tailored to hospitalization claims:
- **Duplicate Billing:** Identical or near-identical claim/line-item submissions for the same patient, provider, and overlapping admission dates.
- **Unusual Billing Amounts:** Line-item or total billed charges exceeding expected DRG/procedure benchmarks.
- **Upcoding Indicators:** Diagnosis/procedure severity mismatches or unusually high-acuity billing patterns relative to length of stay and treatment items.
- **Unbundling Indicators:** Splitting bundled inpatient surgical or diagnostic procedures into separate billable line items.
- **Excessive Utilization:** Abnormally long length of stay (LOS), repeated readmissions, or high-frequency ancillary services.
- **Diagnosis & Procedure Inconsistencies:** Clinical incompatibility between primary diagnosis codes, procedures, and patient demographics.

### 2.2 Engine B — Supervised Machine Learning
- **Feature Engineering:** Tabular features derived via Pandas/NumPy (e.g., billed-to-expected ratio, LOS z-score, provider claim velocity, procedure count, weekend/holiday admission flags).
- **Modeling:** Scikit-learn supervised classifiers (e.g., Random Forest, Gradient Boosting, Logistic Regression baseline) trained on labeled synthetic/augmented hospitalization datasets.
- **Validation & Versioning:** Train/validation/test splits with stratified evaluation (Precision, Recall, F1, PR-AUC, ROC-AUC), stored in the `ml_models` registry with version metadata.
- **Explainability:** **SHAP** values computed per prediction to surface top contributing features in plain language.

### 2.3 Engine C — Unsupervised Anomaly Detection
- **Purpose:** Catch novel or unlabeled abnormal billing and utilization patterns.
- **Algorithms:** Isolation Forest (Scikit-learn) and statistical/robust z-score baselines for:
  - Unusual claim amounts.
  - Unusual provider billing behavior over time.
  - Abnormal itemized utilization patterns.
- **Output:** Normalized anomaly score + top deviating dimensions.

### 2.4 Engine D — Graph-Based Fraud Analysis
- **Backend:** **NetworkX** graph constructed over `Patient`, `Provider`, `Claim`, and shared identifier nodes.
- **Frontend:** **Cytoscape.js** interactive exploration.
- **Signals:**
  - Dense patient-provider loops or unusual referral/shared-entity clusters.
  - Provider-provider shared identifiers (addresses, contacts, billing entities in synthetic data).
  - Repeated high-risk billing relationships.
  - Centrality, connected-component, and community anomalies.
- **Constraint:** Graph indicators highlight *relationships to investigate*, never standalone proof of fraud.

---

## 3. Explainable Risk Classification & Aggregation

- **Risk Categories:** `Low`, `Medium`, `High`, `Critical`.
- **Configurable Aggregation:**
  - Combines normalized signals from Engines A, B, C, and D using Admin-configurable, validated weights and severity overrides (e.g., critical deterministic rule hits).
  - Stores both the `overall_score` / `risk_category` and every individual `detection_signals` record.
- **Required Assessment Payload:**
  - `overall_score` and `risk_category`
  - `model_confidence` (explicitly distinguished from fraud probability)
  - Individual engine signals with severity and explanation
  - Supporting evidence references (claim fields, document IDs, graph edges)

---

## 4. Document Intelligence Pipeline

- **OCR:** PaddleOCR or Tesseract (benchmarked in Phase 13).
- **Structured Extraction:** Extracts patient info, provider info, admission/discharge dates, and itemized treatments/bills.
- **Cross-Document Inconsistency Detection:** Compares extracted document fields against submitted claim records and across multiple uploaded documents.
- **Confidence & Safety Guardrail:**
  - Every extracted field carries an OCR confidence score.
  - **Low-confidence OCR results must not independently trigger severe (`High`/`Critical`) fraud assessments.**
  - Original documents and manual investigator corrections are preserved with full audit history.

---

## 5. AI Investigation Copilot

- **Capabilities:** Claim summaries, risk explanations, document comparisons, evidence summaries, investigation Q&A, network relationship explanations, and investigation report drafting.
- **Output Categories (Must Be Explicitly Separated):**
  1. **Verified Facts:** Directly traceable to actual claim records, uploaded documents, or validated system evidence.
  2. **AI-Generated Hypotheses:** Clearly labelled analytical interpretations that require investigator verification.
  3. **Recommendations:** Advisory suggestions for next steps, not automatic decisions.
- **AI Integrity & Guardrails:**
  - **Integrity Rule:** "The AI must never invent facts, fabricate evidence, or present unverified assumptions as confirmed findings."
  - The AI must disclose when information is missing, uncertain, or insufficient.
  - Investigators retain responsibility for investigation conclusions and claim-related decisions.
  - Strictly scoped to data the requesting user is authorized to access.
  - External LLM API integration is introduced only in Phase 17 via an environment-configured adapter (no keys in Phase 0).

---

## 6. Data Strategy

- **Public Dataset Candidate:** **CMS DE-SynPUF** (inpatient/hospitalization claims) will be evaluated in Phase 9 for field availability, suitability, documentation, licensing, and limitations. It is **not** assumed to contain confirmed fraud labels.
- **Synthetic Hospitalization Data:** Generated to cover normal claims, duplicate billing, unusual amounts, provider anomalies, document inconsistencies, and suspicious network patterns.
- **Zero Real PII/PHI:** Only synthetic or public de-identified data is permitted.
