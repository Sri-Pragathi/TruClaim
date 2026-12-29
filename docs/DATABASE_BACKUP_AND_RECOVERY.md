# TruClaim — Database Backup, Restore & Migration Procedures

## SQLite-to-PostgreSQL Portability
- All models in `backend/app/models/` use SQLAlchemy Core/ORM types (`Numeric(12, 2)` for currency, UTC `DateTime(timezone=True)`, named `CheckConstraint` and `ForeignKey` constraints) compatible with PostgreSQL.
- Alembic migrations support `upgrade` and `downgrade` with `batch_alter_table` for SQLite compatibility.

## Migration & Rollback
- **Apply migrations:** `flask --app run:app db upgrade`
- **Verify current head:** `flask --app run:app db current`
- **Rollback one revision (after backing up):** `flask --app run:app db downgrade -1`

## Backup & Restore (PostgreSQL)
- **Logical Backup:** `pg_dump --format=custom --no-owner --file=truclaim_backup_$(date +%F).dump "$DATABASE_URL"`
- **Restore to Clean Database:** `pg_restore --clean --if-exists --dbname="$DATABASE_URL" truclaim_backup_YYYY-MM-DD.dump`
- **Persistent Files:** Back up `UPLOAD_FOLDER` (claim documents), `data/reports/` (generated exports), and `data/models/` (trained Isolation Forest `.joblib` bundles + SHA-256 metadata) alongside database snapshots.
