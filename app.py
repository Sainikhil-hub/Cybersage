"""CyberSage Flask application entry point and factory."""

from __future__ import annotations

import html
import re

from flask import Flask, jsonify
from markupsafe import Markup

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

    @app.template_filter("render_markdown")
    def render_markdown_filter(text: str | None) -> Markup:
        """Safely render basic Markdown headings, bold text, and bullets to HTML."""
        if not text:
            return Markup("")
        lines = str(text).splitlines()
        out: list[str] = []
        in_list = False

        def _fmt_inline(raw: str) -> str:
            escaped = html.escape(raw)
            return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)

        for line in lines:
            stripped = line.strip()
            if not stripped:
                if in_list:
                    out.append("</ul>")
                    in_list = False
                continue
            if stripped.startswith("#### "):
                if in_list:
                    out.append("</ul>")
                    in_list = False
                out.append(f'<div class="fw-semibold text-dark mt-2 mb-1">{_fmt_inline(stripped[5:])}</div>')
            elif stripped.startswith("### "):
                if in_list:
                    out.append("</ul>")
                    in_list = False
                out.append(f'<div class="fw-bold text-primary mt-2 mb-1">{_fmt_inline(stripped[4:])}</div>')
            elif stripped.startswith(("- ", "* ")):
                if not in_list:
                    out.append('<ul class="mb-2 ps-3">')
                    in_list = True
                out.append(f"<li>{_fmt_inline(stripped[2:])}</li>")
            else:
                if in_list:
                    out.append("</ul>")
                    in_list = False
                out.append(f'<p class="mb-1">{_fmt_inline(stripped)}</p>')
        if in_list:
            out.append("</ul>")
        return Markup("\n".join(out))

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

    @app.route("/health")
    def health():
        """Lightweight health-check endpoint for uptime monitoring and deployment probes."""
        return jsonify(
            {
                "status": "ok",
                "service": "cybersage",
                "hindsight_configured": cfg.hindsight_configured,
                "groq_configured": cfg.groq_configured,
            }
        ), 200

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
