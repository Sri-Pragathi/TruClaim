# TruClaim — Platform-Independent Deployment Guide

## Architecture Requirements
- **Backend:** Python 3.12, Flask (`run:app`), Gunicorn (or compatible WSGI server), SQLAlchemy + Alembic migrations (`flask --app run:app db upgrade`).
- **Frontend:** Node 20 build (`npm run build` -> static `dist/`), served with SPA fallback (`try_files $uri /index.html` via [nginx.conf](../frontend/nginx.conf)).
- **Database:** SQLite for local development; PostgreSQL 16+ recommended for production via `DATABASE_URL`.
- **Persistent Storage:** Mount persistent volumes for uploaded claim documents (`UPLOAD_FOLDER`), generated PDF/CSV/XLSX reports, and trained ML model artifacts (`data/models/`).

## Local Development Startup
1. **Backend:**
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m flask --app run:app db upgrade
   .\.venv\Scripts\python.exe run.py
   ```
2. **Frontend:**
   ```powershell
   cd frontend
   npm run dev
   ```

## Containerized Production-Like Startup (Optional)
Using [docker-compose.yml](../docker-compose.yml) (requires Docker Engine & Compose, not installed on the local build host):
1. Provide `POSTGRES_PASSWORD`, `SECRET_KEY`, `JWT_SECRET_KEY`, and `CORS_ORIGINS` via environment variables.
2. Run `docker compose up --build -d`.
3. Run database migrations: `docker compose exec backend flask --app run:app db upgrade`.
4. Verify `/api/v1/health/ready` returns HTTP 200.
