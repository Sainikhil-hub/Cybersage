# CyberSage Testing & Demonstration Guide

## 1. Automated Test Suite

Run the pytest suite from the project root using the virtual environment:

```powershell
.\.venv\Scripts\pytest.exe -v
```

### What the Tests Cover

- `tests/test_incidents.py` — SQLite schema initialization, CRUD operations, search/filtering, tenant isolation, file-upload parsing, and Flask route integration.
- `tests/test_ai_service.py` — Prompt-injection boundary formatting, structured JSON parsing, Groq fallback model handling, and error handling when the API key is missing or returns malformed responses.
- `tests/test_hindsight.py` — Tenant-isolated `bank_id` construction, structured memory formatting, genuine `Hindsight` client calls (`retain`, `recall`, `reflect`), and graceful degradation when Hindsight is unreachable or returns empty memories.

---

## 2. Live End-to-End Hindsight + Groq Verification

Once you have added real `HINDSIGHT_API_KEY` and `GROQ_API_KEY` values to `.env`, run the live verification script:

```powershell
.\.venv\Scripts\python.exe scripts\verify_live_memory.py
```

This script executes the 3-incident demonstration flow against your live Hindsight Cloud bank and Groq API:
1. Submits **INC-001** (Simulated Suspicious Login Activity from `192.0.2.45`).
2. Runs Initial AI Analysis (before memory exists).
3. Records analyst confirmation & retains verified root cause and resolution into Hindsight (`retain`).
4. Submits **INC-002** (Simulated Suspicious Login Activity from `192.0.2.88`).
5. Recalls **INC-001** from Hindsight (`recall` + `reflect`) and generates memory-informed recommendations while avoiding false root-cause assumptions.
6. Retains **INC-002** and submits **INC-003** (Off-hours credential burst + token replay), verifying multi-incident accumulated memory recall.

---

## 3. Manual Validation Checklist

1. Start CyberSage (`.\.venv\Scripts\python.exe app.py`) and open `http://127.0.0.1:5000`.
2. Submit an incident manually (or upload a `.txt` / `.log` incident report).
3. Confirm the incident appears in **Dashboard** KPIs, charts, and **Incidents** table.
4. Click **Analyze with AI** and confirm:
   - Confirmed findings, suspicious indicators, possible explanations, and checklist appear separately.
   - When no memories exist yet, Hindsight cleanly reports `0 recalled memories` without crashing.
5. Submit analyst feedback + verified root cause + resolution, and click **Verify & Retain to Hindsight**.
6. Confirm a `RETAIN` event appears in the **Memory Activity** log and on the **Historical Memory** page.
7. Submit a second related incident (`INC-002`) and click **Analyze with AI**.
8. Confirm **INC-001** is retrieved by Hindsight (`RECALL` + `REFLECT`) and explicitly referenced in the recommendation rationale.
9. Submit a third incident (`INC-003`) and confirm accumulated pattern recall across prior incidents.
10. Test invalid/empty inputs and missing API keys to confirm clean error banners instead of 500 crashes.
