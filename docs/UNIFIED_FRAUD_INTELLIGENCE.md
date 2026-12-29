# TruClaim — Unified Fraud Intelligence, Explainability & Decision Support (Phase 20)

## Overview
Phase 20 introduces an evidence-aware orchestration layer (`unified_intelligence_service.py`) that consolidates signals from six TruClaim intelligence sources without replacing or duplicating existing engines:
1. Rule-Based FWA Detection (`rules`, default weight `0.30`)
2. ML Anomaly Detection / Isolation Forest (`ml_anomaly`, default weight `0.22`)
3. Graph Fraud Network Analysis (`graph`, default weight `0.18`)
4. Document OCR & Cross-Document Intelligence (`document_ocr`, default weight `0.15`)
5. Claim & Hospitalization Data Validation (`data_validation`, default weight `0.08`)
6. Historical Investigation Findings & Evidence (`investigation_history`, default weight `0.07`)

## Aggregation & Anti-Double-Counting Methodology (`unified-v1.0`)
- **Missing / Failed Engines:** Unrun or failed engines are excluded from the normalization denominator (`available_weight_sum`) rather than being treated as zero risk. Coverage confidence (`available_weight_sum / total_weight_sum`) explicitly communicates data completeness and is never presented as fraud probability.
- **Overlap Dampening:** Findings sharing the same underlying `evidence_key` across engines are merged/corroborated with `overlap_dampening` (default `0.15`) so correlated signals are not double-counted.
- **Partial Assessment Resilience:** Individual engine exceptions are captured in `engine_failures` and surfaced in reliability limitations while still producing a partial assessment.

## Explainability & Integrity Guardrails
- Every assessment separates **Verified Facts** (with database record citations), **AI-Generated Hypotheses** (explicitly uncertain investigative leads), and **Recommendations** (advisory investigator actions).
- Optional Gemini narrative generation uses the existing `GeminiProvider` adapter and `CopilotStructuredResponse` schema, falling back safely to deterministic grounded explanations when unconfigured or unavailable.
- Investigators retain full responsibility for conclusions and claim decisions; the system never declares fraud or rejects claims automatically.

## Versioning, Auditability & Admin Governance
- Assessments are append-only (`UnifiedIntelligenceAssessment` with per-claim `assessment_version`) and support version-to-version comparison (`/intelligence/compare`).
- Admins manage normalized weights, category thresholds, and rollbacks via `IntelligenceConfig` (`/api/v1/admin/intelligence/config`), with full `AuditLog` traceability.
