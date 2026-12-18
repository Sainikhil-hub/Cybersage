# CyberSage Testing, Seeding & Validation Guide

## 1. Automated Unit & Security Test Suite

Run the `pytest` suite (uses isolated temporary SQLite databases and mocked API clients so it runs offline in seconds):

```powershell
.\.venv\Scripts\pytest.exe -v
```

### What the 16 Tests Cover
- `tests/test_incidents.py` — SQLite CRUD, tenant isolation, IP/input validation, `.txt`/`.log`/`.json` upload parsing, Flask routes (`/`, `/incidents/`, `/analytics`, `/reports`, `/reports/export.csv`, `/memory`, `/investigation`, `/settings`), immediate analyze on submit, feedback retention, and `/api/incidents/<id>/ask` follow-up Q&A.
- `tests/test_ai_service.py` — `<UNTRUSTED_INCIDENT_DATA>` prompt isolation, `<think>` tag stripping, missing API key handling, and automatic fallback from `openai/gpt-oss-120b` to `qwen/qwen3-32b`.
- `tests/test_hindsight.py` — Tenant-isolated `bank_id` naming, non-faking behavior when key is missing, and full `retain -> recall -> reflect` loop.
- `tests/test_security_and_workflows.py` — `/health` check, zero secret leakage in rendered HTML, SQL injection safety in search, prompt-injection upload resilience, cross-tenant route isolation, controlled Hindsight unavailability (`ERROR` logging without faking), and idempotent seed/safe demo reset.

---

## 2. Managing Simulated Demo Data Safely

All built-in sample records in `data/sample_incidents.json` are explicitly marked as simulated (`is_simulated=1`) and use RFC 5737 documentation IPs (`192.0.2.x`, `198.51.100.x`, `203.0.113.x`).

### Seed Demo Incidents (Safe to Re-Run)
```powershell
# Load core 3-incident memory demo sequence (INC-001, INC-002, INC-003)
.\.venv\Scripts\python.exe scripts\manage_demo_data.py --seed

# Load all 8 sample incidents covering all security categories
.\.venv\Scripts\python.exe scripts\manage_demo_data.py --seed --all
```
Re-running `--seed` skips any existing `incident_id` for that tenant and never creates duplicates.

### Reset Simulated Demo Data Safely
```powershell
.\.venv\Scripts\python.exe scripts\manage_demo_data.py --reset-demo
```
This removes **only** `is_simulated = 1` records for the active tenant (`DEFAULT_TENANT_ID`, or pass `--tenant <id>`). It preserves:
- Any manual/non-simulated incidents (`is_simulated = 0`),
- Incidents belonging to other tenants, and
- External Hindsight Cloud memory banks (to start a completely clean Hindsight memory baseline for a fresh demo, switch to a new tenant ID in **Settings** such as `org-cybersage-demo-v2`).

---

## 3. Live End-to-End QA Suite (Real Hindsight Cloud + Groq)

With real `HINDSIGHT_API_KEY` and `GROQ_API_KEY` in `.env`, run:

```powershell
.\.venv\Scripts\python.exe scripts\qa_live_suite.py
```

This executes live verification of:
1. **Test 1:** Clean isolated Hindsight bank -> `INC-001` baseline (`initial_no_memory`) -> `retain()`.
2. **Test 2:** `INC-002` -> Hindsight `recall()` retrieves `INC-001` -> `memory_augmented` analysis -> `retain()`.
3. **Test 3:** `INC-003` -> accumulated recall + `reflect()` cross-incident pattern synthesis.
4. **Test 4:** Fresh Python subprocess restart -> verifies retained Hindsight memories persist across process restarts.
5. **Test 5:** Controlled Hindsight unreachable port test -> confirms explicit `ERROR` status without faking.
6. **Test 6:** Live Groq analysis across all 6 categories (`Suspicious Login Activity`, `Brute-Force Attack`, `Phishing Incident`, `Suspicious Network Traffic`, `Unauthorized Access`, `Malware Alert`) + live follow-up Q&A (`/api/incidents/<id>/ask`).
