"""Incident management routes: list, search/filter, create, upload, and detail."""

from __future__ import annotations

from pathlib import Path

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for

from routes.helpers import get_active_tenant
from services import incident_service

incidents_bp = Blueprint("incidents", __name__, url_prefix="/incidents")


@incidents_bp.route("/")
def list_view():
    """List, search, and filter incidents for the active tenant."""
    cfg = current_app.config["CYBERSAGE_CONFIG"]
    tenant_id = get_active_tenant()
    search = request.args.get("q", "").strip()
    severity = request.args.get("severity", "").strip()
    category = request.args.get("category", "").strip()
    status = request.args.get("status", "").strip()

    incidents = incident_service.list_incidents(
        cfg.DATABASE_PATH,
        tenant_id=tenant_id,
        search=search,
        severity=severity,
        category=category,
        status=status,
    )
    return render_template(
        "incidents.html",
        active_page="incidents",
        tenant_id=tenant_id,
        incidents=incidents,
        categories=incident_service.VALID_CATEGORIES,
        severities=incident_service.VALID_SEVERITIES,
        statuses=incident_service.VALID_STATUSES,
        filters={
            "q": search,
            "severity": severity,
            "category": category,
            "status": status,
        },
    )


@incidents_bp.route("/new", methods=["GET", "POST"])
def create_view():
    """Create a new incident manually or prefilled from an uploaded report."""
    cfg = current_app.config["CYBERSAGE_CONFIG"]
    tenant_id = get_active_tenant()

    if request.method == "POST":
        payload = {
            "incident_id": request.form.get("incident_id", ""),
            "tenant_id": tenant_id,
            "title": request.form.get("title", ""),
            "category": request.form.get("category", "Other"),
            "description": request.form.get("description", ""),
            "source_ip": request.form.get("source_ip", ""),
            "destination_ip": request.form.get("destination_ip", ""),
            "affected_entity": request.form.get("affected_entity", ""),
            "severity": request.form.get("severity", "Medium"),
            "timestamp": request.form.get("timestamp", ""),
            "observations": request.form.get("observations", ""),
            "is_simulated": request.form.get("is_simulated", "1"),
        }
        try:
            created = incident_service.create_incident(cfg.DATABASE_PATH, payload)
            if request.form.get("submit_action") == "analyze":
                analysis_svc = current_app.extensions["analysis_service"]
                res = analysis_svc.run_investigation(
                    incident_pk=created["id"],
                    tenant_id=tenant_id,
                    use_memory=True,
                )
                for warning in res.get("warnings", []):
                    flash(warning, "warning")
                if res["ok"]:
                    flash(
                        f"Incident {created['incident_id']} created and analyzed with CyberSage AI.",
                        "success",
                    )
                else:
                    flash(
                        f"Incident {created['incident_id']} saved, but AI analysis returned an error: {res['error']}",
                        "warning",
                    )
            else:
                flash(
                    f"Incident {created['incident_id']} created. Run AI Investigation to analyze it.",
                    "success",
                )
            return redirect(url_for("incidents.detail_view", incident_pk=created["id"]))
        except ValueError as exc:
            flash(str(exc), "danger")
            return render_template(
                "incident_form.html",
                active_page="incidents",
                tenant_id=tenant_id,
                categories=incident_service.VALID_CATEGORIES,
                severities=incident_service.VALID_SEVERITIES,
                prefill=payload,
            ), 400

    return render_template(
        "incident_form.html",
        active_page="incidents",
        tenant_id=tenant_id,
        categories=incident_service.VALID_CATEGORIES,
        severities=incident_service.VALID_SEVERITIES,
        prefill={"timestamp": incident_service.utc_now_iso(), "is_simulated": 1},
    )


@incidents_bp.route("/upload", methods=["POST"])
def upload_report():
    """Parse an uploaded .txt, .log, or .json report into the incident creation form."""
    tenant_id = get_active_tenant()
    uploaded = request.files.get("report_file")
    if not uploaded or not uploaded.filename:
        flash("Please choose a .txt, .log, or .json incident report file.", "warning")
        return redirect(url_for("incidents.create_view"))

    try:
        prefill = incident_service.parse_uploaded_report(
            uploaded.filename, uploaded.read()
        )
        prefill["is_simulated"] = 1
        flash(
            f"Parsed '{uploaded.filename}'. Review the extracted fields (treated as untrusted data) and submit.",
            "info",
        )
        return render_template(
            "incident_form.html",
            active_page="incidents",
            tenant_id=tenant_id,
            categories=incident_service.VALID_CATEGORIES,
            severities=incident_service.VALID_SEVERITIES,
            prefill=prefill,
        )
    except ValueError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("incidents.create_view"))


@incidents_bp.route("/load-demo", methods=["POST"])
def load_demo_incident():
    """Load a simulated demo incident (INC-001, INC-002, INC-003, etc.) from sample_incidents.json."""
    cfg = current_app.config["CYBERSAGE_CONFIG"]
    tenant_id = get_active_tenant()
    requested_code = request.form.get("incident_code", "").strip().upper()

    sample_path = Path(__file__).resolve().parent.parent / "data" / "sample_incidents.json"
    dataset = incident_service.load_sample_dataset(sample_path)
    all_samples = dataset.get("demo_sequence", []) + dataset.get("additional_samples", [])

    target = next(
        (item for item in all_samples if item["incident_id"].upper() == requested_code),
        None,
    )
    if not target:
        flash(f"Sample incident '{requested_code}' not found.", "warning")
        return redirect(url_for("incidents.list_view"))

    existing = incident_service.get_incident_by_code(
        cfg.DATABASE_PATH, target["incident_id"], tenant_id
    )
    if existing:
        flash(
            f"{existing['incident_id']} already exists in this workspace; opened existing record.",
            "info",
        )
        return redirect(url_for("incidents.detail_view", incident_pk=existing["id"]))

    payload = dict(target)
    payload["tenant_id"] = tenant_id
    payload["is_simulated"] = 1
    created = incident_service.create_incident(cfg.DATABASE_PATH, payload)
    flash(
        f"Loaded simulated scenario incident {created['incident_id']}.",
        "success",
    )
    return redirect(url_for("incidents.detail_view", incident_pk=created["id"]))


@incidents_bp.route("/<int:incident_pk>")
def detail_view(incident_pk: int):
    """View incident details, AI analyses, Hindsight recalls, and feedback form."""
    cfg = current_app.config["CYBERSAGE_CONFIG"]
    tenant_id = get_active_tenant()
    incident = incident_service.get_incident(cfg.DATABASE_PATH, incident_pk, tenant_id)
    if not incident:
        flash("Incident not found in the active organization workspace.", "warning")
        return redirect(url_for("incidents.list_view"))

    analyses = incident_service.get_analyses_for_incident(
        cfg.DATABASE_PATH, incident_pk, tenant_id
    )
    feedback_list = incident_service.get_feedback_for_incident(
        cfg.DATABASE_PATH, incident_pk, tenant_id
    )
    memory_events = [
        m
        for m in incident_service.get_memory_activity(cfg.DATABASE_PATH, tenant_id, limit=50)
        if m.get("incident_pk") == incident_pk
    ]
    bank_id = current_app.extensions["hindsight_service"].bank_id_for_tenant(tenant_id)

    # Load suggested outcome template if this matches a simulated sample incident (for quick demo fill).
    sample_path = Path(__file__).resolve().parent.parent / "data" / "sample_incidents.json"
    sample_outcome = None
    if sample_path.exists():
        dataset = incident_service.load_sample_dataset(sample_path)
        for item in dataset.get("demo_sequence", []) + dataset.get("additional_samples", []):
            if item["incident_id"] == incident["incident_id"]:
                sample_outcome = item.get("suggested_outcome")
                break

    return render_template(
        "incident_detail.html",
        active_page="incidents",
        tenant_id=tenant_id,
        bank_id=bank_id,
        incident=incident,
        analyses=analyses,
        latest_analysis=analyses[0] if analyses else None,
        feedback_list=feedback_list,
        memory_events=memory_events,
        statuses=incident_service.VALID_STATUSES,
        sample_outcome=sample_outcome,
        cfg=cfg,
    )


@incidents_bp.route("/<int:incident_pk>/status", methods=["POST"])
def update_status(incident_pk: int):
    """Update incident workflow status."""
    cfg = current_app.config["CYBERSAGE_CONFIG"]
    tenant_id = get_active_tenant()
    new_status = request.form.get("status", "Investigating")
    try:
        updated = incident_service.update_incident_status(
            cfg.DATABASE_PATH, incident_pk, tenant_id, new_status
        )
        flash(
            f"Updated {updated['incident_id']} status to '{updated['status']}'.",
            "success",
        )
    except ValueError as exc:
        flash(str(exc), "danger")
    return redirect(url_for("incidents.detail_view", incident_pk=incident_pk))
