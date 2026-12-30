"""TruClaim backend application entry point and operator CLI commands."""

import json
import os
import click
from app import create_app
from app.models import User
from app.services.batch_processing_service import run_batch_intelligence_pipeline

app = create_app()


@app.cli.command("process-intelligence")
@click.option("--force", is_flag=True, help="Re-evaluate claims even if assessments already exist.")
@click.option("--retrain-ml", is_flag=True, help="Retrain the Isolation Forest model.")
@click.option("--limit", type=int, default=None, help="Optional max claims to process.")
def process_intelligence_cmd(force: bool, retrain_ml: bool, limit: int | None) -> None:
    """Safely run Rules, Isolation Forest ML, Graph Analysis, and Unified Intelligence."""
    admin = User.query.filter_by(role="admin", is_active=True).order_by(User.id.asc()).first()
    if admin is None:
        raise click.ClickException("No active admin user found to attribute batch audit events.")
    result = run_batch_intelligence_pipeline(
        admin, force=force, retrain_ml=retrain_ml, limit=limit
    )
    click.echo(json.dumps(result, indent=2))


if __name__ == "__main__":
    host = os.getenv("FLASK_RUN_HOST", "127.0.0.1")
    port = int(os.getenv("FLASK_RUN_PORT", "5000"))
    debug = app.config.get("DEBUG", False)
    app.run(host=host, port=port, debug=debug)
