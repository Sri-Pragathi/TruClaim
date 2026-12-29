# TruClaim

**Intelligence. Integrity. Trust.**

TruClaim is an AI-powered Healthcare Insurance Fraud, Waste, and Abuse (FWA) Detection System focused exclusively on **hospitalization insurance claims**. It combines deterministic rules, supervised machine learning, unsupervised anomaly detection, graph-based network analysis, document intelligence, and an explainable AI Investigation Copilot to assist human investigators in making defensible decisions.

---

## Project Objectives

- Identify suspicious hospitalization insurance claims using a transparent four-engine detection architecture.
- Provide explainable risk assessments (`Low`, `Medium`, `High`, `Critical`) with individual engine signals and supporting evidence—never treating AI flags or graph links as standalone proof of fraud.
- Extract, cross-check, and verify hospitalization documents (bills, discharge summaries) while preserving originals and audit trails.
- Empower **Admins** and **Investigators** through role-enforced, enterprise-grade dashboards and a unified Claim Investigation Workspace.

---

## Technology Overview

- **Frontend:** React, TypeScript, Tailwind CSS, Framer Motion, Recharts, Cytoscape.js
- **Backend:** Python, Flask, SQLAlchemy, JWT, bcrypt
- **Database:** SQLite (initial development) → PostgreSQL (production target)
- **AI / Data Science:** Scikit-learn, Pandas, NumPy, SHAP, NetworkX
- **Document Intelligence:** PaddleOCR or Tesseract (evaluated in Phase 13)
- **Testing:** Pytest + frontend unit/integration testing

---

## Documentation Index

| Document | Description |
| --- | --- |
| [Master Project Specification](docs/MASTER_PROJECT_SPECIFICATION.md) | Product identity, roles, functional requirements, and assumptions |
| [System Architecture](docs/SYSTEM_ARCHITECTURE.md) | Layered architecture, component diagram, and core data flows |
| [Technology Stack](docs/TECHNOLOGY_STACK.md) | Selected technologies, rationale, and dependency policy |
| [Database Design](docs/DATABASE_DESIGN.md) | Preliminary entities, ER diagram, and PostgreSQL portability |
| [UI/UX Design Specification](docs/UI_UX_DESIGN_SPECIFICATION.md) | Approved branding, login, dashboards, and workspace specs |
| [AI & ML Architecture](docs/AI_ML_ARCHITECTURE.md) | 4-engine detection, explainability, OCR, Copilot, and data strategy |
| [Security & Testing Standards](docs/SECURITY_AND_TESTING_STANDARDS.md) | Mandatory security, privacy, and QA requirements |
| [Development Roadmap](docs/DEVELOPMENT_ROADMAP.md) | Phases 0–20 with features, dependencies, tests, and acceptance criteria |
| [GitHub Workflow](docs/GITHUB_WORKFLOW.md) | Mandatory 11-step phase workflow and commit standards |
| [Changelog](docs/CHANGELOG.md) | Project milestone and release history |

---

## Current Development Status

- **Current Phase:** **Phases 0–25 Complete (Release Candidate)** — Platform-independent deployment artifacts, production configuration templates, and release documentation are ready (see [Deployment Guide](docs/DEPLOYMENT_GUIDE.md), [Release Notes](docs/RELEASE_NOTES.md), and [Changelog](docs/CHANGELOG.md)).
