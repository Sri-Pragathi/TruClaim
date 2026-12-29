# TruClaim — End-to-End Test Plan (Phase 24)

## Objective
Validate the complete integrated TruClaim application across Phases 0–23 using automated backend Pytest integration suites, frontend Vitest/RTL suites, TypeScript compilation, Vite production builds, isolated Alembic migration checks, and dependency vulnerability audits.

## Workflow Coverage Matrix
| Area | Workflows Verified | Test Suites |
| --- | --- | --- |
| Authentication & RBAC | Registration, login, JWT expiry/revocation, logout, Admin/Investigator role guards, final-admin protection | `test_auth.py`, `test_rbac.py`, `test_e2e_integration.py` |
| Claims Management | Creation, editing, search/filter/sort/pagination, status transitions, investigator assignment | `test_claims.py`, `test_e2e_integration.py` |
| Fraud Detection & Unified Intelligence | Rules, Isolation Forest ML + SHAP, NetworkX graph, Unified 6-source aggregation, overlap dampening, version comparison | `test_rules_engine.py`, `test_anomaly_ml.py`, `test_graph_network.py`, `test_unified_intelligence.py` |
| Document Intelligence & AI Copilot | PDF/image upload, magic-byte validation, OCR, Gemini privacy gate, cross-doc comparison, grounded Copilot & prompt-injection guard | `test_document_intelligence.py`, `test_copilot.py`, `test_security_hardening.py` |
| Investigations & Case Intelligence | Lifecycle, evidence SHA-256, findings, notes, multi-claim case linking, correlations, Cytoscape explorer, case risk, PDF/CSV/XLSX | `test_investigation_workflow.py`, `test_case_intelligence.py` |
| Dashboards, Predictive, Reports & Notifications | Admin/Investigator dashboards, predictive trends, emerging patterns, priority queue, model governance, PDF/CSV/XLSX reports, SSE/polling | `test_admin_dashboard.py`, `test_investigator_dashboard.py`, `test_predictive_intelligence.py`, `test_reporting_centre.py`, `test_notifications.py` |
| Frontend Routing & UI | Route guards, `React.lazy` code-split routes, design system, dashboards, workspace panels | `App.routing.test.tsx`, 21 Vitest component/page suites |
