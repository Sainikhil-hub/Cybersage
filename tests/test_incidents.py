"""Tests for incident persistence, validation, upload parsing, and Flask routes."""

from __future__ import annotations

import io
import json

import pytest

from app import create_app
from config import Config
from models.database import init_db
from services import incident_service


@pytest.fixture()
def temp_config(tmp_path):
    db_file = tmp_path / "test_cybersage.db"
    cfg = Config(
        DATABASE_PATH=str(db_file),
        HINDSIGHT_API_KEY="",
        GROQ_API_KEY="",
    )
    init_db(cfg.DATABASE_PATH)
    return cfg


def test_create_and_isolate_tenant_incidents(temp_config):
    inc_a = incident_service.create_incident(
        temp_config.DATABASE_PATH,
        {
            "incident_id": "INC-001",
            "tenant_id": "tenant-alpha",
            "title": "Suspicious login from simulation IP",
            "category": "Suspicious Login Activity",
            "description": "14 failed attempts followed by off-hours login.",
            "source_ip": "192.0.2.45",
            "severity": "Medium",
        },
    )
    assert inc_a["incident_id"] == "INC-001"
    assert inc_a["status"] == "Open"

    # Tenant Beta must NOT be able to read Tenant Alpha's record
    assert (
        incident_service.get_incident(
            temp_config.DATABASE_PATH, inc_a["id"], "tenant-beta"
        )
        is None
    )
    assert (
        incident_service.list_incidents(temp_config.DATABASE_PATH, "tenant-beta") == []
    )


def test_invalid_ip_and_duplicate_code_rejected(temp_config):
    with pytest.raises(ValueError, match="valid IPv4/IPv6"):
        incident_service.create_incident(
            temp_config.DATABASE_PATH,
            {
                "tenant_id": "org-test",
                "title": "Invalid IP test incident",
                "category": "Other",
                "description": "Testing invalid source IP validation.",
                "source_ip": "999.999.1.1",
                "severity": "Low",
            },
        )

    incident_service.create_incident(
        temp_config.DATABASE_PATH,
        {
            "incident_id": "INC-101",
            "tenant_id": "org-test",
            "title": "First valid incident",
            "category": "Malware Alert",
            "description": "Valid malware alert description here.",
            "severity": "High",
        },
    )
    with pytest.raises(ValueError, match="already exists"):
        incident_service.create_incident(
            temp_config.DATABASE_PATH,
            {
                "incident_id": "INC-101",
                "tenant_id": "org-test",
                "title": "Duplicate incident ID",
                "category": "Malware Alert",
                "description": "Should fail due to duplicate incident_id.",
                "severity": "High",
            },
        )


def test_parse_uploaded_reports():
    txt_report = (
        b"Title: Bruteforce burst on VPN\n"
        b"Category: Brute-Force Attack\n"
        b"Severity: High\n"
        b"Source IP: 192.0.2.90\n"
        b"Affected User: j.doe@sim-corp.example\n"
        b"Observed 42 failed SSH logins within 3 minutes.\n"
    )
    parsed = incident_service.parse_uploaded_report("vpn_alert.log", txt_report)
    assert parsed["title"] == "Bruteforce burst on VPN"
    assert parsed["category"] == "Brute-Force Attack"
    assert parsed["severity"] == "High"
    assert parsed["source_ip"] == "192.0.2.90"
    assert "42 failed SSH logins" in parsed["description"]

    json_payload = json.dumps(
        {
            "incident_id": "INC-777",
            "title": "JSON Phishing Alert",
            "category": "Phishing Incident",
            "description": "Simulated macro document opened by user.",
            "severity": "Medium",
        }
    ).encode("utf-8")
    parsed_json = incident_service.parse_uploaded_report("alert.json", json_payload)
    assert parsed_json["incident_id"] == "INC-777"
    assert parsed_json["category"] == "Phishing Incident"

    with pytest.raises(ValueError, match="Unsupported file type"):
        incident_service.parse_uploaded_report("malware.exe", b"MZ...")


def test_flask_routes_end_to_end(temp_config):
    app = create_app(config=temp_config)
    app.config["TESTING"] = True
    client = app.test_client()

    # Dashboard loads
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"Security Operations Dashboard" in resp.data

    # Load Demo INC-001
    resp = client.post(
        "/incidents/load-demo",
        data={"incident_code": "INC-001"},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"INC-001" in resp.data

    # Search incidents
    resp = client.get("/incidents/?q=192.0.2.45&severity=Medium")
    assert resp.status_code == 200
    assert b"INC-001" in resp.data

    # Upload report form prefill
    resp = client.post(
        "/incidents/upload",
        data={"report_file": (io.BytesIO(b"Title: Uploaded Log\nAlert triggered."), "test.txt")},
        content_type="multipart/form-data",
    )
    assert resp.status_code == 200
    assert b"Uploaded Log" in resp.data

    # Analytics, Reports, Memory, Investigation, Settings pages load cleanly
    for route in ["/analytics", "/reports", "/memory", "/investigation", "/settings"]:
        assert client.get(route).status_code == 200

    csv_resp = client.get("/reports/export.csv")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.content_type
    assert b"INC-001" in csv_resp.data


def test_flask_analyze_and_feedback_routes(temp_config):
    from types import SimpleNamespace
    from services.ai_service import AIService
    from services.hindsight_service import HindsightService
    from tests.test_hindsight import InMemoryHindsightClient

    cfg = Config(
        DATABASE_PATH=temp_config.DATABASE_PATH,
        HINDSIGHT_API_KEY="hsk_route_test",
        GROQ_API_KEY="gsk_route_test",
    )
    fake_hs_sdk = InMemoryHindsightClient()
    hs = HindsightService(cfg, client_factory=lambda _u, _k, _t: fake_hs_sdk)

    def fake_groq(_key):
        payload = {
            "summary": "Route test summary",
            "threat_classification": "Credential Access",
            "severity_assessment": "Medium",
            "confirmed_evidence": ["14 failed logins"],
            "suspicious_indicators": ["Off-hours login"],
            "possible_explanations": ["Compromised password"],
            "investigation_checklist": ["Check auth logs"],
            "recommended_actions": ["Propose password reset"],
            "additional_info_needed": ["MFA logs"],
            "confidence_note": "Simulated route test",
            "memory_influence_explanation": "Baseline or recalled context",
        }
        return SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(
                    create=lambda **_kw: SimpleNamespace(
                        choices=[
                            SimpleNamespace(
                                message=SimpleNamespace(content=json.dumps(payload))
                            )
                        ]
                    )
                )
            )
        )

    ai = AIService(cfg, client_factory=fake_groq)
    app = create_app(config=cfg, hindsight_service=hs, ai_service=ai)
    app.config["TESTING"] = True
    client = app.test_client()

    client.post("/incidents/load-demo", data={"incident_code": "INC-001"})
    inc1 = incident_service.get_incident_by_code(
        cfg.DATABASE_PATH, "INC-001", cfg.DEFAULT_TENANT_ID
    )

    resp_analyze = client.post(
        f"/incidents/{inc1['id']}/analyze",
        data={"use_memory": "1"},
        follow_redirects=True,
    )
    assert resp_analyze.status_code == 200
    assert b"Route test summary" in resp_analyze.data

    resp_feedback = client.post(
        f"/incidents/{inc1['id']}/feedback",
        data={
            "investigation_findings": "Confirmed legacy token login.",
            "confirmed_root_cause": "Compromised credentials",
            "resolution_steps": "Reset password\nRevoke sessions",
            "outcome_status": "Resolved - Successful",
            "recommendation_useful": "1",
            "root_cause_confirmed": "1",
            "resolution_successful": "1",
            "retain_to_hindsight": "1",
        },
        follow_redirects=True,
    )
    assert resp_feedback.status_code == 200
    assert b"retained experience to Hindsight" in resp_feedback.data

    # Follow-up Q&A API (valid & empty validation)
    bad_ask = client.post(f"/api/incidents/{inc1['id']}/ask", json={"question": ""})
    assert bad_ask.status_code == 400

    # Create INC-002 with immediate AI investigation & test follow-up Q&A
    resp_new = client.post(
        "/incidents/new",
        data={
            "incident_id": "INC-002",
            "title": "Follow-up test suspicious login",
            "category": "Suspicious Login Activity",
            "severity": "High",
            "description": "Repeated failed attempts followed by off-hours login.",
            "source_ip": "192.0.2.88",
            "submit_action": "analyze",
        },
        follow_redirects=True,
    )
    assert resp_new.status_code == 200
    assert b"Route test summary" in resp_new.data

    inc2 = incident_service.get_incident_by_code(
        cfg.DATABASE_PATH, "INC-002", cfg.DEFAULT_TENANT_ID
    )
    good_ask = client.post(
        f"/api/incidents/{inc2['id']}/ask",
        json={"question": "Have we encountered a similar incident before?"},
    )
    assert good_ask.status_code == 200
    ask_json = good_ask.get_json()
    assert ask_json["ok"] is True
    assert ask_json["recalled_count"] >= 1


