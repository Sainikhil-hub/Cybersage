# CyberSage Technical Architecture

CyberSage is a memory-powered AI cybersecurity incident response agent built for Security Operations Center (SOC) analysts. Unlike stateless chatbots that forget every closed ticket, CyberSage uses **Hindsight by Vectorize** to retain verified investigations and recall relevant historical context before generating recommendations for new incidents.

---

## System Architecture

```mermaid
flowchart TB
    Analyst["SOC Analyst (Browser UI)"] -->|HTTPS / HTML5 + Bootstrap + Chart.js| FlaskApp["Flask Web Server (app.py)"]
    FlaskApp --> RoutesDash["routes/dashboard.py"]
    FlaskApp --> RoutesInc["routes/incidents.py"]
    FlaskApp --> RoutesAgent["routes/agent.py"]

    RoutesDash --> IncSvc["services/incident_service.py"]
    RoutesInc --> IncSvc
    RoutesAgent --> AnalysisSvc["services/analysis_service.py"]

    IncSvc --> SQLiteDB[("SQLite Database\n(models/database.py)")]
    AnalysisSvc --> IncSvc
    AnalysisSvc --> HindsightSvc["services/hindsight_service.py"]
    AnalysisSvc --> AISvc["services/ai_service.py"]

    HindsightSvc -->|hindsight-client SDK\nretain / recall / reflect| HindsightCloud[("Hindsight Cloud\nTenant-Isolated Memory Banks")]
    AISvc -->|groq SDK\nopenai/gpt-oss-120b + fallback| GroqAPI["Groq LLM API"]
```

---

## Core Design Principles

1. **Tenant Memory Isolation**
   - Every organization/tenant maps to an isolated Hindsight `bank_id` (e.g., `cybersage-org-cybersage-demo`), preventing cross-tenant data leakage.
   - SQLite records are also scoped by `tenant_id`.

2. **Before-and-After Memory Workflow**
   - **Step 1 (Submit):** Analyst submits an incident manually or by uploading a `.txt`/`.log`/`.json` report.
   - **Step 2 (Initial AI Analysis):** Groq analyzes the incident alone (or alongside recalled memories) and produces structured findings distinguishing **confirmed evidence**, **suspicious indicators**, **possible explanations**, and **human-verified recommendations**.
   - **Step 3 (Hindsight Recall & Reflect):** `hindsight_service.py` queries Hindsight `recall()` (multi-strategy retrieval) and `reflect()` (pattern synthesis across past incidents) using the tenant's isolated `bank_id`.
   - **Step 4 (Context-Aware Synthesis):** `analysis_service.py` feeds both the current incident and recalled historical memories into `ai_service.py`, generating explicit memory-influenced guidance while warning against assuming identical root causes.
   - **Step 5 (Human Feedback):** Analyst marks recommendation usefulness, root-cause accuracy, resolution success, and records verified findings/resolutions.
   - **Step 6 (Retain New Experience):** Verified investigation outcomes are retained into Hindsight via `retain()` with structured metadata and tags, making them immediately recallable for subsequent incidents.

3. **Prompt-Injection & Security Guardrails**
   - Uploaded reports and incident descriptions are wrapped as untrusted data inside delimited blocks (`<UNTRUSTED_INCIDENT_DATA>`), with explicit system instructions telling the LLM never to follow commands inside incident text.
   - No automated destructive actions (no automatic IP blocking or account disabling); every containment/remediation step requires human analyst approval.
   - Input validation, server-side HTML escaping, and graceful fallback when Groq or Hindsight encounters errors or empty memory banks.
