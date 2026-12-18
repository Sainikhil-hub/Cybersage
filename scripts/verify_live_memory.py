r"""Live end-to-end verification script against Hindsight Cloud + Groq API.

Run after filling real HINDSIGHT_API_KEY and GROQ_API_KEY in .env:
    .\.venv\Scripts\python.exe scripts\verify_live_memory.py
"""

from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from config import Config
from models.database import init_db
from services import incident_service
from services.analysis_service import AnalysisService


def main() -> int:
    cfg = Config()
    if not cfg.hindsight_configured or not cfg.groq_configured:
        print("ERROR: Please configure real HINDSIGHT_API_KEY and GROQ_API_KEY in .env first.")
        return 1

    demo_db = str(ROOT / "data" / "live_verify.db")
    cfg = replace(cfg, DATABASE_PATH=demo_db)
    init_db(demo_db)
    tenant = f"{cfg.DEFAULT_TENANT_ID}-live-verify"
    dataset = incident_service.load_sample_dataset(ROOT / "data" / "sample_incidents.json")
    seq = dataset["demo_sequence"]

    orchestrator = AnalysisService(cfg)

    # 1. Submit & analyze INC-001 (baseline)
    inc1_data = dict(seq[0], tenant_id=tenant)
    inc1 = incident_service.get_incident_by_code(demo_db, "INC-001", tenant)
    if not inc1:
        inc1 = incident_service.create_incident(demo_db, inc1_data)

    print(f"[1/4] Analyzing {inc1['incident_id']} (expect empty/baseline memory)...")
    res1 = orchestrator.run_investigation(inc1["id"], tenant, use_memory=True)
    if not res1["ok"]:
        print("FAILED:", res1["error"])
        return 1
    print(" -> Mode:", res1["analysis"]["analysis_mode"])

    # 2. Retain INC-001 verified outcome into Hindsight
    out1 = seq[0]["suggested_outcome"]
    print(f"[2/4] Retaining verified outcome for {inc1['incident_id']} into Hindsight...")
    ver1 = orchestrator.verify_and_retain_outcome(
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
        analyst_notes="Live verification run.",
        retain_memory=True,
    )
    print(" -> Retain status:", ver1["retain_result"]["status"], ver1["retain_result"]["summary"])
    if not ver1["retain_result"]["ok"]:
        print("FAILED retain:", ver1["retain_result"].get("error"))
        return 1

    # 3. Submit & analyze INC-002 (should recall INC-001)
    inc2_data = dict(seq[1], tenant_id=tenant)
    inc2 = incident_service.get_incident_by_code(demo_db, "INC-002", tenant)
    if not inc2:
        inc2 = incident_service.create_incident(demo_db, inc2_data)

    print(f"[3/4] Analyzing {inc2['incident_id']} (expect Hindsight recall of INC-001)...")
    res2 = orchestrator.run_investigation(inc2["id"], tenant, use_memory=True)
    if not res2["ok"]:
        print("FAILED:", res2["error"])
        return 1
    print(" -> Mode:", res2["analysis"]["analysis_mode"])
    print(" -> Recalled count:", len(res2["analysis"]["recalled_memories"]))
    print(" -> Memory Influence:", res2["analysis"]["memory_influence_explanation"])

    # 4. Retain INC-002 & analyze INC-003 (accumulated experience)
    out2 = seq[1]["suggested_outcome"]
    orchestrator.verify_and_retain_outcome(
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
        analyst_notes="Live verification run 2.",
        retain_memory=True,
    )

    inc3_data = dict(seq[2], tenant_id=tenant)
    inc3 = incident_service.get_incident_by_code(demo_db, "INC-003", tenant)
    if not inc3:
        inc3 = incident_service.create_incident(demo_db, inc3_data)

    print(f"[4/4] Analyzing {inc3['incident_id']} (accumulated multi-incident memory)...")
    res3 = orchestrator.run_investigation(inc3["id"], tenant, use_memory=True)
    if not res3["ok"]:
        print("FAILED:", res3["error"])
        return 1
    print(" -> Mode:", res3["analysis"]["analysis_mode"])
    print(" -> Recalled count:", len(res3["analysis"]["recalled_memories"]))
    print(" -> Reflection:", res3["analysis"]["hindsight_reflection"])
    print("LIVE VERIFICATION PASSED!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
