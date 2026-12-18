r"""Idempotent demo-data seeding and safe reset utility for CyberSage.

Usage:
    .\.venv\Scripts\python.exe scripts\manage_demo_data.py --seed
    .\.venv\Scripts\python.exe scripts\manage_demo_data.py --seed --all
    .\.venv\Scripts\python.exe scripts\manage_demo_data.py --reset-demo
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from config import Config
from models.database import get_connection, init_db
from services import incident_service


def seed_demo_data(
    db_path: str,
    tenant_id: str,
    include_additional: bool = False,
) -> dict[str, int]:
    """Load simulated sample incidents idempotently without duplicating existing IDs."""
    init_db(db_path)
    dataset = incident_service.load_sample_dataset(ROOT / "data" / "sample_incidents.json")
    items = list(dataset.get("demo_sequence", []))
    if include_additional:
        items.extend(dataset.get("additional_samples", []))

    created = 0
    skipped = 0
    for item in items:
        existing = incident_service.get_incident_by_code(
            db_path, item["incident_id"], tenant_id
        )
        if existing:
            skipped += 1
            continue
        payload = dict(item)
        payload["tenant_id"] = tenant_id
        payload["is_simulated"] = 1
        incident_service.create_incident(db_path, payload)
        created += 1

    return {"created": created, "skipped": skipped, "total_considered": len(items)}


def reset_demo_data(db_path: str, tenant_id: str) -> dict[str, int]:
    """Safely delete ONLY simulated (is_simulated=1) incidents for one tenant.

    Preserves manual/non-simulated incidents (is_simulated=0), other tenants'
    records, and external Hindsight cloud memories.
    """
    init_db(db_path)
    with get_connection(db_path) as conn:
        sim_rows = conn.execute(
            "SELECT id FROM incidents WHERE tenant_id = ? AND is_simulated = 1",
            (tenant_id,),
        ).fetchall()
        sim_ids = [r["id"] for r in sim_rows]
        if not sim_ids:
            return {"deleted_incidents": 0, "deleted_memory_logs": 0}

        placeholders = ",".join("?" for _ in sim_ids)
        mem_cur = conn.execute(
            f"DELETE FROM memory_activity WHERE tenant_id = ? AND incident_pk IN ({placeholders})",
            [tenant_id, *sim_ids],
        )
        inc_cur = conn.execute(
            f"DELETE FROM incidents WHERE tenant_id = ? AND id IN ({placeholders})",
            [tenant_id, *sim_ids],
        )
        return {
            "deleted_incidents": inc_cur.rowcount,
            "deleted_memory_logs": mem_cur.rowcount,
        }


def main() -> int:
    parser = argparse.ArgumentParser(description="CyberSage demo data seed/reset tool")
    parser.add_argument("--seed", action="store_true", help="Seed simulated incidents safely")
    parser.add_argument(
        "--all",
        action="store_true",
        help="With --seed, include additional samples covering all categories",
    )
    parser.add_argument(
        "--reset-demo",
        action="store_true",
        help="Delete only simulated demo records (is_simulated=1) for the target tenant",
    )
    parser.add_argument("--tenant", default="", help="Override target tenant_id")
    args = parser.parse_args()

    cfg = Config()
    tenant_id = incident_service.sanitize_tenant_id(
        args.tenant or cfg.DEFAULT_TENANT_ID, default=cfg.DEFAULT_TENANT_ID
    )

    if not args.seed and not args.reset_demo:
        parser.print_help()
        return 1

    if args.reset_demo:
        res = reset_demo_data(cfg.DATABASE_PATH, tenant_id)
        print(
            f"[RESET] Tenant '{tenant_id}': removed {res['deleted_incidents']} simulated "
            f"incident(s) and {res['deleted_memory_logs']} linked memory activity row(s). "
            "Non-simulated incidents, other tenants, and Hindsight Cloud banks were left intact."
        )

    if args.seed:
        res = seed_demo_data(cfg.DATABASE_PATH, tenant_id, include_additional=args.all)
        print(
            f"[SEED] Tenant '{tenant_id}': created {res['created']}, skipped existing "
            f"{res['skipped']} (total considered: {res['total_considered']})."
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
