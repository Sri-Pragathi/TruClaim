"""API v1 blueprint registration."""

from flask import Blueprint

from app.api.admin_dashboard import admin_dashboard_bp
from app.api.admin_users import admin_bp, investigator_bp
from app.api.analytics import analytics_bp
from app.api.anomaly import anomaly_bp
from app.api.auth import auth_bp
from app.api.case_intelligence import case_intelligence_bp
from app.api.claims import claims_bp
from app.api.copilot import copilot_bp
from app.api.detection import detection_bp
from app.api.documents import documents_bp
from app.api.graph import graph_bp
from app.api.health import health_bp
from app.api.investigations import investigations_bp
from app.api.investigator_dashboard import investigator_dashboard_bp
from app.api.notifications import notifications_bp
from app.api.predictive_intelligence import predictive_intelligence_bp
from app.api.reporting import reporting_bp
from app.api.system_admin import system_admin_bp
from app.api.unified_intelligence import unified_intelligence_bp

api_v1_bp = Blueprint("api_v1", __name__, url_prefix="/api/v1")
api_v1_bp.register_blueprint(health_bp)
api_v1_bp.register_blueprint(auth_bp)
api_v1_bp.register_blueprint(admin_bp)
api_v1_bp.register_blueprint(admin_dashboard_bp)
api_v1_bp.register_blueprint(investigator_bp)
api_v1_bp.register_blueprint(investigator_dashboard_bp)
api_v1_bp.register_blueprint(claims_bp)
api_v1_bp.register_blueprint(detection_bp)
api_v1_bp.register_blueprint(anomaly_bp)
api_v1_bp.register_blueprint(graph_bp)
api_v1_bp.register_blueprint(documents_bp)
api_v1_bp.register_blueprint(copilot_bp)
api_v1_bp.register_blueprint(investigations_bp)
api_v1_bp.register_blueprint(case_intelligence_bp)
api_v1_bp.register_blueprint(notifications_bp)
api_v1_bp.register_blueprint(predictive_intelligence_bp)
api_v1_bp.register_blueprint(analytics_bp)
api_v1_bp.register_blueprint(reporting_bp)
api_v1_bp.register_blueprint(system_admin_bp)
api_v1_bp.register_blueprint(unified_intelligence_bp)
