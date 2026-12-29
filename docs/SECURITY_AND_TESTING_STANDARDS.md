# TruClaim — Security and Testing Standards

## 1. Security & Privacy Standards

All security controls are mandatory across the relevant implementation phases:

1. **Authentication & Password Security:**
   - Passwords hashed with `bcrypt` using appropriate work factors.
   - Stateless JWT authentication with expiration, token validation, and secure secret configuration.
2. **Backend-Enforced Authorization (RBAC):**
   - Every protected API endpoint enforces role checks (`Admin` vs. `Investigator`) and resource-level access (e.g., Investigators access only authorized/assigned claims as defined by policy).
   - Frontend route guards complement—but never replace—backend enforcement.
3. **Secrets & Configuration Management:**
   - All secrets (`JWT_SECRET_KEY`, database URLs, future LLM API keys) loaded exclusively from environment variables.
   - `.env` files, API keys, tokens, and passwords must **never** be committed to Git.
4. **Input Validation & SQL Injection Protection:**
   - Strict schema validation on all API payloads.
   - Parameterized queries via SQLAlchemy ORM; no string-interpolated SQL.
5. **Document Upload & Storage Security:**
   - Allowlist of permitted MIME types/extensions and strict maximum file size limits.
   - Server-side file signature/content validation, sanitized filenames, and isolated storage outside web-accessible static roots.
   - SHA-256 integrity hashing and immutable preservation of original uploads.
6. **Immutable Audit Logging:**
   - Log authentication events, role/user changes, claim access/edits, document uploads/verifications, AI evaluations, escalations, and configuration updates.
7. **Error Handling & Data Isolation:**
   - Generic, safe error responses to clients (no stack traces or internal paths leaked); detailed structured logs on the server.
   - Zero real patient-identifiable information (PII/PHI) in development or demo environments.
8. **Privacy-Aware AI & Human Oversight:**
   - Copilot prompts receive only authorized, minimized claim context.
   - AI outputs never autonomously finalize fraud determinations; human review and approval are mandatory.
9. **Backup & Recovery Planning:**
   - Defined backup/restore procedures for the database, uploaded documents, and ML model artifacts prior to Phase 20 production deployment.

---

## 2. Testing & Quality Standards

Every phase must satisfy its testing requirements before its GitHub checkpoint:

### 2.1 Backend Testing (`Pytest`)
- **Unit Tests:** Rule engine logic, risk aggregation math, feature engineering transforms, OCR confidence guardrails, graph metrics.
- **API & Integration Tests:** Auth flows, RBAC enforcement (401/403 checks for unauthorized roles), claim CRUD, document upload validation, investigation workflows.
- **ML & Data Tests:** Schema validation, deterministic synthetic data generation, model training/inference smoke tests, SHAP output structure.

### 2.2 Frontend Testing
- **Component & Integration Tests:** Login form validation, role-based route protection, Admin/Investigator dashboard rendering, Investigation Workspace tabs, Risk Card & Indicator rendering.
- **Type & Build Checks:** Zero TypeScript compiler errors (`tsc --noEmit`) and clean production bundle build.

### 2.3 Security & Audit Verification (Phase 19)
- End-to-end RBAC penetration checks, file upload abuse tests, secret scanning (ensuring no committed credentials), and audit log completeness verification.

## 5. Phase 23 Security Hardening Controls
- **HTTP Security Headers:** All API responses include `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, `Content-Security-Policy`, and `Cache-Control: no-store` (excluding SSE streams).
- **Rate Limiting:** Configurable sliding-window rate limits return `429 Too Many Requests` with `Retry-After` on auth, document upload/OCR/extraction, Copilot, report generation, graph analysis, ML training, and Admin rule changes.
- **Upload Signature Verification:** Uploads validate magic-byte file headers (`%PDF-`, PNG, JPEG, WEBP) and extension-to-MIME consistency before storage.
- **Log Redaction:** `StructuredFormatter` scrubs `Bearer` tokens, `AIza...` keys, and inline secret assignments.
