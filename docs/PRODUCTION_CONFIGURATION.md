# TruClaim — Production Configuration Reference

## Environment Variables
Use [backend/.env.production.example](../backend/.env.production.example) as a safe template. Never commit real secrets.

| Variable | Required in Production | Description |
| --- | --- | --- |
| `FLASK_ENV` | Yes | Must be `production` (`DEBUG=False`, `SESSION_COOKIE_SECURE=True`, `PREFERRED_URL_SCHEME=https`). |
| `SECRET_KEY` | Yes | Strong random cryptographic key; placeholder values are rejected at startup. |
| `JWT_SECRET_KEY` | Yes | Strong random JWT signing key; placeholder values are rejected at startup. |
| `JWT_ACCESS_TOKEN_EXPIRES_MINUTES` | Recommended | Token lifetime in minutes (default `60`). |
| `DATABASE_URL` | Yes | SQLAlchemy URI (e.g., `postgresql+psycopg://user:pass@host:5432/truclaim_prod`). |
| `CORS_ORIGINS` | Yes | Comma-separated HTTPS frontend origins; wildcard `*` is rejected. |
| `UPLOAD_FOLDER` | Recommended | Persistent directory outside source code for uploaded claim documents. |
| `GEMINI_API_KEY` | Optional | Google Gemini API key read exclusively by the backend `GeminiProvider`. |
| `GEMINI_MODEL` | Optional | Gemini model identifier (e.g., `gemini-2.5-flash`). |
| `RATE_LIMIT_ENABLED` | Recommended | Enables sliding-window rate limits (`true` by default in production). |
| `VITE_API_BASE_URL` | Frontend Build | Public HTTPS URL of the backend `/api/v1` endpoint. |

## AI, Privacy & Compliance Restrictions
- Development and QA use **synthetic/de-identified data only** (e.g., CMS DE-SynPUF and synthetic scenarios).
- **HIPAA Notice:** Automated tests and Phase 25 release checks do **not** establish HIPAA compliance. Processing real PHI requires signed Business Associate Agreements (BAAs) with cloud/AI vendors, encrypted-at-rest databases and object storage, TLS termination, centralized SIEM audit archival, and formal legal/security compliance review.
