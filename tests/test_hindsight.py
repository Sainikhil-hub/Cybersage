"""Tests for Hindsight integration (retain, recall, reflect) and memory-driven loop."""

from __future__ import annotations

import json
from types import SimpleNamespace

from config import Config
from models.database import init_db
from services import incident_service
from services.ai_service import AIService
from services.analysis_service import AnalysisService
from services.hindsight_service import HindsightService


class InMemoryHindsightClient:
    """Test double matching the verified hindsight_client.Hindsight API surface."""

    def __init__(self):
        self.banks = {}
        self.memories = {}  # bank_id -> list[dict]

    def create_bank(self, bank_id, **kwargs):
        self.banks[bank_id] = kwargs
        self.memories.setdefault(bank_id, [])
        return SimpleNamespace(bank_id=bank_id)

    def retain(self, bank_id, content, timestamp=None, context=None, document_id=None, metadata=None, tags=None, update_mode=None, **kwargs):
        # Verify metadata values strictly conform to dict[str, str]
        if metadata:
            assert all(isinstance(k, str) and isinstance(v, str) for k, v in metadata.items())
        bucket = self.memories.setdefault(bank_id, [])
        if update_mode == "replace" and document_id:
            bucket[:] = [m for m in bucket if m["document_id"] != document_id]
        bucket.append(
            {
                "id": f"mem-{len(bucket)+1}",
                "text": content,
                "type": "experience",
                "context": context,
                "document_id": document_id,
                "metadata": metadata or {},
                "tags": tags or [],
                "occurred_start": timestamp or "",
                "mentioned_at": timestamp or "",
                "scores": {"combined": 0.91},
            }
        )
        return SimpleNamespace(success=True, bank_id=bank_id, items_count=1, operation_id="op-1")

    def recall(self, bank_id, query, **kwargs):
        items = self.memories.get(bank_id, [])
        results = [SimpleNamespace(**item) for item in items]
        return SimpleNamespace(results=results)

    def reflect(self, bank_id, query, **kwargs):
        items = self.memories.get(bank_id, [])
        if not items:
            return SimpleNamespace(text="", based_on=[])
        refs = [m["metadata"].get("incident_id", m["document_id"]) for m in items]
        return SimpleNamespace(
            text=f"Recurring suspicious login pattern observed in {', '.join(refs)}; verify MFA fallback before assuming identical root cause.",
            based_on=refs,
        )


def test_tenant_bank_isolation(tmp_path):
    cfg = Config(
        DATABASE_PATH=str(tmp_path / "db.sqlite"),
        HINDSIGHT_API_KEY="hsk_test_123",
    )
    hs = HindsightService(cfg)
    assert hs.bank_id_for_tenant("Org Alpha") == "cybersage-org-alpha"
    assert hs.bank_id_for_tenant("Org Beta") == "cybersage-org-beta"
    assert hs.bank_id_for_tenant("Org Alpha") != hs.bank_id_for_tenant("Org Beta")


def test_hindsight_missing_key_never_fakes_memories(tmp_path):
    cfg = Config(
        DATABASE_PATH=str(tmp_path / "db.sqlite"),
        HINDSIGHT_BASE_URL="https://api.hindsight.vectorize.io",
        HINDSIGHT_API_KEY="",
    )
    hs = HindsightService(cfg)
    res = hs.recall_similar_incidents("org-demo", {"incident_id": "INC-001", "title": "Test", "category": "Other", "description": "Test description"})
    assert res["ok"] is False
    assert res["status"] == "SKIPPED"
    assert res["memories"] == []


def test_full_retain_recall_reflect_learning_loop(tmp_path):
    db_path = str(tmp_path / "loop.db")
    init_db(db_path)
    cfg = Config(
        DATABASE_PATH=db_path,
        HINDSIGHT_API_KEY="hsk_test_key",
        GROQ_API_KEY="gsk_test_key",
    )

    fake_hindsight_sdk = InMemoryHindsightClient()
    hs = HindsightService(cfg, client_factory=lambda _u, _k, _t: fake_hindsight_sdk)

    def fake_groq_factory(_api_key):
        class FakeCompletions:
            def create(self, **kwargs):
                user_msg = kwargs["messages"][1]["content"]
                has_mem = "NO HISTORICAL MEMORIES RECALLED" not in user_msg
                payload = {
                    "summary": "Memory-informed analysis referencing INC-001." if has_mem else "Initial baseline analysis.",
                    "threat_classification": "Credential Access",
                    "severity_assessment": "Medium",
                    "confirmed_evidence": ["Failed logins followed by off-hours success"],
                    "suspicious_indicators": ["Unusual source IP"],
                    "possible_explanations": ["Compromised credentials", "Authorized automation script"],
                    "investigation_checklist": (
                        ["Check authentication history and legacy MFA fallback (informed by INC-001)"]
                        if has_mem
                        else ["Review authentication logs"]
                    ),
                    "recommended_actions": ["Propose session revocation (requires analyst approval)"],
                    "additional_info_needed": ["Full SSO logs"],
                    "confidence_note": "Do not assume identical root cause without verification.",
                    "memory_influence_explanation": (
                        "Recalled INC-001 from Hindsight showing compromised credentials and legacy auth abuse."
                        if has_mem
                        else "No prior memories available."
                    ),
                }
                return SimpleNamespace(
                    choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))]
                )

        return SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))

    ai = AIService(cfg, client_factory=fake_groq_factory)
    orchestrator = AnalysisService(cfg, hindsight_service=hs, ai_service=ai)

    tenant = "org-cybersage-demo"
    inc1 = incident_service.create_incident(
        db_path,
        {
            "incident_id": "INC-001",
            "tenant_id": tenant,
            "title": "Failed logins followed by unusual success",
            "category": "Suspicious Login Activity",
            "description": "14 failed logins then unusual success from 192.0.2.45.",
            "source_ip": "192.0.2.45",
            "severity": "Medium",
        },
    )

    # Step 1: Analyze INC-001 with empty memory
    run1 = orchestrator.run_investigation(inc1["id"], tenant, use_memory=True)
    assert run1["ok"] is True
    assert run1["analysis"]["analysis_mode"] == "initial_no_memory"
    assert run1["analysis"]["recalled_memories"] == []

    # Step 2: Analyst verifies INC-001 and retains to Hindsight
    outcome1 = orchestrator.verify_and_retain_outcome(
        incident_pk=inc1["id"],
        tenant_id=tenant,
        analysis_id=run1["analysis"]["id"],
        findings="Confirmed legacy auth login from 192.0.2.45.",
        root_cause="Compromised credentials",
        resolution_steps="Reset password\nRevoke active sessions\nReview auth logs",
        outcome_status="Resolved - Successful",
        recommendation_useful=1,
        root_cause_confirmed=1,
        resolution_successful=1,
        analyst_notes="Confirmed in simulation.",
        retain_memory=True,
    )
    assert outcome1["retain_result"]["ok"] is True

    # Step 3: Submit INC-002 and verify Hindsight recall + reflect change the analysis
    inc2 = incident_service.create_incident(
        db_path,
        {
            "incident_id": "INC-002",
            "tenant_id": tenant,
            "title": "Another account with repeated failed logins and unusual sign-in",
            "category": "Suspicious Login Activity",
            "description": "19 failed attempts then unusual login from 192.0.2.88.",
            "source_ip": "192.0.2.88",
            "severity": "Medium",
        },
    )
    run2 = orchestrator.run_investigation(inc2["id"], tenant, use_memory=True)
    assert run2["ok"] is True
    assert run2["analysis"]["analysis_mode"] == "memory_augmented"
    assert len(run2["analysis"]["recalled_memories"]) == 1
    assert "INC-001" in run2["analysis"]["hindsight_reflection"]
    assert "INC-001" in run2["analysis"]["memory_influence_explanation"]

    # Verify real memory activity log recorded RECALL (EMPTY), RETAIN (SUCCESS), RECALL (SUCCESS), REFLECT (SUCCESS)
    activity = incident_service.get_memory_activity(db_path, tenant)
    ops = [(a["operation"], a["status"]) for a in activity]
    assert ("RETAIN", "SUCCESS") in ops
    assert ("RECALL", "SUCCESS") in ops
    assert ("REFLECT", "SUCCESS") in ops
