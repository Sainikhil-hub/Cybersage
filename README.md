# CyberSage — Memory-Powered AI Cybersecurity Incident Response Agent

CyberSage is a Security Operations Center (SOC) incident response workspace built with **Python (Flask)**, **SQLite**, **Groq LLM inference**, and **persistent agent memory via [Hindsight by Vectorize](https://github.com/vectorize-io/hindsight)**.

Instead of treating every security alert like an isolated chat prompt, CyberSage remembers analyst-verified incident findings and resolutions across investigations—recalling relevant past cases, synthesizing recurring attack patterns with Hindsight `reflect()`, and showing side-by-side how persistent memory improves triage recommendations.

> **Safety & Simulation Notice:** All built-in sample incidents (`data/sample_incidents.json`) use simulated entities and RFC 5737 documentation IPs (`192.0.2.x`, `198.51.100.x`, `203.0.113.x`). CyberSage is strictly an advisory decision-support system—it never automatically blocks IP addresses, disables accounts, modifies firewall rules, or deletes files.

---

## Key Features

- **Light SaaS SOC Workspace:** Clean, responsive interface with collapsible sidebar, top search, real-time notifications, KPI cards, and interactive Chart.js visualizations.
- **Incident Management & Report Import:** Create, search, filter, and update incident statuses, or import `.txt`, `.log`, and `.json` incident reports.
- **Structured AI Investigation (8 Expandable Cards):** Separates **Confirmed Evidence**, **Suspicious Indicators**, **Possible Root Causes**, **Investigation Checklist**, **Recommended Actions (Human Approval Required)**, and **Confidence & Uncertainty** using `openai/gpt-oss-120b` with automatic fallback to `qwen/qwen3-32b`.
- **Conversational Follow-Up Q&A:** Analysts can ask incident-specific follow-up questions (`/api/incidents/<id>/ask`) grounded in live Hindsight recall and Groq reasoning.
- **Genuine Hindsight Memory (`retain`, `recall`, `reflect`):** Tenant-isolated memory banks (`cybersage-<tenant_id>`), visible **Before vs. After** comparison (`/investigation`), Memory Insights Explorer (`/memory`), and an audit log of every real memory call.
- **Reports & Export:** Operational summary charts and investigation outcomes on `/reports` with **CSV download** (`/reports/export.csv`) and print-ready PDF export.

---

## Architecture Overview

```
Analyst Browser (HTML5 + Bootstrap 5 + Chart.js)
        │
        ▼
Flask Web Server (app.py, /health)
  ├── routes/dashboard.py   (Overview, Reports, CSV Export, Settings)
  ├── routes/incidents.py   (Incident CRUD, Search/Filter, File Upload, Demo Loader)
  └── routes/agent.py       (AI Investigation, Follow-up Q&A, Memory Insights, Feedback)
        │
        ├── services/incident_service.py  ──► SQLite (models/database.py)
        ├── services/hindsight_service.py ──► Hindsight Cloud (retain / recall / reflect)
        └── services/ai_service.py        ──► Groq API (openai/gpt-oss-120b + qwen/qwen3-32b)
```

See [docs/architecture.md](docs/architecture.md) for detailed architecture and security guardrails.

---

## Technology Stack

- **Backend:** Python 3.11+ (tested on 3.13.9), Flask 3.1.3, Gunicorn (Linux production)
- **Database:** SQLite (`data/cybersage.db`)
- **Persistent Memory:** Hindsight (`hindsight-client==1.3.2`)
- **AI Inference:** Groq (`groq==1.7.0`)
- **Frontend:** HTML5, CSS3, Bootstrap 5.3.3, Bootstrap Icons, Chart.js 4.4.3

---

## Installation & Setup

### 1. Prerequisites & Required Tools
- **Python 3.11+** and **Git**
- **Hindsight Cloud Account:** Sign up at [https://ui.hindsight.vectorize.io](https://ui.hindsight.vectorize.io), apply promo code `MEMHACK1218` in **Billing** for $50 credits, and create an API key in **Settings → API Keys**.
- **Groq API Key:** Create a free key at [https://console.groq.com/](https://console.groq.com/).
- **Band AI Desktop:** Required companion desktop workspace from [https://www.band.ai/](https://www.band.ai/).

### 2. Local Setup
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```
Edit `.env` and set your real `HINDSIGHT_API_KEY` and `GROQ_API_KEY`. (Never commit `.env`—it is excluded by `.gitignore`.)

### 3. Run the Application
```powershell
.\.venv\Scripts\python.exe app.py
```
Open [http://127.0.0.1:5000](http://127.0.0.1:5000) in your browser.

---

## How Hindsight Memory Works in CyberSage

1. **Incident Analysis (`INC-001`):** With an empty tenant bank, `client.recall()` returns 0 matches and CyberSage generates a baseline triage report.
2. **Analyst Verification & Retain:** After confirming findings and resolution steps, the analyst clicks **Verify & Retain to Hindsight**, which calls `client.retain()` with structured metadata and `update_mode="replace"`.
3. **Recall & Reflect (`INC-002` / `INC-003`):** When a related alert arrives, `client.recall()` retrieves `INC-001` and `client.reflect()` synthesizes recurring patterns. Groq combines current indicators with recalled history while explicitly warning analysts not to assume identical root causes without verification.

---

## Demo Commands, Testing & Deployment

- **Seed / Reset Demo Data:**
  ```powershell
  .\.venv\Scripts\python.exe scripts\manage_demo_data.py --seed --all
  .\.venv\Scripts\python.exe scripts\manage_demo_data.py --reset-demo
  ```
- **Run Automated Tests (16 unit, route, & security tests):**
  ```powershell
  .\.venv\Scripts\pytest.exe -v
  ```
- **Run Live End-to-End QA (Hindsight Tests 1–5 + all 6 AI categories):**
  ```powershell
  .\.venv\Scripts\python.exe scripts\qa_live_suite.py
  ```
- **Documentation:** See [docs/testing.md](docs/testing.md), [docs/deployment.md](docs/deployment.md), and [docs/demo_and_content_kit.md](docs/demo_and_content_kit.md).

---

## Current Limitations

- **Single-Analyst Session Workspace:** Authentication and multi-user RBAC are not implemented; workspaces are separated by tenant ID in session/settings.
- **Advisory Only & Simulated Telemetry:** Designed for simulated/uploaded reports and human-in-the-loop triage rather than live SIEM webhooks or automated firewall execution.
- **SQLite Storage:** Local SQLite persistence requires an attached persistent volume if deployed to container hosting (see [docs/deployment.md](docs/deployment.md)).
