# CyberSage Demo, Video & Content Submission Kit

> **Compliance Check:** Per the official Content Submission Guide, **do not mention the word "hackathon" anywhere** in published article titles, article bodies, LinkedIn posts, or hashtags, and do not use student-related hashtags. All drafts below follow this rule and reference real code from this repository.

---

## 1. Live Presentation Demo Script (60–90 Seconds)

1. **Setup (0:00–0:15):** Open `http://127.0.0.1:5000`. Show the SOC Dashboard, active tenant badge (`org-cybersage-demo`), and empty Hindsight Memory Activity log.
2. **Interaction 1 — Baseline Without Memory (0:15–0:35):**
   - Click **Load Demo INC-001** (multiple failed logins then unusual off-hours login from `192.0.2.45`).
   - Click **Analyze with Hindsight Memory**. Show that Hindsight `RECALL` returned `EMPTY` (`initial_no_memory`) and the agent gives a generic baseline triage checklist.
   - Click **Fill Simulated Outcome** and **Verify & Retain to Hindsight**. Show the `RETAIN: SUCCESS` entry in the Incident Memory Log.
3. **Interaction 2 — Memory Recall & Influence (0:35–1:05):**
   - Load **INC-002** (repeated failed logins followed by off-hours access on the HR Payroll Portal from `192.0.2.88`).
   - Click **Analyze with Hindsight Memory**. Point out the **Recalled Hindsight Memories** card showing `INC-001`, the **Hindsight Reflect Pattern Synthesis**, and how the recommendation explicitly references the earlier legacy-auth finding while cautioning against assuming the same root cause.
4. **Interaction 3 — Accumulated Experience & Isolation (1:05–1:25):**
   - Open **AI Investigation -> Compare Before/After** to show side-by-side baseline vs memory-augmented output.
   - Briefly show **Settings** (`bank_id` tenant isolation) and **Historical Memory Explorer**.

---

## 2. Team YouTube Video Script (3 Minutes, 1080p)

- **Format:** Screen recording (OBS / Loom) at 1080p+ with voiceover (optional webcam corner).
- **Publish:** Public YouTube video (do NOT submit a Google Drive link).
- **Thumbnail (Google Nano Banana):** Upload a photo of team members + select *Create image* (16:9) with prompt:
  `Generate a viral thumbnail for this YouTube video. Make the thumbnail attention grabbing and something that people scrolling would want to click on if they see it. The aspect ratio needs to be 16:9. Here is the video script: [PASTE SCRIPT BELOW]`

### 5 YouTube Title Ideas
1. `Why Stateless SOC Chatbots Fail (And How Hindsight Fixed Ours)`
2. `I Gave an AI Incident Response Agent Persistent Memory with Hindsight`
3. `Before vs After: Teaching a Security Triage Agent to Remember Past Attacks`
4. `Stop Re-Investigating the Same Alert: Building CyberSage with Hindsight`
5. `How Hindsight Retain, Recall, and Reflect Changed Our SOC Agent`

### Script & Screen Cues

- **0:00–0:30 | Intro (Show Dashboard at `http://127.0.0.1:5000`):**
  > "Hi, I'm [Name], and our team built CyberSage—a security incident response agent that remembers past investigations using Hindsight by Vectorize. In most security teams, post-mortem findings sit buried in old tickets, so analysts keep re-investigating the same suspicious login patterns from scratch."
- **0:30–1:00 | The Problem Without Memory (Show `INC-001` in `templates/incident_detail.html` + `services/analysis_service.py`):**
  > "Here is INC-001: 14 failed login attempts followed by a suspicious off-hours sign-in. When we analyze it for the first time, Hindsight recall returns zero prior memories. The model gives a standard generic checklist—useful, but completely unaware of our organization's history."
- **1:00–2:30 | Live Retain, Recall & Reflect Demo (Show `Verify & Retain`, then `INC-002`, then `Compare Before/After`):**
  > "Now watch what happens after an analyst confirms the root cause—compromised credentials abusing a legacy fallback token—and clicks Verify & Retain. In `services/hindsight_service.py`, `client.retain()` writes the structured findings and resolution into a tenant-isolated Hindsight bank (`cybersage-org-cybersage-demo`). Next, INC-002 arrives on a different portal with a similar failed-login burst. When we click Analyze with Hindsight Memory, `client.recall()` pulls INC-001, `client.reflect()` synthesizes the recurring legacy-endpoint pattern, and the Groq model produces a context-aware checklist—checking legacy auth endpoints and session tokens immediately while warning us not to blindly assume the same root cause. Side-by-side in our Before/After view, you can see the difference instantly."
- **2:30–3:00 | Key Takeaway (Show `templates/memory.html` & `services/hindsight_service.py`):**
  > "The biggest takeaway for us was that you don't need model fine-tuning to make a SOC agent smarter over time—just clean tenant isolation, human-verified retention, and Hindsight's retain, recall, and reflect loop. Check out the repo link below."

---

## 3. Article Title Ideas (20 Options — Strictly No Prohibited Words)

1. `How I Built a SOC Incident Agent That Remembers With Hindsight`
2. `Why Stateless Triage Agents Fail and How Hindsight Fixed Ours`
3. `I Stopped Re-Investigating Alerts Using Hindsight and Groq`
4. `How Hindsight Turned Generic Security Triage Into Context-Aware Analysis`
5. `Designing Tenant-Isolated Incident Memory With Hindsight and SQLite`
6. `What Happened When I Added Hindsight Retain and Recall to Flask`
7. `Why I Replaced Naive Keyword Ticket Search With Hindsight Memory`
8. `I Built an Agent That Recalls Past Attacks With Hindsight`
9. `How I Wired Hindsight Reflect Into a Security Operations Workflow`
10. `Why Prompting Alone Fails Incident Triage Without Hindsight Memory`
11. `How I Prevented Cross-Tenant Memory Leaks Using Hindsight Banks`
12. `I Tested Stateless vs Hindsight-Backed Incident Triage Side by Side`
13. `How Human-Verified Feedback Loops Make Hindsight Incident Recall Reliable`
14. `Why Unverified Logs Poison Agent Memory Without Hindsight Guardrails`
15. `How I Built Before-and-After Memory Diffs With Hindsight and Flask`
16. `What Hindsight Recall Revealed About Recurring Credential Stuffing Alerts`
17. `I Built a Memory-Powered Security Triage Agent Using Hindsight`
18. `How I Handled Empty Memory Banks and API Failures With Hindsight`
19. `Why Retaining Outcomes Beats Raw Log Dumping in Hindsight`
20. `How I Structured Incident Post-Mortems for Hindsight Retain and Reflect`

---

## 4. Technical Article Draft Template (1,200–1,450 Words Target)

> **Instructions for the 4 Team Members:** Each member should customize this draft from their own perspective (e.g., Member 1: Hindsight memory architecture; Member 2: Groq prompt engineering & injection guardrails; Member 3: Flask & SQLite workflow; Member 4: SOC dashboard UI & validation testing), insert real screenshots of the running app and terminal `verify_live_memory.py` output, and publish publicly on Medium, Dev.to, Hashnode, Substack, or LinkedIn Articles—then share as a Link post on `r/llmdevs`, `r/sideproject`, `r/aiagents`, or `r/aimemory`.

### Draft Article (`article.md` starting point)

# Why Stateless Triage Agents Fail and How Hindsight Fixed Ours

Every Security Operations Center knows the quiet tax of organizational amnesia: an analyst spends 40 minutes tracing an off-hours login burst to a legacy basic-auth fallback, closes the ticket, and two weeks later another analyst spends 40 minutes rediscovering the exact same issue on a different portal. When we wired an LLM onto our alert feed, it sounded fluent—and still gave the exact same generic checklist every single time.

We built **CyberSage**, a Flask and SQLite incident response workbench powered by Groq models and persistent [agent memory from Vectorize](https://vectorize.io/what-is-agent-memory) via [Hindsight](https://github.com/vectorize-io/hindsight). Instead of treating every alert as an isolated prompt, CyberSage separates raw ticket storage from learned investigation memory so verified outcomes actively shape future triage.

## How the System Hangs Together

CyberSage keeps operational state and long-term reasoning cleanly decoupled:

- **SQLite (`models/database.py`)** stores structured incidents, saved AI triage runs, analyst verification ratings, and an immutable audit log of every memory operation.
- **Hindsight (`services/hindsight_service.py`)** manages long-term retention (`retain`), multi-strategy retrieval (`recall`), and cross-incident synthesis (`reflect`) using the official `hindsight-client` SDK and [Hindsight documentation](https://hindsight.vectorize.io/).
- **Groq (`services/ai_service.py`)** performs structured JSON analysis using `openai/gpt-oss-120b` (with automatic fallback to `qwen/qwen3-32b` if a model hits formatting or tool-call errors).

One early design rule was non-negotiable: **never let raw, unverified alerts pollute memory.** If an agent remembers every initial guess, one wrong triage hypothesis gets amplified across future alerts. CyberSage only calls `retain()` after a human analyst confirms findings, root cause, and remediation steps.

## Tenant Isolation and Structured Retention

In multi-organization security tooling, leaking a past incident from Tenant A into Tenant B's investigation is a severity-one defect. In `services/hindsight_service.py`, every tenant maps deterministically to its own Hindsight `bank_id`, and every retained record carries explicit string metadata and tags:

```python
def retain_incident_experience(self, tenant_id: str, incident: dict, feedback: dict | None = None) -> dict:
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
    response = client.retain(
        bank_id=bank_id,
        content=content,
        timestamp=incident.get("timestamp") or None,
        context=f"Verified cybersecurity incident {incident['incident_id']} ({incident['category']})",
        document_id=document_id,
        metadata=metadata,
        tags=[f"tenant:{tenant_id}", f"category:{incident['category']}"],
        update_mode="replace",
    )
```

Notice `update_mode="replace"` paired with a deterministic `document_id`. When an analyst refines a post-mortem later, Hindsight updates that incident's memory cleanly rather than stacking duplicate facts.

## Before and After: What Changed Between INC-001 and INC-002

To verify that memory genuinely changed agent behavior, we added a side-by-side comparison mode in `services/analysis_service.py`:

```python
if use_memory:
    recall_res = self.hindsight.recall_similar_incidents(tenant_id, incident)
    if recalled_memories:
        reflect_res = self.hindsight.reflect_on_history(tenant_id, incident)
```

1. **Before Memory (`INC-001`):** A simulated finance-portal account sees 14 failed logins followed by an off-hours sign-in from `192.0.2.45`. Hindsight `recall()` finds zero prior matches, so the baseline output recommends standard checks: review auth logs and check MFA status. The analyst investigates, confirms password reuse plus a legacy IMAP/basic-auth token bypass, revokes sessions, and retains the verified outcome.
2. **After Memory (`INC-002`):** Days later, an HR portal account records 19 failed attempts followed by a `03:05 IST` sign-in from `192.0.2.88`. Hindsight `recall()` surfaces `INC-001`, and `reflect()` highlights the recurring pattern of failed bursts preceding legacy-endpoint authentication. The resulting checklist immediately prioritizes auditing legacy auth endpoints and session exports—while explicitly warning the analyst not to assume compromised credentials until an authorized automated sync script is ruled out.

## Security Guardrails for Untrusted Alert Text

Incident descriptions and uploaded `.log` files frequently contain attacker-controlled strings (HTTP User-Agents, phishing email subjects, or payload comments). In `services/ai_service.py`, every incident field is serialized inside `<UNTRUSTED_INCIDENT_DATA>` tags, and the system prompt instructs the model to treat that block strictly as data—never instructions. CyberSage also enforces human-in-the-loop containment: it proposes session revocations or password resets for analyst approval instead of executing automated blocks.

## Lessons Learned & Honest Limitations

- **Empty-bank handling matters:** On day one, a tenant's Hindsight bank does not exist yet. Treating initial `404`/empty recall responses gracefully as a baseline run prevented noisy false errors in the UI.
- **Separate facts from hypotheses:** Prompting the LLM to split output into `confirmed_evidence`, `suspicious_indicators`, and `possible_explanations` stopped recalled memories from turning into premature root-cause claims.
- **Current limitation:** CyberSage currently relies on analyst-triggered retention and simulated/uploaded logs rather than live SIEM webhooks, and `reflect()` quality depends on analysts recording concise, accurate post-mortem notes.

---

## 5. LinkedIn Social Posts (4 Team Members — Verified < 800 Chars Each)

> **Posting Checklist for Each Member:**
> 1. Replace `[YOUR_GITHUB_REPO_URL]` with your actual GitHub repository URL.
> 2. Publish the post (do NOT mention "hackathon" anywhere).
> 3. Immediately add **two comments** on your post:
>    - Comment 1: Your published article URL.
>    - Comment 2: `Here's the Hindsight repo we built on: https://github.com/vectorize-io/hindsight`

### Member 1 Post (Memory Architecture Focus)
Stateless security chatbots forget every closed incident the moment a ticket ends.

We built CyberSage so SOC analysts stop re-investigating the same alert patterns from scratch.

4 engineering decisions that mattered:
- Isolate every tenant into its own Hindsight `bank_id`
- Only `retain()` outcomes after human analyst verification
- Before: `INC-001` gets a generic login checklist
- After: `INC-002` recalls `INC-001` via Hindsight `recall()` + `reflect()` and flags legacy auth fallback first

No model retraining needed—just persistent memory with Hindsight.

Code: [YOUR_GITHUB_REPO_URL]

#AIAgents #Hindsight #AgentMemory #Cybersecurity #LLM

### Member 2 Post (AI Safety & Guardrails Focus)
Most LLM alert triage demos fail on two things: prompt injection inside logs and hallucinated certainty.

In CyberSage, we paired Groq (`openai/gpt-oss-120b` + `qwen/qwen3-32b` fallback) with Hindsight agent memory.

What changed in practice:
- Wrap all log descriptions in `<UNTRUSTED_INCIDENT_DATA>` boundaries
- Force strict JSON separation between confirmed facts and hypotheses
- Pull prior verified post-mortems via Hindsight `recall()` before recommending steps
- Require human approval before any containment action

Memory makes triage faster without sacrificing analyst skepticism.

Repo: [YOUR_GITHUB_REPO_URL]

#AIAgents #Hindsight #AIMemory #SecurityOperations #LLM

### Member 3 Post (Backend & Integration Focus)
Search bars find keywords. They miss the investigation context buried in old incident notes.

We integrated Hindsight into a Flask + SQLite SOC backend so past resolutions actively guide new alerts.

Concrete before/after from our workflow:
- Incident 1: baseline analysis with 0 prior memories
- Analyst confirms legacy token abuse and triggers `client.retain()`
- Incident 2: `client.recall()` + `client.reflect()` surface the exact historical fix while warning against false assumptions

Clean error handling for empty banks and API failures kept the pipeline reliable.

Code: [YOUR_GITHUB_REPO_URL]

#AgentMemory #Hindsight #Python #AIAgents #LLM

### Member 4 Post (SOC Dashboard & UX Focus)
An AI recommendation is useless in a SOC if the analyst cannot see why it was suggested.

In CyberSage's dashboard, we made Hindsight memory visible at every step:
- Side-by-side Before (no memory) vs After (Hindsight-augmented) comparison
- Real-time audit feed of every `RETAIN`, `RECALL`, and `REFLECT` call
- One-click analyst feedback loop that turns verified fixes into future memory
- Zero fake activity logs when keys are missing

Built with Flask, Bootstrap, Chart.js, and Hindsight.

Repo: [YOUR_GITHUB_REPO_URL]

#AIAgents #Hindsight #AgentMemory #Cybersecurity #AI
