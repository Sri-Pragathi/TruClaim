# TruClaim — System Architecture

## 1. Architectural Overview

TruClaim follows a modular, layered client-server architecture designed for clarity in an academic prototype while preserving clean boundaries for production scaling:

1. **Presentation Layer (Frontend):** React + TypeScript SPA with Tailwind CSS, Framer Motion, Recharts, and Cytoscape.js.
2. **API & Application Layer (Backend):** Python + Flask REST API with JWT authentication, RBAC middleware, request validation, and audit logging.
3. **Intelligence & Analytics Layer (Backend Services):**
   - Rule-Based FWA Engine
   - Supervised ML & Anomaly Detection Engine (Scikit-learn, Pandas, NumPy, SHAP)
   - Graph Fraud Engine (NetworkX)
   - Document Intelligence Pipeline (OCR + structured extraction)
   - AI Investigation Copilot Service (authorized context assembly + LLM adapter)
4. **Persistence & Storage Layer:**
   - Relational Database via SQLAlchemy (SQLite for development; PostgreSQL for production).
   - Local/Object Document Storage for immutable original uploads.
   - Versioned Model Registry (local artifact store with metadata in DB).

---

## 2. High-Level Component Diagram

```mermaid
flowchart TB
    subgraph Client["Frontend (React + TypeScript)"]
        UI_Auth["Login Experience"]
        UI_Admin["Admin Dashboard"]
        UI_Inv["Investigator Dashboard"]
        UI_WS["Claim Investigation Workspace"]
        UI_Net["Cytoscape.js Network Explorer"]
        UI_Copilot["Floating AI Copilot"]
    end

    subgraph API["Flask API & Security Layer"]
        Auth["JWT Auth & RBAC Middleware"]
        ClaimsAPI["Claims & Investigations API"]
        DocsAPI["Document Upload & Verification API"]
        AIAPI["AI Detection & Risk API"]
        GraphAPI["Network Graph API"]
        CopilotAPI["Copilot & Reports API"]
        Audit["Audit Logging Service"]
    end

    subgraph Engines["Intelligence Engines"]
        Rules["Rule-Based FWA Engine"]
        ML["ML & Anomaly Engine (Sklearn / SHAP)"]
        Graph["Graph Engine (NetworkX)"]
        OCR["Document Intelligence (OCR + Extractor)"]
        LLM["LLM Provider Adapter (Phase 17)"]
    end

    subgraph Data["Data & Storage"]
        DB[("SQLAlchemy DB (SQLite -> PostgreSQL)")]
        Files[("Immutable Document Store")]
        Models[("Versioned ML Artifacts")]
    end

    Client -->|"HTTPS / JSON + JWT"| API
    Auth --> DB
    ClaimsAPI --> DB
    ClaimsAPI --> Audit
    DocsAPI --> OCR
    DocsAPI --> Files
    DocsAPI --> DB
    AIAPI --> Rules
    AIAPI --> ML
    AIAPI --> Models
    AIAPI --> DB
    GraphAPI --> Graph
    GraphAPI --> DB
    CopilotAPI --> LLM
    CopilotAPI --> DB
    Audit --> DB
```

---

## 3. Core Data Flows

### 3.1 Claim Ingestion & Multi-Engine Risk Assessment
1. A hospitalization claim is ingested (synthetic batch or API/UI submission) and persisted in the database.
2. **Rule Engine** evaluates deterministic hospitalization FWA rules and emits rule hit records with severity and evidence pointers.
3. **Feature Engineering Pipeline** computes claim, provider, and temporal features.
4. **ML & Anomaly Engines** produce predictions, anomaly scores, and SHAP feature attributions using the active versioned model.
5. **Graph Engine** updates/queries the entity graph (patient, provider, shared identifiers, claim links) and emits structural indicators.
6. **Risk Aggregator** combines individual engine outputs into an explainable overall score and category (`Low`, `Medium`, `High`, `Critical`), storing both the aggregate assessment and each engine's raw signals.

### 3.2 Document Intelligence & Cross-Checking
1. Investigator or intake uploads a hospitalization document (e.g., itemized bill, discharge summary).
2. Backend validates file type, size, and integrity, stores the original file immutably, and records an audit event.
3. OCR extracts text with per-block confidence scores; structured extraction maps patient, provider, admission/discharge, and billing items.
4. Cross-document comparator checks extracted values against structured claim fields and flags discrepancies (respecting low-OCR-confidence safeguards).
5. Investigator views the original document alongside extracted data and can manually verify or correct fields (logged in audit history).

### 3.3 Investigation & Copilot Flow
1. Claim is assigned to an Investigator.
2. Investigator opens the **Claim Investigation Workspace** (`Overview`, `AI Detection`, `Documents`, `Network`, `Findings`).
3. Every status change, note, evidence attachment, and escalation is recorded in the investigation timeline and audit log.
4. When invoking the **AI Copilot**, the backend assembles only the authorized claim context, attaches verified facts vs. AI hypotheses labels, and logs the interaction.

---

## 4. Integration & Deployment Boundaries

- **Frontend ↔ Backend:** JSON over HTTPS/HTTP (CORS-restricted, JWT Bearer token in `Authorization` header).
- **Database Abstraction:** All queries go through SQLAlchemy models and session management; no SQLite-specific raw SQL so PostgreSQL migration in Phase 20 remains seamless.
- **External LLM APIs:** Isolated behind an adapter interface in Phase 17, configured via environment variables.
- **No Premature External Connections:** Phase 0 defines these boundaries without provisioning databases, keys, or external services.
