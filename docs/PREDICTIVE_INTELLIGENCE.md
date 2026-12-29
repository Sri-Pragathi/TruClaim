# TruClaim — Predictive Intelligence, Pattern Discovery & Model Governance (Phase 22)

## Overview
Phase 22 adds predictive claim-risk trend analysis, provider/hospital behavioural profiling, deduplicated emerging pattern discovery, transparent investigation prioritization, grounded Gemini predictive narratives, and Admin ML model governance.

## Data Integrity & Non-Fabrication Rules
- Statistical anomaly scores (Isolation Forest) and historical risk trends are **never** presented as calibrated fraud probabilities.
- CMS DE-SynPUF contains no verified fraud labels; supervised fraud classification is not fabricated.
- Provider and hospital behavioural profiles include sample-size warnings (`< 5 claims`) and never label an entity fraudulent from statistical deviation alone.

## EmergingPattern Model (`c286b96045c0`)
- Deduplicates discovered patterns via `pattern_uid` across categories (`repeated_billing_combination`, `provider_patient_cluster`, `financial_behaviour`, `document_inconsistency`, `network_structure`).
- Supports human review (`unverified`, `verified`, `dismissed`) with `AuditLog` tracking.

## Transparent Investigation Prioritization
- Ranks authorized claims/cases using unified/rule risk score, active cross-claim correlations, open document inconsistencies, and investigation priority/overdue status without auto-assigning investigators or making claim decisions.
