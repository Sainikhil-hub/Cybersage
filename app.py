"""CyberSage Flask application entry point and factory."""

from __future__ import annotations

from flask import Flask

from config import Config
from models.database import init_db
from routes.agent import agent_bp
from routes.dashboard import dashboard_bp
from routes.incidents import incidents_bp
from services.ai_service import AIService
from services.analysis_service import AnalysisService
from services.hindsight_service import HindsightService


def create_app(
    config: Config | None = None,
    hindsight_service: HindsightService | None = None,
    ai_service: AIService | None = None,
) -> Flask:
    """Create and configure the CyberSage Flask application."""
    cfg = config or Config()
    init_db(cfg.DATABASE_PATH)

    app = Flask(__name__)
    app.secret_key = cfg.SECRET_KEY
    app.config["MAX_CONTENT_LENGTH"] = cfg.MAX_CONTENT_LENGTH
    app.config["CYBERSAGE_CONFIG"] = cfg

    hs = hindsight_service or HindsightService(cfg)
    ai = ai_service or AIService(cfg)
    analysis = AnalysisService(cfg, hindsight_service=hs, ai_service=ai)

    app.extensions["hindsight_service"] = hs
    app.extensions["ai_service"] = ai
    app.extensions["analysis_service"] = analysis

    app.register_blueprint(dashboard_bp)
    app.register_blueprint(incidents_bp)
    app.register_blueprint(agent_bp)

    @app.context_processor
    def inject_nav_context():
        from routes.helpers import get_active_tenant
        from services import incident_service

        tenant = get_active_tenant()
        recent_mem = incident_service.get_memory_activity(
            cfg.DATABASE_PATH, tenant, limit=5
        )
        return {
            "nav_notifications": recent_mem,
            "active_tenant_id": tenant,
        }

    @app.errorhandler(413)
    def file_too_large(_err):
        return (
            "Uploaded file is too large. Maximum allowed size is 2 MB.",
            413,
        )

    return app


if __name__ == "__main__":
    app = create_app()
    cfg = app.config["CYBERSAGE_CONFIG"]
    app.run(host=cfg.HOST, port=cfg.PORT, debug=cfg.DEBUG)
