"""AI Investigation, Hindsight Memory Explorer, and Analyst Feedback routes."""

from __future__ import annotations

from flask import Blueprint, current_app, flash, jsonify, redirect, render_template, request, url_for

from routes.helpers import get_active_tenant
from services import incident_service

agent_bp = Blueprint("agent", __name__)


def _parse_tri_bool(value: str | None) -> int | None:
    if value == "1":
        return 1
    if value == "0":
        return 0
    return None


@agent_bp.route("/investigation")
def investigation_hub():
    """AI Investigation workspace and before/after memory comparison hub."""
    cfg = current_app.config["CYBERSAGE_CONFIG"]
    tenant_id = get_active_tenant()
    incidents = incident_service.list_incidents(cfg.DATABASE_PATH, tenant_id)

    selected_pk = request.args.get("incident_pk", type=int)
    selected_incident = (
        incident_service.get_incident(cfg.DATABASE_PATH, selected_pk, tenant_id)
        if selected_pk
        else (incidents[0] if incidents else None)
    )
    analyses = (
        incident_service.get_analyses_for_incident(
            cfg.DATABASE_PATH, selected_incident["id"], tenant_id
        )
        if selected_incident
        else []
    )
    baseline_analysis = next(
        (a for a in analyses if a["analysis_mode"] == "initial_no_memory"), None
    )
    memory_analysis = next(
        (a for a in analyses if a["analysis_mode"] == "memory_augmented"), None
    )

    return render_template(
        "analysis.html",
        active_page="investigation",
        tenant_id=tenant_id,
        bank_id=current_app.extensions["hindsight_service"].bank_id_for_tenant(tenant_id),
        incidents=incidents,
        selected_incident=selected_incident,
        analyses=analyses,
        latest_analysis=analyses[0] if analyses else None,
        baseline_analysis=baseline_analysis,
        memory_analysis=memory_analysis,
        cfg=cfg,
    )


@agent_bp.route("/api/incidents/<int:incident_pk>/ask", methods=["POST"])
def ask_followup(incident_pk: int):
    """Conversational follow-up Q&A grounded in Groq + Hindsight memory."""
    tenant_id = get_active_tenant()
    data = request.get_json(silent=True) or {}
    question = str(data.get("question", "")).strip()
    if not question:
        return jsonify({"ok": False, "error": "Please enter a follow-up question."}), 400

    analysis_svc = current_app.extensions["analysis_service"]
    try:
        res = analysis_svc.answer_followup_question(
            incident_pk=incident_pk,
            tenant_id=tenant_id,
            question=question,
        )
        status_code = 200 if res["ok"] else 502
        return jsonify(res), status_code
    except ValueError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 404
    except Exception as exc:
        return jsonify({"ok": False, "error": f"Unexpected error: {exc}"}), 500


@agent_bp.route("/incidents/<int:incident_pk>/analyze", methods=["POST"])
def analyze_incident(incident_pk: int):
    """Run AI investigation (with optional Hindsight recall + reflect)."""
    tenant_id = get_active_tenant()
    use_memory = request.form.get("use_memory", "1") == "1"
    next_target = request.form.get("next", "detail")
    analysis_svc = current_app.extensions["analysis_service"]

    try:
        result = analysis_svc.run_investigation(
            incident_pk=incident_pk,
            tenant_id=tenant_id,
            use_memory=use_memory,
        )
        for warning in result.get("warnings", []):
            flash(warning, "warning")

        if not result["ok"]:
            flash(result["error"] or "AI analysis failed.", "danger")
        else:
            if result["analysis"]["analysis_mode"] == "memory_augmented":
                flash(
                    f"Completed Memory-Augmented Analysis (with Hindsight) using {result['analysis']['model_used']}.",
                    "success",
                )
            elif use_memory:
                flash(
                    f"Completed Baseline Analysis using {result['analysis']['model_used']}. "
                    "Hindsight returned 0 matching memories in this tenant's bank yet — "
                    "open a prior incident (e.g., INC-001) and click 'Verify & Retain to Hindsight' first.",
                    "info",
                )
            else:
                flash(
                    f"Completed Baseline Analysis (No Memory) using {result['analysis']['model_used']}.",
                    "success",
                )
    except ValueError as exc:
        flash(str(exc), "danger")

    if next_target == "investigation":
        return redirect(url_for("agent.investigation_hub", incident_pk=incident_pk))
    return redirect(url_for("incidents.detail_view", incident_pk=incident_pk))


@agent_bp.route("/incidents/<int:incident_pk>/feedback", methods=["POST"])
def submit_feedback(incident_pk: int):
    """Record analyst feedback, confirmed outcome, and retain into Hindsight."""
    tenant_id = get_active_tenant()
    analysis_svc = current_app.extensions["analysis_service"]

    findings = request.form.get("investigation_findings", "").strip()
    root_cause = request.form.get("confirmed_root_cause", "").strip()
    resolution_steps = request.form.get("resolution_steps", "").strip()
    outcome_status = request.form.get("outcome_status", "Resolved - Successful").strip()
    analyst_notes = request.form.get("analyst_notes", "").strip()
    analysis_id = request.form.get("analysis_id", type=int)
    retain_memory = request.form.get("retain_to_hindsight", "1") == "1"

    if not root_cause or not findings:
        flash(
            "Please provide both Investigation Findings and Confirmed Root Cause before verifying.",
            "danger",
        )
        return redirect(url_for("incidents.detail_view", incident_pk=incident_pk))

    try:
        outcome = analysis_svc.verify_and_retain_outcome(
            incident_pk=incident_pk,
            tenant_id=tenant_id,
            analysis_id=analysis_id,
            findings=findings,
            root_cause=root_cause,
            resolution_steps=resolution_steps,
            outcome_status=outcome_status,
            recommendation_useful=_parse_tri_bool(request.form.get("recommendation_useful")),
            root_cause_confirmed=_parse_tri_bool(request.form.get("root_cause_confirmed")),
            resolution_successful=_parse_tri_bool(request.form.get("resolution_successful")),
            analyst_notes=analyst_notes,
            retain_memory=retain_memory,
        )
        ret = outcome["retain_result"]
        if ret["ok"]:
            flash(
                f"Saved verified outcome and retained experience to Hindsight bank '{ret['bank_id']}'.",
                "success",
            )
        elif ret["status"] == "SKIPPED":
            flash(f"Saved verified outcome in SQLite. {ret['summary']}", "warning")
        else:
            flash(
                f"Saved verified outcome in SQLite, but Hindsight retain failed: {ret['error']}",
                "danger",
            )
    except ValueError as exc:
        flash(str(exc), "danger")

    return redirect(url_for("incidents.detail_view", incident_pk=incident_pk))


@agent_bp.route("/memory")
def memory_explorer():
    """Historical Memory explorer: query Hindsight bank and view real memory activity."""
    cfg = current_app.config["CYBERSAGE_CONFIG"]
    tenant_id = get_active_tenant()
    hindsight_svc = current_app.extensions["hindsight_service"]
    bank_id = hindsight_svc.bank_id_for_tenant(tenant_id)
    query = request.args.get("q", "").strip()

    bank_query_result = hindsight_svc.query_bank_memories(
        tenant_id=tenant_id,
        search_query=query,
    )
    if query:
        incident_service.log_memory_activity(
            db_path=cfg.DATABASE_PATH,
            tenant_id=tenant_id,
            operation="RECALL",
            bank_id=bank_id,
            status=bank_query_result["status"],
            summary=f"Manual Memory Explorer search: '{query[:80]}' -> {len(bank_query_result['memories'])} result(s).",
            details={"query": query, "error": bank_query_result.get("error")},
        )

    memory_activity = incident_service.get_memory_activity(
        cfg.DATABASE_PATH, tenant_id, limit=50
    )
    stats = incident_service.get_dashboard_stats(cfg.DATABASE_PATH, tenant_id)
    all_incidents = incident_service.list_incidents(cfg.DATABASE_PATH, tenant_id)
    latest_memory_analysis = None
    for inc in all_incidents:
        for ana in incident_service.get_analyses_for_incident(
            cfg.DATABASE_PATH, inc["id"], tenant_id
        ):
            if ana["analysis_mode"] == "memory_augmented":
                latest_memory_analysis = {**ana, "incident_code": inc["incident_id"]}
                break
        if latest_memory_analysis:
            break

    return render_template(
        "memory.html",
        active_page="memory",
        tenant_id=tenant_id,
        bank_id=bank_id,
        query=query,
        bank_query_result=bank_query_result,
        memory_activity=memory_activity,
        stats=stats,
        latest_memory_analysis=latest_memory_analysis,
        cfg=cfg,
    )
