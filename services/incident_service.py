"""Incident management, validation, upload parsing, and SQLite persistence."""

from __future__ import annotations

import csv
import io
import ipaddress
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from models.database import get_connection

VALID_CATEGORIES = [
    "Suspicious Login Activity",
    "Brute-Force Attack",
    "Phishing Incident",
    "Malware Alert",
    "Suspicious Network Traffic",
    "Unauthorized Access",
    "Unusual Account Activity",
    "Potential Data Exfiltration",
    "Other",
]

VALID_SEVERITIES = ["Critical", "High", "Medium", "Low"]
VALID_STATUSES = ["Open", "Investigating", "Contained", "Resolved", "Closed"]

ALLOWED_UPLOAD_EXTENSIONS = {".txt", ".log", ".json"}
INCIDENT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{2,40}$")
TENANT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{2,64}$")


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sanitize_tenant_id(tenant_id: str | None, default: str = "org-cybersage-demo") -> str:
    """Validate and normalize a tenant identifier."""
    value = (tenant_id or default).strip()
    if not TENANT_ID_RE.match(value):
        raise ValueError(
            "Invalid Tenant ID. Use 2-64 alphanumeric characters, hyphens, or underscores."
        )
    return value


def _validate_optional_ip(value: str, field_label: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        return ""
    try:
        ipaddress.ip_address(cleaned)
    except ValueError as exc:
        raise ValueError(f"{field_label} '{cleaned}' is not a valid IPv4/IPv6 address.") from exc
    return cleaned


def validate_incident_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize incident creation input."""
    title = str(payload.get("title", "")).strip()
    if len(title) < 4 or len(title) > 200:
        raise ValueError("Incident title must be between 4 and 200 characters.")

    description = str(payload.get("description", "")).strip()
    if len(description) < 10 or len(description) > 8000:
        raise ValueError("Description must be between 10 and 8,000 characters.")

    category = str(payload.get("category", "Other")).strip()
    if category not in VALID_CATEGORIES:
        raise ValueError(f"Invalid category '{category}'.")

    severity = str(payload.get("severity", "Medium")).strip().title()
    if severity not in VALID_SEVERITIES:
        raise ValueError(f"Invalid severity '{severity}'.")

    status = str(payload.get("status", "Open")).strip().title()
    if status not in VALID_STATUSES:
        status = "Open"

    incident_id = str(payload.get("incident_id", "")).strip().upper()
    if incident_id and not INCIDENT_ID_RE.match(incident_id):
        raise ValueError(
            "Incident ID may only contain letters, numbers, hyphens, and underscores (2-40 chars)."
        )

    source_ip = _validate_optional_ip(str(payload.get("source_ip", "")), "Source IP")
    destination_ip = _validate_optional_ip(
        str(payload.get("destination_ip", "")), "Destination IP"
    )

    affected_entity = str(payload.get("affected_entity", "")).strip()[:200]
    observations = str(payload.get("observations", "")).strip()[:4000]
    timestamp = str(payload.get("timestamp", "")).strip() or utc_now_iso()
    is_simulated = 1 if payload.get("is_simulated", True) in (True, 1, "1", "true", "on") else 0
    tenant_id = sanitize_tenant_id(payload.get("tenant_id"))

    return {
        "incident_id": incident_id,
        "tenant_id": tenant_id,
        "title": title,
        "category": category,
        "description": description,
        "source_ip": source_ip,
        "destination_ip": destination_ip,
        "affected_entity": affected_entity,
        "severity": severity,
        "status": status,
        "timestamp": timestamp,
        "observations": observations,
        "is_simulated": is_simulated,
    }


def parse_uploaded_report(filename: str, raw_bytes: bytes) -> dict[str, Any]:
    """Parse an uploaded .txt, .log, or .json incident report into form fields.

    All parsed content is treated strictly as untrusted data.
    """
    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_UPLOAD_EXTENSIONS:
        raise ValueError("Unsupported file type. Upload a .txt, .log, or .json report.")
    if not raw_bytes:
        raise ValueError("Uploaded report file is empty.")
    if len(raw_bytes) > 1024 * 1024:
        raise ValueError("Uploaded report exceeds 1 MB limit.")

    text = raw_bytes.decode("utf-8", errors="replace").strip()
    if not text:
        raise ValueError("Uploaded report contains no readable text.")

    if ext == ".json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON report: {exc.msg}") from exc
        if not isinstance(data, dict):
            raise ValueError("JSON incident report must be a JSON object.")
        return {
            "incident_id": str(data.get("incident_id", "")).strip(),
            "title": str(data.get("title", "")).strip() or f"Imported report: {Path(filename).name}",
            "category": str(data.get("category", "Other")).strip()
            if str(data.get("category", "")).strip() in VALID_CATEGORIES
            else "Other",
            "description": str(data.get("description", "")).strip() or text[:4000],
            "source_ip": str(data.get("source_ip", "")).strip(),
            "destination_ip": str(data.get("destination_ip", "")).strip(),
            "affected_entity": str(data.get("affected_entity", "")).strip(),
            "severity": str(data.get("severity", "Medium")).strip().title()
            if str(data.get("severity", "")).strip().title() in VALID_SEVERITIES
            else "Medium",
            "timestamp": str(data.get("timestamp", "")).strip() or utc_now_iso(),
            "observations": str(data.get("observations", "")).strip()
            or f"Imported from uploaded JSON file '{Path(filename).name}'.",
        }

    # Parse key: value lines from plain text / log reports safely.
    fields: dict[str, str] = {}
    body_lines: list[str] = []
    key_map = {
        "incident id": "incident_id",
        "id": "incident_id",
        "title": "title",
        "category": "category",
        "severity": "severity",
        "source ip": "source_ip",
        "destination ip": "destination_ip",
        "affected system": "affected_entity",
        "affected user": "affected_entity",
        "affected entity": "affected_entity",
        "timestamp": "timestamp",
        "observations": "observations",
        "description": "description",
    }
    for line in text.splitlines():
        if ":" in line:
            prefix, rest = line.split(":", 1)
            mapped = key_map.get(prefix.strip().lower())
            if mapped and mapped not in fields and rest.strip():
                fields[mapped] = rest.strip()
                continue
        body_lines.append(line)

    body_text = "\n".join(body_lines).strip()
    description = fields.get("description") or body_text or text
    category = fields.get("category", "Other")
    if category not in VALID_CATEGORIES:
        category = "Other"
    severity = fields.get("severity", "Medium").title()
    if severity not in VALID_SEVERITIES:
        severity = "Medium"

    return {
        "incident_id": fields.get("incident_id", ""),
        "title": fields.get("title") or f"Uploaded log report ({Path(filename).name})",
        "category": category,
        "description": description[:7500],
        "source_ip": fields.get("source_ip", ""),
        "destination_ip": fields.get("destination_ip", ""),
        "affected_entity": fields.get("affected_entity", ""),
        "severity": severity,
        "timestamp": fields.get("timestamp") or utc_now_iso(),
        "observations": fields.get("observations")
        or f"Parsed from uploaded report '{Path(filename).name}'.",
    }


def _next_incident_code(conn, tenant_id: str) -> str:
    rows = conn.execute(
        "SELECT incident_id FROM incidents WHERE tenant_id = ?", (tenant_id,)
    ).fetchall()
    highest = 0
    for row in rows:
        match = re.match(r"^INC-(\d+)$", row["incident_id"], re.IGNORECASE)
        if match:
            highest = max(highest, int(match.group(1)))
    return f"INC-{highest + 1:03d}"


def _row_to_incident(row) -> dict[str, Any]:
    data = dict(row)
    raw_steps = data.get("resolution_steps") or ""
    try:
        parsed_steps = json.loads(raw_steps) if raw_steps.startswith("[") else None
    except json.JSONDecodeError:
        parsed_steps = None
    data["resolution_steps_list"] = (
        parsed_steps
        if isinstance(parsed_steps, list)
        else [s.strip() for s in raw_steps.splitlines() if s.strip()]
    )
    return data


def create_incident(db_path: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Validate and insert a new incident into SQLite."""
    clean = validate_incident_payload(payload)
    now = utc_now_iso()

    with get_connection(db_path) as conn:
        if not clean["incident_id"]:
            clean["incident_id"] = _next_incident_code(conn, clean["tenant_id"])

        existing = conn.execute(
            "SELECT id FROM incidents WHERE tenant_id = ? AND incident_id = ?",
            (clean["tenant_id"], clean["incident_id"]),
        ).fetchone()
        if existing:
            raise ValueError(
                f"Incident ID '{clean['incident_id']}' already exists for tenant '{clean['tenant_id']}'."
            )

        cur = conn.execute(
            """
            INSERT INTO incidents (
                incident_id, tenant_id, title, category, description,
                source_ip, destination_ip, affected_entity, severity, status,
                timestamp, observations, is_simulated, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                clean["incident_id"],
                clean["tenant_id"],
                clean["title"],
                clean["category"],
                clean["description"],
                clean["source_ip"],
                clean["destination_ip"],
                clean["affected_entity"],
                clean["severity"],
                clean["status"],
                clean["timestamp"],
                clean["observations"],
                clean["is_simulated"],
                now,
                now,
            ),
        )
        row = conn.execute(
            "SELECT * FROM incidents WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
        return _row_to_incident(row)


def get_incident(db_path: str, incident_pk: int, tenant_id: str) -> dict[str, Any] | None:
    """Fetch one incident scoped strictly to tenant_id."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM incidents WHERE id = ? AND tenant_id = ?",
            (incident_pk, tenant_id),
        ).fetchone()
        return _row_to_incident(row) if row else None


def get_incident_by_code(
    db_path: str, incident_id: str, tenant_id: str
) -> dict[str, Any] | None:
    """Fetch one incident by its human code (e.g. INC-001) scoped to tenant_id."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM incidents WHERE incident_id = ? AND tenant_id = ?",
            (incident_id.upper(), tenant_id),
        ).fetchone()
        return _row_to_incident(row) if row else None


def list_incidents(
    db_path: str,
    tenant_id: str,
    search: str = "",
    severity: str = "",
    category: str = "",
    status: str = "",
) -> list[dict[str, Any]]:
    """Return filtered incidents ordered newest-first for a tenant."""
    clauses = ["tenant_id = ?"]
    params: list[Any] = [tenant_id]

    if severity and severity in VALID_SEVERITIES:
        clauses.append("severity = ?")
        params.append(severity)
    if category and category in VALID_CATEGORIES:
        clauses.append("category = ?")
        params.append(category)
    if status and status in VALID_STATUSES:
        clauses.append("status = ?")
        params.append(status)
    if search.strip():
        like = f"%{search.strip()}%"
        clauses.append(
            "(incident_id LIKE ? OR title LIKE ? OR description LIKE ? "
            "OR source_ip LIKE ? OR affected_entity LIKE ?)"
        )
        params.extend([like, like, like, like, like])

    sql = f"SELECT * FROM incidents WHERE {' AND '.join(clauses)} ORDER BY id DESC"
    with get_connection(db_path) as conn:
        rows = conn.execute(sql, params).fetchall()
        return [_row_to_incident(r) for r in rows]


def update_incident_status(
    db_path: str, incident_pk: int, tenant_id: str, status: str
) -> dict[str, Any]:
    """Update incident status safely within tenant scope."""
    clean_status = status.strip().title()
    if clean_status not in VALID_STATUSES:
        raise ValueError(f"Invalid status '{status}'.")
    now = utc_now_iso()
    with get_connection(db_path) as conn:
        cur = conn.execute(
            "UPDATE incidents SET status = ?, updated_at = ? WHERE id = ? AND tenant_id = ?",
            (clean_status, now, incident_pk, tenant_id),
        )
        if cur.rowcount == 0:
            raise ValueError("Incident not found for this tenant.")
        row = conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_pk,)).fetchone()
        return _row_to_incident(row)


def record_incident_outcome(
    db_path: str,
    incident_pk: int,
    tenant_id: str,
    findings: str,
    root_cause: str,
    resolution_steps: str | list[str],
    outcome_status: str,
    new_status: str = "Resolved",
) -> dict[str, Any]:
    """Persist analyst-verified investigation findings, root cause, and resolution."""
    if new_status not in VALID_STATUSES:
        new_status = "Resolved"

    if isinstance(resolution_steps, list):
        steps_text = json.dumps([s.strip() for s in resolution_steps if str(s).strip()])
    else:
        steps_list = [line.strip() for line in str(resolution_steps).splitlines() if line.strip()]
        steps_text = json.dumps(steps_list)

    now = utc_now_iso()
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            UPDATE incidents
            SET investigation_findings = ?,
                confirmed_root_cause = ?,
                resolution_steps = ?,
                outcome_status = ?,
                status = ?,
                updated_at = ?
            WHERE id = ? AND tenant_id = ?
            """,
            (
                findings.strip()[:4000],
                root_cause.strip()[:2000],
                steps_text,
                outcome_status.strip()[:200],
                new_status,
                now,
                incident_pk,
                tenant_id,
            ),
        )
        if cur.rowcount == 0:
            raise ValueError("Incident not found for this tenant.")
        row = conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_pk,)).fetchone()
        return _row_to_incident(row)


def save_analysis(
    db_path: str,
    incident_pk: int,
    tenant_id: str,
    analysis_data: dict[str, Any],
) -> dict[str, Any]:
    """Store an AI analysis run linked to an incident."""
    now = utc_now_iso()
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO analyses (
                incident_pk, tenant_id, model_used, analysis_mode, summary,
                threat_classification, severity_assessment,
                confirmed_evidence_json, suspicious_indicators_json,
                possible_explanations_json, investigation_checklist_json,
                recommended_actions_json, additional_info_needed_json,
                confidence_note, memory_influence_explanation,
                recalled_memories_json, hindsight_reflection,
                raw_response_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                incident_pk,
                tenant_id,
                analysis_data.get("model_used", "unknown"),
                analysis_data.get("analysis_mode", "initial_no_memory"),
                analysis_data.get("summary", ""),
                analysis_data.get("threat_classification", ""),
                analysis_data.get("severity_assessment", ""),
                json.dumps(analysis_data.get("confirmed_evidence", [])),
                json.dumps(analysis_data.get("suspicious_indicators", [])),
                json.dumps(analysis_data.get("possible_explanations", [])),
                json.dumps(analysis_data.get("investigation_checklist", [])),
                json.dumps(analysis_data.get("recommended_actions", [])),
                json.dumps(analysis_data.get("additional_info_needed", [])),
                analysis_data.get("confidence_note", ""),
                analysis_data.get("memory_influence_explanation", ""),
                json.dumps(analysis_data.get("recalled_memories", [])),
                analysis_data.get("hindsight_reflection", ""),
                json.dumps(analysis_data.get("raw_response", {})),
                now,
            ),
        )
        row = conn.execute("SELECT * FROM analyses WHERE id = ?", (cur.lastrowid,)).fetchone()
        return _row_to_analysis(row)


def _row_to_analysis(row) -> dict[str, Any]:
    data = dict(row)
    json_fields = [
        ("confirmed_evidence_json", "confirmed_evidence", []),
        ("suspicious_indicators_json", "suspicious_indicators", []),
        ("possible_explanations_json", "possible_explanations", []),
        ("investigation_checklist_json", "investigation_checklist", []),
        ("recommended_actions_json", "recommended_actions", []),
        ("additional_info_needed_json", "additional_info_needed", []),
        ("recalled_memories_json", "recalled_memories", []),
        ("raw_response_json", "raw_response", {}),
    ]
    for src, dest, default in json_fields:
        try:
            data[dest] = json.loads(data.get(src) or json.dumps(default))
        except json.JSONDecodeError:
            data[dest] = default
    return data


def get_analyses_for_incident(
    db_path: str, incident_pk: int, tenant_id: str
) -> list[dict[str, Any]]:
    """Return all saved AI analyses for an incident, newest first."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM analyses WHERE incident_pk = ? AND tenant_id = ? ORDER BY id DESC",
            (incident_pk, tenant_id),
        ).fetchall()
        return [_row_to_analysis(r) for r in rows]


def save_feedback(
    db_path: str,
    incident_pk: int,
    tenant_id: str,
    analysis_id: int | None,
    recommendation_useful: int | None,
    root_cause_confirmed: int | None,
    resolution_successful: int | None,
    analyst_notes: str,
    retained_to_hindsight: bool,
    hindsight_document_id: str = "",
) -> dict[str, Any]:
    """Store analyst verification feedback and Hindsight retention reference."""
    now = utc_now_iso()
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO feedback (
                incident_pk, analysis_id, tenant_id,
                recommendation_useful, root_cause_confirmed, resolution_successful,
                analyst_notes, retained_to_hindsight, hindsight_document_id, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                incident_pk,
                analysis_id,
                tenant_id,
                recommendation_useful,
                root_cause_confirmed,
                resolution_successful,
                analyst_notes.strip()[:2000],
                1 if retained_to_hindsight else 0,
                hindsight_document_id,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM feedback WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)


def get_feedback_for_incident(
    db_path: str, incident_pk: int, tenant_id: str
) -> list[dict[str, Any]]:
    """Return analyst feedback records for an incident."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM feedback WHERE incident_pk = ? AND tenant_id = ? ORDER BY id DESC",
            (incident_pk, tenant_id),
        ).fetchall()
        return [dict(r) for r in rows]


def log_memory_activity(
    db_path: str,
    tenant_id: str,
    operation: str,
    bank_id: str,
    status: str,
    summary: str,
    incident_pk: int | None = None,
    incident_id: str = "",
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Record a genuine Hindsight API operation (RETAIN, RECALL, REFLECT)."""
    now = utc_now_iso()
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO memory_activity (
                tenant_id, incident_pk, incident_id, operation, bank_id,
                status, summary, details_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                tenant_id,
                incident_pk,
                incident_id,
                operation.upper(),
                bank_id,
                status.upper(),
                summary[:1000],
                json.dumps(details or {}),
                now,
            ),
        )
        row = conn.execute(
            "SELECT * FROM memory_activity WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
        item = dict(row)
        item["details"] = details or {}
        return item


def get_memory_activity(
    db_path: str, tenant_id: str, limit: int = 50
) -> list[dict[str, Any]]:
    """Return real logged Hindsight memory operations for a tenant."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT * FROM memory_activity
            WHERE tenant_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (tenant_id, limit),
        ).fetchall()
        results = []
        for r in rows:
            item = dict(r)
            try:
                item["details"] = json.loads(item.get("details_json") or "{}")
            except json.JSONDecodeError:
                item["details"] = {}
            results.append(item)
        return results


def get_dashboard_stats(db_path: str, tenant_id: str) -> dict[str, Any]:
    """Aggregate KPI counts and chart distributions for a tenant."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT severity, status, category, timestamp FROM incidents WHERE tenant_id = ?",
            (tenant_id,),
        ).fetchall()

        total = len(rows)
        severity_counts = {s: 0 for s in VALID_SEVERITIES}
        status_counts = {s: 0 for s in VALID_STATUSES}
        category_counts: dict[str, int] = {}
        date_counts: dict[str, int] = {}

        for row in rows:
            sev = row["severity"]
            st = row["status"]
            cat = row["category"]
            ts = str(row["timestamp"] or "")[:10]
            if sev in severity_counts:
                severity_counts[sev] += 1
            if st in status_counts:
                status_counts[st] += 1
            category_counts[cat] = category_counts.get(cat, 0) + 1
            if ts:
                date_counts[ts] = date_counts.get(ts, 0) + 1

        daily_trends = {k: date_counts[k] for k in sorted(date_counts.keys())}
        resolved_count = status_counts["Resolved"] + status_counts["Closed"]
        open_count = total - resolved_count
        active_investigations = (
            status_counts["Open"]
            + status_counts["Investigating"]
            + status_counts["Contained"]
        )

        mem_counts = conn.execute(
            """
            SELECT operation, status, COUNT(*) as cnt
            FROM memory_activity
            WHERE tenant_id = ?
            GROUP BY operation, status
            """,
            (tenant_id,),
        ).fetchall()

        retain_ok = 0
        recall_ok = 0
        reflect_ok = 0
        for mr in mem_counts:
            if mr["status"] == "SUCCESS":
                if mr["operation"] == "RETAIN":
                    retain_ok += mr["cnt"]
                elif mr["operation"] == "RECALL":
                    recall_ok += mr["cnt"]
                elif mr["operation"] == "REFLECT":
                    reflect_ok += mr["cnt"]

        similar_row = conn.execute(
            """
            SELECT COUNT(*) as cnt
            FROM analyses
            WHERE tenant_id = ? AND analysis_mode = 'memory_augmented'
            """,
            (tenant_id,),
        ).fetchone()

        feedback_row = conn.execute(
            """
            SELECT
                COUNT(*) as total_feedback,
                SUM(CASE WHEN recommendation_useful = 1 THEN 1 ELSE 0 END) as useful_count,
                SUM(CASE WHEN root_cause_confirmed = 1 THEN 1 ELSE 0 END) as root_cause_ok,
                SUM(CASE WHEN resolution_successful = 1 THEN 1 ELSE 0 END) as resolution_ok
            FROM feedback
            WHERE tenant_id = ?
            """,
            (tenant_id,),
        ).fetchone()

    return {
        "total_incidents": total,
        "critical_incidents": severity_counts["Critical"],
        "high_incidents": severity_counts["High"],
        "medium_incidents": severity_counts["Medium"],
        "low_incidents": severity_counts["Low"],
        "resolved_incidents": resolved_count,
        "open_incidents": open_count,
        "active_investigations": active_investigations,
        "similar_incidents_identified": similar_row["cnt"] if similar_row else 0,
        "severity_counts": severity_counts,
        "status_counts": status_counts,
        "category_counts": category_counts,
        "daily_trends": daily_trends,
        "memory_counts": {
            "retained": retain_ok,
            "recalled": recall_ok,
            "reflected": reflect_ok,
        },
        "feedback_stats": {
            "total": feedback_row["total_feedback"] or 0,
            "useful": feedback_row["useful_count"] or 0,
            "root_cause_confirmed": feedback_row["root_cause_ok"] or 0,
            "resolution_successful": feedback_row["resolution_ok"] or 0,
        },
    }


def export_incidents_csv(db_path: str, tenant_id: str) -> str:
    """Export all tenant incidents and verified outcomes as a CSV string."""
    incidents = list_incidents(db_path, tenant_id=tenant_id)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Incident ID",
            "Title",
            "Category",
            "Severity",
            "Status",
            "Timestamp",
            "Source IP",
            "Destination IP",
            "Affected System/User",
            "Investigation Findings",
            "Confirmed Root Cause",
            "Resolution Steps",
            "Outcome Status",
        ]
    )
    for inc in incidents:
        writer.writerow(
            [
                inc["incident_id"],
                inc["title"],
                inc["category"],
                inc["severity"],
                inc["status"],
                inc["timestamp"],
                inc.get("source_ip", ""),
                inc.get("destination_ip", ""),
                inc.get("affected_entity", ""),
                inc.get("investigation_findings", ""),
                inc.get("confirmed_root_cause", ""),
                "; ".join(inc.get("resolution_steps_list", [])),
                inc.get("outcome_status", ""),
            ]
        )
    return output.getvalue()


def load_sample_dataset(sample_path: str | Path) -> dict[str, Any]:
    """Load sample simulated incidents JSON from disk."""
    with open(sample_path, "r", encoding="utf-8") as fh:
        return json.load(fh)
