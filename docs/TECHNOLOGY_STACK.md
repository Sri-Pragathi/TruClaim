# TruClaim — Technology Stack

## 1. Stack Summary

| Layer | Selected Technologies |
| --- | --- |
| **Frontend** | React, TypeScript, Tailwind CSS, Framer Motion, Recharts, Cytoscape.js |
| **Backend** | Python (3.12), Flask, SQLAlchemy, JWT (`PyJWT` / `Flask-JWT-Extended`), `bcrypt` |
| **Database** | SQLite (initial development), PostgreSQL (production target via SQLAlchemy) |
| **AI & Data Science** | Scikit-learn, Pandas, NumPy, SHAP, NetworkX |
| **Document Intelligence** | PaddleOCR or Tesseract (to be benchmarked in Phase 13) |
| **Testing** | Pytest (backend), React/TypeScript unit & integration testing tools (e.g., Vitest + React Testing Library, finalized in Phase 1) |

---

## 2. Technology Rationale

### 2.1 Frontend
- **React + TypeScript:** Strong component modularity, type safety across complex claim/risk/graph payloads, and wide ecosystem support.
- **Tailwind CSS:** Rapid, consistent implementation of the approved *Golden Intelligence + Blue Horizon* design tokens (Midnight Navy, Antique Gold, Corporate Blue, Sora/Inter typography).
- **Framer Motion:** Smooth, controlled micro-interactions, particle/card transitions on the Executive Split login, and workspace tab/panel transitions.
- **Recharts:** Clean, responsive, declarative charts for Admin and Investigator analytics (risk distribution, claim trends, model metrics).
- **Cytoscape.js:** Purpose-built interactive graph visualization supporting node/edge styling, clustering, pan/zoom, and relationship inspection for Fraud Network Intelligence.

### 2.2 Backend
- **Python + Flask:** Lightweight, explicit, and ideal for integrating Python-native ML, SHAP, NetworkX, and OCR libraries directly within backend services without cross-language friction.
- **SQLAlchemy:** Clean ORM and database abstraction layer enabling SQLite during early phases and smooth migration to PostgreSQL in Phase 20.
- **JWT + bcrypt:** Industry-standard stateless API authentication paired with salted, adaptive password hashing.

### 2.3 AI, Data Science & Graph
- **Pandas & NumPy:** Efficient tabular claim preprocessing, aggregation, and feature engineering.
- **Scikit-learn:** Proven algorithms for supervised classification and unsupervised anomaly detection (e.g., Isolation Forest), plus pipeline serialization and metrics.
- **SHAP:** Model-agnostic and tree-optimized local/global feature attributions for explainable AI risk cards.
- **NetworkX:** Flexible Python graph library for constructing patient-provider-claim networks, computing centrality/connected components, and detecting structural anomalies.

### 2.4 Document Intelligence
- **PaddleOCR / Tesseract:** Both are open-source OCR engines capable of extracting text and confidence scores from scanned hospitalization bills and discharge summaries. Final selection will occur in Phase 13 based on accuracy, confidence calibration, and Windows/Linux deployment footprint.

### 2.5 Testing & Quality
- **Pytest:** Standard Python testing framework for unit, API, RBAC, and ML pipeline tests.
- **Frontend Testing:** Vitest + React Testing Library (recommended; to be confirmed in Phase 1) for component, hook, and role-guard tests.

---

## 3. Dependency Policy

- **No Phase 0 Installations:** No packages are installed in Phase 0.
- **Minimalism:** Do not introduce unnecessary dependencies; every added library must map to a documented requirement.
- **Pinning:** All Python (`requirements.txt` / `pyproject.toml`) and Node (`package.json` / lockfile) dependencies will be version-pinned starting in Phase 1.
