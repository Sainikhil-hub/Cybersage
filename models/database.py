"""SQLite database connection helper and schema initialization."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS incidents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    incident_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL DEFAULT 'org-cybersage-demo',
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    description TEXT NOT NULL,
    source_ip TEXT DEFAULT '',
    destination_ip TEXT DEFAULT '',
    affected_entity TEXT DEFAULT '',
    severity TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Open',
    timestamp TEXT NOT NULL,
    observations TEXT DEFAULT '',
    is_simulated INTEGER NOT NULL DEFAULT 1,
    investigation_findings TEXT DEFAULT '',
    confirmed_root_cause TEXT DEFAULT '',
    resolution_steps TEXT DEFAULT '',
    outcome_status TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(tenant_id, incident_id)
);

CREATE TABLE IF NOT EXISTS analyses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    incident_pk INTEGER NOT NULL,
    tenant_id TEXT NOT NULL,
    model_used TEXT NOT NULL,
    analysis_mode TEXT NOT NULL,
    summary TEXT NOT NULL,
    threat_classification TEXT DEFAULT '',
    severity_assessment TEXT DEFAULT '',
    confirmed_evidence_json TEXT DEFAULT '[]',
    suspicious_indicators_json TEXT DEFAULT '[]',
    possible_explanations_json TEXT DEFAULT '[]',
    investigation_checklist_json TEXT DEFAULT '[]',
    recommended_actions_json TEXT DEFAULT '[]',
    additional_info_needed_json TEXT DEFAULT '[]',
    confidence_note TEXT DEFAULT '',
    memory_influence_explanation TEXT DEFAULT '',
    recalled_memories_json TEXT DEFAULT '[]',
    hindsight_reflection TEXT DEFAULT '',
    raw_response_json TEXT DEFAULT '{}',
    created_at TEXT NOT NULL,
    FOREIGN KEY (incident_pk) REFERENCES incidents(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    incident_pk INTEGER NOT NULL,
    analysis_id INTEGER,
    tenant_id TEXT NOT NULL,
    recommendation_useful INTEGER,
    root_cause_confirmed INTEGER,
    resolution_successful INTEGER,
    analyst_notes TEXT DEFAULT '',
    retained_to_hindsight INTEGER NOT NULL DEFAULT 0,
    hindsight_document_id TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (incident_pk) REFERENCES incidents(id) ON DELETE CASCADE,
    FOREIGN KEY (analysis_id) REFERENCES analyses(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS memory_activity (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id TEXT NOT NULL,
    incident_pk INTEGER,
    incident_id TEXT DEFAULT '',
    operation TEXT NOT NULL,
    bank_id TEXT NOT NULL,
    status TEXT NOT NULL,
    summary TEXT NOT NULL,
    details_json TEXT DEFAULT '{}',
    created_at TEXT NOT NULL,
    FOREIGN KEY (incident_pk) REFERENCES incidents(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_incidents_tenant_status
    ON incidents (tenant_id, status, severity);
CREATE INDEX IF NOT EXISTS idx_analyses_incident
    ON analyses (incident_pk, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_memory_activity_tenant
    ON memory_activity (tenant_id, created_at DESC);
"""


def init_db(db_path: str) -> None:
    """Create parent directory and initialize SQLite tables if missing."""
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    try:
        conn.executescript(SCHEMA_SQL)
        conn.commit()
    finally:
        conn.close()


@contextmanager
def get_connection(db_path: str) -> Iterator[sqlite3.Connection]:
    """Yield a SQLite connection with Row factory and foreign keys enabled."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
