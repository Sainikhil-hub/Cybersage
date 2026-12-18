# CyberSage — Demo, Content, Video & Submission Kit

> **Compliance Notice:** Per the official Content Submission Guide, **do not mention the word "hackathon" anywhere** in published article titles, article bodies, LinkedIn posts, or hashtags, and do not use student-related hashtags. All content below reflects the actual implemented codebase.

---

## 1. Live Presentation Demo Workflow (9 Steps)

> **Before starting live:** If you want a fresh Hindsight memory baseline for judges, go to **Settings**, switch Active Organization ID to a fresh tenant (e.g. `org-cybersage-live-demo`), or run `.\.venv\Scripts\python.exe scripts\manage_demo_data.py --reset-demo`.

1. **Overview (`/`):** Show the clean white SaaS dashboard ("Good morning, Analyst"), real KPI cards, 4 interactive Chart.js charts, and the **Your AI is Learning from Experience** Hindsight workflow strip.
2. **Submit / Load Incident 1 (`INC-001`):** Click **1. Load Demo INC-001** (or submit via **+ Investigate New Incident** `/incidents/new`).
3. **First AI Analysis:** Click **Analyze with Hindsight Memory**. Show the 8 structured cards (`Incident Summary`, `Threat Classification & Severity`, `Possible Root Causes`, `Suspicious Indicators vs. Confirmed Evidence`, `Investigation Checklist`, `Recommended Actions`, `Confidence & Uncertainty`).
4. **Zero Prior Memory:** Point to **Recalled Hindsight Memories** showing 0 prior matches (`Baseline (No Historical Match)`).
5. **Verify & Retain:** Scroll down to **Analyst Verification & Retain to Hindsight**, click **Fill Simulated Outcome**, and click **Verify & Retain to Hindsight**. Highlight `RETAIN: SUCCESS` in the Hindsight Activity Log.
6. **Second Related Incident (`INC-002`):** Return to Overview and click **2. Load Demo INC-002** (different portal, different IP, automated user-agent).
7. **Actual Hindsight Recall:** Click **Analyze with Hindsight Memory**. Point out `INC-001` appearing in **Recalled Hindsight Memories** and the **Hindsight Pattern Reflection** box.
8. **Context-Aware Guidance + Follow-up Q&A:** Show how the checklist now prioritizes checking legacy auth endpoints and session exports while warning not to assume identical root cause; optionally click **"Similar past incidents?"** in the chat box.
9. **Before vs. After (`AI Investigation` `/investigation`):** Select `INC-002` to display **Without Previous Memory** side-by-side with **With Previous Memory (Hindsight)**, then briefly show **Memory Insights** (`/memory`) and **Reports** (`/reports`).

---

## 2. Technical Article (Phase 9 — ~1,250 Words, Ready to Publish)

> **Publishing Instructions:**
> - Pick one of these titles (all mention Hindsight and avoid prohibited words):
>   1. *Why Stateless Triage Agents Fail and How Hindsight Fixed Ours*
>   2. *How I Built a SOC Incident Agent That Remembers With Hindsight*
>   3. *How Hindsight Turned Generic Security Triage Into Context-Aware Analysis*
> - Publish publicly on **Medium**, **Dev.to**, **Hashnode**, **Substack**, or **LinkedIn Articles**.
> - Insert 2–3 real screenshots of your running app (Dashboard, Incident Detail with Recalled Memories, and Before/After Comparison).
> - Share the published article as a **Link post** on one of: `https://reddit.com/r/llmdevs`, `https://reddit.com/r/sideproject`, `https://reddit.com/r/aiagents`, or `https://reddit.com/r/aimemory`.

### Article Markdown

# Why Stateless Triage Agents Fail and How Hindsight Fixed Ours

Every Security Operations Center deals with the same quiet tax of organizational amnesia: an analyst spends 40 minutes tracing an off-hours login burst to an overlooked legacy authentication fallback, resolves the ticket, and two weeks later another analyst spends 40 minutes rediscovering the exact same pattern on a different internal portal. When we first hooked an LLM up to our alert intake form, it produced fluent triage checklists—and still forgot every single resolved incident the moment a new alert arrived.

We built **CyberSage**, a Flask and SQLite cybersecurity incident response workspace powered by Groq inference and persistent [agent memory from Vectorize](https://vectorize.io/what-is-agent-memory) via [Hindsight](https://github.com/vectorize-io/hindsight). Instead of fine-tuning models or bolting on naive keyword search over ticket tables, CyberSage uses Hindsight's `retain`, `recall`, and `reflect` loop so verified investigation outcomes actively inform future triage.

## What CyberSage Does and How It Hangs Together

CyberSage separates operational ticket state from long-term investigation memory:

- **Web Workspace & Reports (`app.py`, `routes/`):** A light SaaS Flask interface where analysts log alerts manually or import `.txt`/`.log`/`.json` files, inspect 8 structured triage cards, ask follow-up questions, and export CSV/print-ready PDF reports.
- **SQLite Operational Store (`models/database.py`, `services/incident_service.py`):** Persists tenant-scoped `incidents`, `analyses`, `feedback`, and an explicit `memory_activity` audit log of every Hindsight operation.
- **Hindsight Memory Service (`services/hindsight_service.py`):** Wraps the official `hindsight-client` SDK and [Hindsight documentation](https://hindsight.vectorize.io/) to isolate each organization into its own `bank_id`, store verified post-mortems, retrieve related historical cases, and synthesize recurring patterns.
- **Groq Triage Engine (`services/ai_service.py`):** Runs structured JSON analysis using `openai/gpt-oss-120b` (with automatic fallback to `qwen/qwen3-32b`) while wrapping untrusted log text inside strict delimiter boundaries.

Early on, we enforced one critical rule: **only human-verified outcomes enter long-term memory.** If an agent retains unverified initial guesses, one wrong hypothesis compounds into future alerts.

## Tenant Isolation and Structured Memory Retention

Mixing security memories across organizations is unacceptable in multi-tenant tooling. In `services/hindsight_service.py`, every tenant ID maps deterministically to an isolated Hindsight memory bank, and `retain_incident_experience()` stores structured post-mortem context with `update_mode="replace"`:

```python
def retain_incident_experience(
    self,
    tenant_id: str,
    incident: dict[str, Any],
    feedback: dict[str, Any] | None = None,
) -> dict[str, Any]:
    bank_id = self.bank_id_for_tenant(tenant_id)
    content = self.format_incident_memory(incident, feedback)
    document_id = f"{tenant_id}:{incident['incident_id']}"
    metadata = {
        "incident_id": str(incident["incident_id"]),
        "tenant_id": str(tenant_id),
        "category": str(incident["category"]),
        "severity": str(incident["severity"]),
        "outcome_status": str(incident.get("outcome_status") or incident.get("status", "")),
        "simulated": "true" if incident.get("is_simulated", 1) else "false",
    }
    with self._open_client() as client:
        response = client.retain(
            bank_id=bank_id,
            content=content,
            timestamp=incident.get("timestamp") or None,
            context=f"Verified cybersecurity incident {incident['incident_id']} ({incident['category']})",
            document_id=document_id,
            metadata=metadata,
            tags=[f"tenant:{_sanitize_segment(tenant_id)}", f"category:{_sanitize_segment(incident['category'])}"],
            update_mode="replace",
        )
```

Using a deterministic `document_id` with `update_mode="replace"` ensures that if an analyst refines a root cause later, Hindsight updates that incident cleanly instead of duplicating records. And closing the underlying HTTP client via `_open_client()` eliminates leaked `aiohttp` sessions across repeated requests.

## Before and After: What Changed Between INC-001 and INC-002

In `services/analysis_service.py`, every memory-enabled investigation runs `recall` and, when matches exist, `reflect` before calling Groq:

```python
if use_memory:
    recall_res = self.hindsight.recall_similar_incidents(tenant_id, incident)
    ...
    if recalled_memories:
        reflect_res = self.hindsight.reflect_on_history(tenant_id, incident)
```

1. **Before Memory (`INC-001`):** A simulated finance portal account records 14 failed login attempts followed by an off-hours sign-in from `192.0.2.45`. Because the tenant's Hindsight bank is empty, `recall` returns zero matches. The baseline response recommends standard generic checks: inspect authentication logs and verify MFA status. After investigating, the analyst confirms password reuse combined with a legacy IMAP/basic-auth token bypass, revokes active sessions, and retains the verified outcome in Hindsight.
2. **After Memory (`INC-002`):** Days later, an HR payroll account records 19 failed logins followed by an off-hours login from `192.0.2.88` with a headless Chromium user-agent. Hindsight `recall()` immediately surfaces `INC-001`, and `reflect()` summarizes the recurring pattern of failed bursts targeting legacy authentication endpoints. CyberSage updates its investigation checklist to prioritize auditing legacy token endpoints and exported payroll reports—while explicitly warning the analyst not to assume compromised credentials until an authorized automated sync script is ruled out.

## Security Guardrails for Untrusted Alert Logs

Incident descriptions and uploaded `.log` files frequently contain attacker-controlled strings. In `services/ai_service.py`, all incident fields are serialized inside `<UNTRUSTED_INCIDENT_DATA>` delimiters with explicit system instructions to treat that section strictly as data, never executable commands. CyberSage also enforces a strict advisory boundary: it proposes password resets or session revocations for human approval and never executes automated IP blocks or account lockouts.

## Lessons Learned & Honest Limitations

- **Empty memory banks need graceful handling:** On a tenant's first investigation, Hindsight returns empty/404 for a brand-new bank. Handling that cleanly as `EMPTY` (baseline mode) avoids false errors in the UI.
- **Separate evidence from hypotheses:** Splitting LLM output into `confirmed_evidence`, `suspicious_indicators`, and `possible_explanations` prevents recalled memories from turning into premature root-cause claims.
- **Never fake memory on outages:** When Hindsight is unreachable, CyberSage logs an explicit `ERROR` in `memory_activity` and falls back to baseline triage with a visible warning.
- **Current limitations:** CyberSage currently operates on manual intake and uploaded `.txt`/`.log`/`.json` files rather than live SIEM webhooks, uses single-workspace session tenant switching rather than full RBAC authentication, and relies on analysts writing clear post-mortem notes for high-value recall.

---

## 3. LinkedIn Posts (Phase 10 — All 4 Team Members, < 800 Chars Each)

> **Instructions for Each Member:**
> 1. Replace `[GITHUB_REPO_URL]` with your actual GitHub repository URL.
> 2. Publish the post (zero mention of prohibited words or student tags).
> 3. Add **two comments** immediately after posting:
>    - Comment 1: Your published article URL.
>    - Comment 2: `Here is the Hindsight GitHub repository we built on: https://github.com/vectorize-io/hindsight`

### Member 1 Post (Hindsight Memory & Architecture)
Stateless security chatbots forget every resolved ticket the moment a chat ends.

We built CyberSage so SOC analysts stop re-investigating recurring alerts from scratch using Hindsight persistent memory.

What changed in our architecture:
- Isolate each organization into its own Hindsight `bank_id`
- Only `retain()` outcomes after human analyst verification
- Before (`INC-001`): generic login checklist with 0 matches
- After (`INC-002`): Hindsight `recall()` + `reflect()` surface legacy auth bypasses while warning against false assumptions

No model retraining needed—just structured memory with Hindsight.

Code: [GITHUB_REPO_URL]

#AIAgents #Hindsight #AgentMemory #Cybersecurity #LLM

### Member 2 Post (AI Safety, Groq & Guardrails)
Most LLM alert triage tools fail on two things: prompt injection inside raw logs and hallucinated certainty.

In CyberSage, we combined Groq (`openai/gpt-oss-120b` + `qwen/qwen3-32b` fallback) with Hindsight agent memory.

4 practical guardrails we shipped:
- Isolate all incident logs inside `<UNTRUSTED_INCIDENT_DATA>` boundaries
- Split output into confirmed evidence vs. AI hypotheses
- Recall verified past resolutions via Hindsight before recommending next steps
- Keep every containment action advisory for human approval

Memory speeds up triage without sacrificing analyst rigor.

Repo: [GITHUB_REPO_URL]

#AIAgents #Hindsight #AIMemory #Cybersecurity #LLM

### Member 3 Post (Backend, Follow-Up Q&A & Failure Resilience)
Keyword search finds matching words in old tickets, not the investigation reasoning behind how an attack was solved.

We wired Hindsight into a Flask + SQLite backend so past verified resolutions actively guide new alerts and live follow-up Q&A.

Real workflow behavior:
- First incident: baseline analysis with empty memory
- Analyst confirms root cause and triggers `client.retain()`
- Next alert: `client.recall()` + `client.reflect()` bring back prior findings and surface differences
- Controlled outage test: logs `ERROR` cleanly and never fakes recall

Code: [GITHUB_REPO_URL]

#AgentMemory #Hindsight #Python #AIAgents #LLM

### Member 4 Post (SaaS UI, Before/After & Reports)
An AI security recommendation is useless if an analyst cannot inspect where it came from.

In CyberSage's light SaaS workspace, we made Hindsight memory visible end to end:
- 8 organized expandable investigation cards + live follow-up chat
- Side-by-side Before (no memory) vs. After (Hindsight-recalled) comparison
- Real-time `RETAIN` / `RECALL` / `REFLECT` audit timeline
- CSV and print-PDF incident outcome reporting

Built with Flask, Bootstrap, Chart.js, Groq, and Hindsight.

Repo: [GITHUB_REPO_URL]

#AIAgents #Hindsight #AgentMemory #Cybersecurity #AI

---

## 4. Team Demo Video Script (Phase 11 — 3 Minutes, 1080p)

- **Format:** 1080p screen recording (OBS / Loom) with clear voiceover (optional corner webcam).
- **Publish:** Public YouTube video with a 16:9 thumbnail (use Nano Banana with a team photo + video script). Do **not** submit a Google Drive link.

### Screen-by-Screen Script

- **0:00–0:30 — Introduction**
  - **Screen:** `Overview` page (`http://127.0.0.1:5000/`). Hover gently over the KPI cards and the *"Your AI is Learning from Experience"* section.
  - **Say:** *"Hi everyone, we're [Team Names], and we built CyberSage—a memory-powered AI cybersecurity incident response assistant using Hindsight by Vectorize. In real security operations teams, past investigation findings get buried in closed tickets, so analysts keep wasting time re-investigating the exact same alert patterns from scratch."*
- **0:30–1:00 — The Problem (First Incident Without Memory)**
  - **Screen:** Click **1. Load Demo INC-001** -> opens `/incidents/1`. Click **Analyze with Hindsight Memory**. Point to **Recalled Hindsight Memories** (empty) and `Baseline (No Historical Match)`.
  - **Say:** *"Here is INC-001: 14 failed login attempts followed by a suspicious off-hours login. Because our workspace has no saved history yet, Hindsight recall returns zero matches. The AI gives a solid generic checklist, but it knows nothing about our organization's past incidents."*
- **1:00–2:30 — Live Demonstration (Retain, Recall, Reflect & Before/After)**
  - **Screen 1 (`INC-001` Verification):** Scroll to **Analyst Verification & Retain to Hindsight**, click **Fill Simulated Outcome**, and click **Verify & Retain to Hindsight**. Highlight `RETAIN: SUCCESS` in the **Hindsight Activity Log** on the left.
  - **Say:** *"Once our analyst investigates and confirms the root cause—password reuse plus a legacy basic-auth fallback—we verify and retain it. CyberSage calls Hindsight `retain()` to store the structured findings and remediation in a tenant-isolated memory bank."*
  - **Screen 2 (`INC-002` Recall):** Go to `Overview` -> click **2. Load Demo INC-002** -> click **Analyze with Hindsight Memory**. Point to **Recalled Hindsight Memories** (`INC-001`), the **Hindsight Pattern Reflection** box, and the updated **Investigation Checklist**.
  - **Say:** *"Now INC-002 arrives on a different portal with another off-hours login burst. This time, Hindsight `recall()` immediately pulls INC-001, and `reflect()` connects the legacy-endpoint pattern. Notice how the checklist prioritizes legacy auth endpoints and session exports—while explicitly reminding the analyst not to assume the exact same root cause without verification."*
  - **Screen 3 (Before/After + Chat + Memory Insights):** Click **Compare Before / After** (`/investigation`) to show both columns side by side, then click **Memory Insights** (`/memory`) to show the audit timeline.
  - **Say:** *"Side by side, you can compare generic baseline triage against Hindsight-informed triage, and inspect every real retain, recall, and reflect operation in Memory Insights."*
- **2:30–3:00 — Conclusion**
  - **Screen:** `Reports` (`/reports`) or VS Code showing `services/hindsight_service.py`.
  - **Say:** *"The biggest takeaway is that persistent memory turns a stateless chatbot into an agent that genuinely improves with experience—without retraining any model. Today CyberSage focuses on human-approved triage using simulated and uploaded logs; next we'd connect live SIEM webhooks and RBAC. Thanks for watching!"*

---

## 5. Final Submission Checklist (Phase 12)

*(Only links/fields verified or awaiting your team's external publishing are listed below.)*

| Deliverable | Requirement | Status | Link / Reference |
|---|---|---|---|
| **Band AI Desktop** | Download & use `https://www.band.ai/` | Manual action by team | [band.ai](https://www.band.ai/) |
| **GitHub Repository** | Clean repo, no `.env`/secrets, clear README | Ready to push (`git push` after your confirmation) | `[ADD GITHUB URL AFTER PUSH]` |
| **Live App / Local Demo** | Tested `/`, `/incidents/`, `/investigation`, `/memory`, `/reports`, `/health` | Verified working locally (`16/16` pytest + live QA + browser check) | `http://127.0.0.1:5000` (or `[CLOUD URL IF DEPLOYED]`) |
| **Demo Video (YouTube)** | 2–5 min, 1080p+, public YouTube + thumbnail | Script ready in Section 4; needs recording & upload | `[ADD YOUTUBE URL]` |
| **Technical Articles (x4)** | 1 per team member (800–1,500w, no `"hackathon"`, Hindsight links) | Template ready in Section 2; needs screenshots & publish | `[ADD 4 ARTICLE URLs]` |
| **Reddit Link Posts** | Share article as Link post on `r/llmdevs`, `r/sideproject`, `r/aiagents`, or `r/aimemory` | Ready after article publish | `[ADD REDDIT POST URLs]` |
| **LinkedIn Posts (x4)** | 1 per member (<800 chars, GitHub link in post, Hindsight GitHub + article in comments) | All 4 ready in Section 3 | `[ADD 4 LINKEDIN POST URLs]` |
| **Hindsight Explanation** | Explain how `retain`, `recall`, and `reflect` work | Documented in `README.md` & Section 2 | [README.md](../README.md) |
