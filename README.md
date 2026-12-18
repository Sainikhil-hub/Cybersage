# CyberSage — Memory-Powered AI Cybersecurity Incident Response Agent

CyberSage is a Security Operations Center (SOC) incident response assistant that uses **persistent agent memory via [Hindsight by Vectorize](https://github.com/vectorize-io/hindsight)** and **Groq LLM inference** so security teams stop investigating recurring incidents from scratch.

Instead of acting like a stateless chatbot that forgets every closed ticket, CyberSage retains analyst-verified incident investigations, root causes, and remediation outcomes in tenant-isolated Hindsight memory banks, recalls relevant historical cases during new alerts, synthesizes cross-incident patterns with `reflect()`, and explains how past experience shaped its recommendations.

> **Safety & Simulation Notice:** All built-in demo incidents (`data/sample_incidents.json`) use simulated accounts and RFC 5737 documentation IP ranges (`192.0.2.x`, `198.51.100.x`, `203.0.113.x`). CyberSage is strictly an advisory decision-support tool—it never executes automated IP blocks, account lockouts, or active network actions.

---

## Architecture Overview

```
Analyst Browser (HTML5 + Bootstrap 5 + Chart.js)
        │
        ▼
Flask Web Application (app.py)
  ├── routes/dashboard.py   (Dashboard, Analytics, Tenant Settings)
  ├── routes/incidents.py   (Incident CRUD, Search/Filter, Report Upload)
  └── routes/agent.py       (AI Investigation, Memory Explorer, Feedback)
        │
        ├── services/incident_service.py  ──► SQLite (models/database.py)
        ├── services/hindsight_service.py ──► Hindsight Cloud (retain / recall / reflect)
        └── services/ai_service.py        ──► Groq API (openai/gpt-oss-120b + fallback)
```

See [docs/architecture.md](docs/architecture.md) for the full architecture diagram and security design.

---

## Prerequisites & Setup Checklist

1. **Python 3.11+** (tested on Python 3.13.9) and **Git**
2. **Hindsight Cloud Account** (Mandatory)
   - Sign up at [https://ui.hindsight.vectorize.io](https://ui.hindsight.vectorize.io)
   - Apply promo code `MEMHACK1218` in **Billing** for $50 free credits
   - Create an API key under **Settings → API Keys**
3. **Groq API Key**
   - Sign up at [https://console.groq.com/](https://console.groq.com/) and create a free API key
   - Default model: `openai/gpt-oss-120b` (automatic fallback: `qwen/qwen3-32b`)
4. **Band AI Desktop** (Mandatory per official event requirements)
   - Download and install Band AI Desktop from [https://www.band.ai/](https://www.band.ai/)

---

## Installation & Running Locally

```powershell
# 1. Create & activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment variables
copy .env.example .env
# Edit .env and paste your real HINDSIGHT_API_KEY and GROQ_API_KEY
```

Start the SOC Dashboard:

```powershell
.\.venv\Scripts\python.exe app.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000) in your browser.

---

## Before-and-After Memory Demonstration (3-Incident Flow)

1. **Incident 1 (`INC-001`) — Baseline (Empty Memory):**
   - Click **Load Demo INC-001** on the Dashboard (simulated suspicious login from `192.0.2.45`).
   - Click **Analyze with Hindsight Memory**. Hindsight `recall()` returns 0 prior memories (`initial_no_memory`).
   - Use **Fill Simulated Outcome** and click **Verify & Retain to Hindsight** to store the confirmed root cause (`Compromised credentials`) and resolution steps via `client.retain()`.
2. **Incident 2 (`INC-002`) — Recall & Influence:**
   - Click **Load Demo INC-002** (another account with repeated failed logins + unusual off-hours login from `192.0.2.88`).
   - Click **Analyze with Hindsight Memory**. CyberSage calls `client.recall()` and `client.reflect()`, retrieves `INC-001`, highlights similarities/differences, and warns the analyst not to assume the exact same root cause without verification.
3. **Incident 3 (`INC-003`) — Accumulated Experience:**
   - Retain `INC-002`, load `INC-003` (off-hours credential burst + OAuth token replay), and run **Analyze with Hindsight Memory** to see accumulated multi-incident reflection across prior cases.

---

## Running Tests & Live Verification

Run automated unit and route tests:

```powershell
.\.venv\Scripts\pytest.exe -v
```

Run live end-to-end verification against Hindsight Cloud + Groq (requires `.env` keys):

```powershell
.\.venv\Scripts\python.exe scripts\verify_live_memory.py
```

See [docs/testing.md](docs/testing.md) for the full validation checklist and [docs/demo_and_content_kit.md](docs/demo_and_content_kit.md) for the demo script, video script, and submission content drafts.

