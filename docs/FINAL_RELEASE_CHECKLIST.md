# TruClaim — Final Release Checklist (Phase 25)

- [x] `ProductionConfig` enforces strong `SECRET_KEY`, `JWT_SECRET_KEY`, `DATABASE_URL`, `DEBUG=False`, `SESSION_COOKIE_SECURE=True`, and non-wildcard `CORS_ORIGINS`.
- [x] `backend/.env.production.example` created with safe placeholders only (zero real secrets).
- [x] Platform-independent `backend/Dockerfile`, `frontend/Dockerfile`, `frontend/nginx.conf`, `docker-compose.yml`, and `.dockerignore` created.
- [x] Frontend production build uses `VITE_API_BASE_URL` and route-level `React.lazy` code splitting.
- [x] Complete backend `compileall`, `pip check`, and `pytest` suite executed.
- [x] Complete frontend `tsc -b --noEmit`, `vitest`, `vite build`, and `npm audit --omit=dev` executed.
- [x] Isolated Alembic migration `downgrade` and `upgrade` verified.
- [ ] **Pending User Decision:** Select and approve a target deployment platform before provisioning cloud resources or deploying publicly.
- [ ] **Pre-PHI Prerequisite:** Complete legal, BAA, encryption, and HIPAA compliance controls before any real patient data is processed.
