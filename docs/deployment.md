# CyberSage Deployment & Operations Guide

## 1. Compatibility & Important SQLite Warning

CyberSage uses:
- **Flask** (`app:create_app()`), runnable via **Gunicorn** on Linux hosts or Python locally.
- **Hindsight Cloud** (`https://api.hindsight.vectorize.io`) — **fully persistent externally** across restarts and redeployments.
- **Groq API** — stateless cloud LLM inference.
- **SQLite** (`DATABASE_PATH`, default `data/cybersage.db`) — **local file storage**.

> [!WARNING]
> **Free Ephemeral Hosting Limitation:** Free container platforms (such as Render Free Web Services or Railway trial containers without an attached persistent volume) wipe local disk storage whenever the container restarts or sleeps. Your **Hindsight memories remain safe in Hindsight Cloud**, but local SQLite incidents/analyses in `data/cybersage.db` will reset unless you attach a persistent disk (e.g., `/var/data/cybersage.db` on Render paid disk / Fly Volume) or run locally for live demonstrations.

---

## 2. Compatible Hosting Options

| Option | Persistent SQLite? | Recommended Use |
|---|---|---|
| **Localhost (`127.0.0.1:5000`)** | Yes (local SSD) | **Best for live hackathon judging & screen-recorded demos** |
| **Render Web Service + Persistent Disk** | Yes (mount disk & set `DATABASE_PATH=/var/data/cybersage.db`) | Best managed cloud deployment |
| **Railway / Fly.io + Volume** | Yes (mount volume for SQLite) | Good alternative cloud deployment |
| **Render Free Tier (no disk)** | **No (ephemeral)** | Suitable only for quick stateless preview; re-seed demo data after restart |

---

## 3. Production Environment Variables

Configure these in your host's Environment Variables panel (**never** commit `.env` to Git):

- `FLASK_ENV=production`
- `FLASK_DEBUG=0`
- `FLASK_SECRET_KEY=<long-random-secret>`
- `DATABASE_PATH=/var/data/cybersage.db` (or `data/cybersage.db` locally)
- `DEFAULT_TENANT_ID=org-cybersage-demo`
- `HINDSIGHT_BASE_URL=https://api.hindsight.vectorize.io`
- `HINDSIGHT_API_KEY=<your-hindsight-key>`
- `HINDSIGHT_BANK_PREFIX=cybersage`
- `GROQ_API_KEY=<your-groq-key>`
- `GROQ_MODEL=openai/gpt-oss-120b`
- `GROQ_FALLBACK_MODEL=qwen/qwen3-32b`

---

## 4. Production Startup & Health Check

- **Install:** `pip install -r requirements.txt` (includes `gunicorn==23.0.0` on Linux via `sys_platform != "win32"` marker).
- **Start:** `gunicorn "app:create_app()" --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 120`
- **Health Check:** `GET /health` returns HTTP `200` with JSON `{"status": "ok", "hindsight_configured": true, "groq_configured": true}`.
- **Safe Seed After Deploy:** `python scripts/manage_demo_data.py --seed` (idempotent; skips duplicates).

---

## 5. Post-Deploy Verification Checklist

1. `GET /health` -> `200 OK` with both APIs `true`.
2. Open `/` -> Overview loads with KPI cards and charts.
3. Submit an incident on `/incidents/new` and run **Analyze with Hindsight Memory**.
4. Verify & retain `INC-001`, then run `INC-002` and confirm Hindsight `RECALL` + `REFLECT` work.
5. Check mobile layout (`390px` width) and CSV/PDF export on `/reports`.
6. If any cloud deployment is unstable or sleeping right before judging, switch immediately to **Localhost fallback**:
   ```powershell
   .\.venv\Scripts\python.exe app.py
   ```
