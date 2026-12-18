r"""Live QA suite verifying Hindsight Tests 1-5 and all 6 AI investigation categories.

Usage:
    .\.venv\Scripts\python.exe scripts\qa_live_suite.py
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import create_app
from config import Config
from models.database import init_db
from services import incident_service
from services.analysis_service import AnalysisService
from services.hindsight_service import HindsightService


def _assert_ai_fields(analysis: dict, label: str) -> None:
    required_str = ["summary", "threat_classification", "severity_assessment", "confidence_note"]
    required_lists = [
        "confirmed_evidence",
        "suspicious_indicators",
        "possible_explanations",
        "investigation_checklist",
        "recommended_actions",
    ]
    for key in required_str:
        assert analysis.get(key), f"{label}: missing {key}"
    for key in required_lists:
        assert isinstance(analysis.get(key), list) and len(analysis[key]) >= 1, (
            f"{label}: empty or invalid list {key}"
        )


def main() -> int:
    base_cfg = Config()
    if not base_cfg.hindsight_configured or not base_cfg.groq_configured:
        print("ERROR: Real HINDSIGHT_API_KEY and GROQ_API_KEY must be set in .env.")
        return 1

    qa_db = ROOT / "data" / "qa_live.db"
    if qa_db.exists():
        qa_db.unlink()

    cfg = replace(base_cfg, DATABASE_PATH=str(qa_db))
    init_db(cfg.DATABASE_PATH)
    tenant = f"qa-run-{int(time.time())}"
    dataset = incident_service.load_sample_dataset(ROOT / "data" / "sample_incidents.json")
    all_samples = {
        item["incident_id"]: item
        for item in dataset["demo_sequence"] + dataset["additional_samples"]
    }

    orch = AnalysisService(cfg)

    # --- TEST 1: First incident (clean isolated bank -> baseline -> retain) ---
    print("[Test 1] Submitting INC-001 on clean isolated Hindsight bank...")
    inc1 = incident_service.create_incident(
        cfg.DATABASE_PATH, dict(all_samples["INC-001"], tenant_id=tenant)
    )
    res1 = orch.run_investigation(inc1["id"], tenant, use_memory=True)
    assert res1["ok"], res1["error"]
    assert res1["analysis"]["analysis_mode"] == "initial_no_memory", res1["analysis"]["analysis_mode"]
    assert res1["analysis"]["recalled_memories"] == []
    _assert_ai_fields(res1["analysis"], "Test 1 INC-001")

    out1 = all_samples["INC-001"]["suggested_outcome"]
    ver1 = orch.verify_and_retain_outcome(
        incident_pk=inc1["id"],
        tenant_id=tenant,
        analysis_id=res1["analysis"]["id"],
        findings=out1["findings"],
        root_cause=out1["root_cause"],
        resolution_steps="\n".join(out1["resolution_steps"]),
        outcome_status=out1["outcome_status"],
        recommendation_useful=1,
        root_cause_confirmed=1,
        resolution_successful=1,
        analyst_notes="QA Test 1 retain",
        retain_memory=True,
    )
    assert ver1["retain_result"]["ok"], ver1["retain_result"]
    print(" -> Test 1 PASSED (baseline 0 memories -> retained INC-001).")

    # --- TEST 2: Related incident (recall INC-001 -> reflect -> retain INC-002) ---
    print("[Test 2] Submitting INC-002 and verifying live Hindsight recall...")
    inc2 = incident_service.create_incident(
        cfg.DATABASE_PATH, dict(all_samples["INC-002"], tenant_id=tenant)
    )
    res2 = orch.run_investigation(inc2["id"], tenant, use_memory=True)
    assert res2["ok"], res2["error"]
    assert res2["analysis"]["analysis_mode"] == "memory_augmented"
    assert len(res2["analysis"]["recalled_memories"]) >= 1
    _assert_ai_fields(res2["analysis"], "Test 2 INC-002")

    out2 = all_samples["INC-002"]["suggested_outcome"]
    ver2 = orch.verify_and_retain_outcome(
        incident_pk=inc2["id"],
        tenant_id=tenant,
        analysis_id=res2["analysis"]["id"],
        findings=out2["findings"],
        root_cause=out2["root_cause"],
        resolution_steps="\n".join(out2["resolution_steps"]),
        outcome_status=out2["outcome_status"],
        recommendation_useful=1,
        root_cause_confirmed=1,
        resolution_successful=1,
        analyst_notes="QA Test 2 retain",
        retain_memory=True,
    )
    assert ver2["retain_result"]["ok"], ver2["retain_result"]
    print(
        f" -> Test 2 PASSED (recalled {len(res2['analysis']['recalled_memories'])} memory item(s); retained INC-002)."
    )

    # --- TEST 3: Accumulated memory on INC-003 ---
    print("[Test 3] Submitting INC-003 for accumulated memory & reflection...")
    inc3 = incident_service.create_incident(
        cfg.DATABASE_PATH, dict(all_samples["INC-003"], tenant_id=tenant)
    )
    res3 = orch.run_investigation(inc3["id"], tenant, use_memory=True)
    assert res3["ok"], res3["error"]
    assert res3["analysis"]["analysis_mode"] == "memory_augmented"
    assert len(res3["analysis"]["recalled_memories"]) >= 1
    assert res3["analysis"]["hindsight_reflection"]
    _assert_ai_fields(res3["analysis"], "Test 3 INC-003")
    print(
        f" -> Test 3 PASSED (recalled {len(res3['analysis']['recalled_memories'])} item(s) + reflection generated)."
    )

    # --- TEST 4: Persistence across application restart (fresh Python subprocess) ---
    print("[Test 4] Verifying memory persistence across fresh process restart...")
    restart_code = (
        "import sys; from dataclasses import replace; "
        "from config import Config; from services import incident_service; "
        "from services.analysis_service import AnalysisService; "
        f"cfg = replace(Config(), DATABASE_PATH={str(qa_db)!r}); "
        "orch = AnalysisService(cfg); "
        f"inc = incident_service.create_incident(cfg.DATABASE_PATH, {{'incident_id': 'INC-RESTART', 'tenant_id': {tenant!r}, "
        "'title': 'Post-restart suspicious login burst', 'category': 'Suspicious Login Activity', "
        "'description': '16 failed logins followed by off-hours legacy token auth from 192.0.2.77.', "
        "'source_ip': '192.0.2.77', 'severity': 'Medium'}); "
        "res = orch.run_investigation(inc['id'], "
        f"{tenant!r}, use_memory=True); "
        "assert res['ok'], res['error']; "
        "assert res['analysis']['analysis_mode'] == 'memory_augmented'; "
        "assert len(res['analysis']['recalled_memories']) >= 1; "
        "print('RESTART_OK', len(res['analysis']['recalled_memories']))"
    )
    proc = subprocess.run(
        [sys.executable, "-c", restart_code],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=90,
    )
    assert proc.returncode == 0, f"Restart subprocess failed:\n{proc.stdout}\n{proc.stderr}"
    assert "RESTART_OK" in proc.stdout
    print(" -> Test 4 PASSED:", proc.stdout.strip())

    # --- TEST 5: Controlled Hindsight unavailability failure test ---
    print("[Test 5] Testing controlled Hindsight unavailability...")
    down_cfg = replace(cfg, HINDSIGHT_BASE_URL="http://127.0.0.1:59999", HINDSIGHT_TIMEOUT=2.0)
    down_hs = HindsightService(down_cfg)
    recall_down = down_hs.recall_similar_incidents(tenant, inc1)
    retain_down = down_hs.retain_incident_experience(tenant, inc1)
    assert recall_down["ok"] is False and recall_down["status"] == "ERROR"
    assert retain_down["ok"] is False and retain_down["status"] == "ERROR"
    print(" -> Test 5 PASSED (Hindsight outage returned explicit ERROR status without faking).")

    # --- TEST 6: All 6 AI Investigation Categories + Live Follow-up Q&A ---
    print("[Test 6] Testing all 6 incident categories + live follow-up Q&A...")
    for code in ["INC-006", "INC-004", "INC-007", "INC-008"]:
        inc = incident_service.create_incident(
            cfg.DATABASE_PATH, dict(all_samples[code], tenant_id=tenant)
        )
        res = orch.run_investigation(inc["id"], tenant, use_memory=False)
        assert res["ok"], f"{code} failed: {res['error']}"
        _assert_ai_fields(res["analysis"], code)
        print(f"    - {code} ({all_samples[code]['category']}): OK [{res['analysis']['model_used']}]")

    # Test live Follow-up Q&A endpoint using Flask test client
    app = create_app(config=cfg)
    client = app.test_client()
    with client.session_transaction() as sess:
        sess["tenant_id"] = tenant
    ask_resp = client.post(
        f"/api/incidents/{inc2['id']}/ask",
        json={"question": "Have we seen a similar suspicious login before and what worked?"},
    )
    assert ask_resp.status_code == 200, ask_resp.data
    ask_data = ask_resp.get_json()
    assert ask_data["ok"] is True and ask_data["recalled_count"] >= 1 and ask_data["answer"]
    print(f"    - Live Follow-up Q&A: OK (recalled {ask_data['recalled_count']} items)")

    print("ALL LIVE QA TESTS PASSED!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
