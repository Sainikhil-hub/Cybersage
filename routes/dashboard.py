"""Dashboard, Analytics, and Settings routes."""

from __future__ import annotations

from flask import Blueprint, Response, current_app, flash, redirect, render_template, request, session, url_for

from routes.helpers import get_active_tenant
from services import incident_service

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/")
def index():
    """Main SOC Dashboard with KPIs, charts, recent incidents, and memory activity."""
    cfg = current_app.config["CYBERSAGE_CONFIG"]
    tenant_id = get_active_tenant()
    stats = incident_service.get_dashboard_stats(cfg.DATABASE_PATH, tenant_id)
    recent_incidents = incident_service.list_incidents(cfg.DATABASE_PATH, tenant_id)[:6]
    memory_activity = incident_service.get_memory_activity(
        cfg.DATABASE_PATH, tenant_id, limit=8
    )
    bank_id = current_app.extensions["hindsight_service"].bank_id_for_tenant(tenant_id)

    return render_template(
        "dashboard.html",
        active_page="dashboard",
        tenant_id=tenant_id,
        bank_id=bank_id,
        stats=stats,
        recent_incidents=recent_incidents,
        memory_activity=memory_activity,
        cfg=cfg,
    )


@dashboard_bp.route("/analytics")
@dashboard_bp.route("/reports")
def analytics():
    """SOC & Memory Reports page powered by Chart.js and CSV/PDF export."""
    cfg = current_app.config["CYBERSAGE_CONFIG"]
    tenant_id = get_active_tenant()
    stats = incident_service.get_dashboard_stats(cfg.DATABASE_PATH, tenant_id)
    incidents = incident_service.list_incidents(cfg.DATABASE_PATH, tenant_id)
    memory_activity = incident_service.get_memory_activity(
        cfg.DATABASE_PATH, tenant_id, limit=50
    )
    bank_id = current_app.extensions["hindsight_service"].bank_id_for_tenant(tenant_id)
    return render_template(
        "analytics.html",
        active_page="analytics",
        tenant_id=tenant_id,
        bank_id=bank_id,
        stats=stats,
        incidents=incidents,
        memory_activity=memory_activity,
        cfg=cfg,
    )


@dashboard_bp.route("/reports/export.csv")
def export_reports_csv():
    """Download tenant incident report as CSV."""
    cfg = current_app.config["CYBERSAGE_CONFIG"]
    tenant_id = get_active_tenant()
    csv_text = incident_service.export_incidents_csv(cfg.DATABASE_PATH, tenant_id)
    return Response(
        csv_text,
        mimetype="text/csv",
        headers={
            "Content-Disposition": f"attachment; filename=cybersage-{tenant_id}-report.csv"
        },
    )


@dashboard_bp.route("/settings", methods=["GET", "POST"])
def settings():
    """Tenant memory isolation and environment readiness settings."""
    cfg = current_app.config["CYBERSAGE_CONFIG"]
    if request.method == "POST":
        action = request.form.get("action", "set_tenant")
        if action == "set_tenant":
            raw_tenant = request.form.get("tenant_id", "")
            try:
                clean = incident_service.sanitize_tenant_id(
                    raw_tenant, default=cfg.DEFAULT_TENANT_ID
                )
                session["tenant_id"] = clean
                flash(
                    f"Switched active organization workspace to '{clean}'. "
                    "Both SQLite records and Hindsight memory bank are now isolated to this tenant.",
                    "success",
                )
            except ValueError as exc:
                flash(str(exc), "danger")
        return redirect(url_for("dashboard.settings"))

    tenant_id = get_active_tenant()
    bank_id = current_app.extensions["hindsight_service"].bank_id_for_tenant(tenant_id)
    return render_template(
        "settings.html",
        active_page="settings",
        tenant_id=tenant_id,
        bank_id=bank_id,
        cfg=cfg,
    )
