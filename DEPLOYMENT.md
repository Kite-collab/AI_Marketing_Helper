# Deployment Guide — AI Marketing Intelligence

This document contains the exact steps to deploy the application to **Railway** (backend) and **Vercel** (frontend).

> **Read the full audit report before starting:** See `deployment_audit.md` for architecture details and blocker explanations.

---

## Prerequisites

- Your code is pushed to a **GitHub repository**
- You have a [Railway account](https://railway.app) (free tier works to start)
- You have a [Vercel account](https://vercel.com) (free)
- You have your **TAVILY_API_KEY** and **GROQ_API_KEY** ready

---

## Step 1 — Deploy the Backend to Railway

### 1a. Create the Railway project

1. Go to [railway.app](https://railway.app) → **New Project**
2. Click **Deploy from GitHub repo** → select your repository
3. Railway will detect `railway.toml` automatically and use `backend/Dockerfile`
4. Click **Deploy Now**

### 1b. Set environment variables

In the Railway dashboard → your service → **Variables** tab, add:

| Variable | Value |
|---|---|
| `GROQ_API_KEY` | your Groq API key |
| `TAVILY_API_KEY` | your Tavily API key |
| `FRONTEND_ORIGIN` | `https://REPLACE_WITH_VERCEL_URL` ← fill in after Step 2 |
| `DATABASE_URL` | `sqlite:////app/data/app.db` |
| `KNOWLEDGE_BASE_PATH` | `/app/data/knowledge_base` |

> ⚠️ Do NOT add `BACKEND_HOST` or `BACKEND_PORT` — the Dockerfile handles host/port via `$PORT`.

### 1c. Add a persistent volume

1. Railway dashboard → your service → **Volumes** tab
2. Click **Add Volume**
3. Set **Mount Path** to: `/app/data`
4. Click **Add** → Railway redeploys automatically

This makes SQLite, run artifacts, and the knowledge base survive redeployments.

### 1d. Note your Railway URL

After deployment, Railway shows a public URL like:
```
https://ai-marketing-backend-production.up.railway.app
```

Test it:
```
curl https://YOUR_RAILWAY_URL/health
```

Expected response:
```json
{"status":"ok","groq_available":true,"tavily_available":true,"knowledge_base_available":false}
```

`knowledge_base_available` will be `false` until you upload the PDF (Step 3).

---

## Step 2 — Deploy the Frontend to Vercel

### 2a. Import the project

1. Go to [vercel.com](https://vercel.com) → **Add New Project**
2. Click **Import Git Repository** → select your repository
3. Set **Root Directory** to `frontend`
4. Framework: **Next.js** (auto-detected)

### 2b. Set the environment variable

In Vercel's deployment settings, under **Environment Variables**:

| Variable | Value |
|---|---|
| `NEXT_PUBLIC_API_URL` | `https://YOUR_RAILWAY_URL/api/v1` |

> This value is baked into the build. If you change the Railway URL later, you must redeploy Vercel.

### 2c. Deploy

Click **Deploy**. Vercel runs `npm install && npm run build` automatically.

After deployment, note your Vercel URL (e.g. `https://ai-marketing.vercel.app`).

---

## Step 3 — Wire CORS

Go back to **Railway** → Variables → update:

```
FRONTEND_ORIGIN = https://your-app.vercel.app
```

Railway redeploys automatically.

---

## Step 4 — Upload the Knowledge Base

The FAISS index (Kotler & Keller textbook) is gitignored and must be uploaded separately.

### Option A — Upload via the API (recommended)

```bash
curl -X POST https://YOUR_RAILWAY_URL/api/v1/knowledge-base/ingest \
  -F "file=@/path/to/Marketing_Management_Kotler_Keller.pdf"
```

This takes ~2–3 minutes. Monitor progress:
```bash
curl https://YOUR_RAILWAY_URL/api/v1/knowledge-base/status
```

### Option B — Copy existing files to the Railway volume

In Railway dashboard → your service → **Volumes** → **File Browser**:
Upload these two files to `/app/data/knowledge_base/`:
- `backend/data/knowledge_base/faiss.index` (11 MB)
- `backend/data/knowledge_base/chunks.json` (5 MB)
- `backend/data/knowledge_base/metadata.json` (274 bytes)

After uploading, verify:
```bash
curl https://YOUR_RAILWAY_URL/health
# → "knowledge_base_available": true
```

---

## Step 5 — Verify the Full Application

```bash
# 1. Health check
curl https://YOUR_RAILWAY_URL/health

# 2. Create a test business
curl -X POST https://YOUR_RAILWAY_URL/api/v1/businesses/ \
  -H "Content-Type: application/json" \
  -d '{"name":"Test Café","industry":"Food & Beverage","location":"Mumbai, India","target_customer":"Young professionals","products_services":"Coffee, snacks","primary_goal":"Increase footfall"}'

# 3. Start an analysis (use the ID returned above)
curl -X POST https://YOUR_RAILWAY_URL/api/v1/runs/BUSINESS_ID/start

# 4. Poll status (use run_id from response above)
curl https://YOUR_RAILWAY_URL/api/v1/runs/RUN_ID/status

# 5. Fetch results when status = "completed"
curl https://YOUR_RAILWAY_URL/api/v1/runs/RUN_ID/recommendations
```

Then open your Vercel URL and verify the full UI flow.

---

## Rollback

### Railway
Dashboard → Deployments → click a previous deployment → **Rollback**

### Vercel
Dashboard → Deployments → click a previous deployment → **Promote to Production**

### Local (always safe)
Your local environment is completely unchanged. Run `.\start.ps1` to continue working locally.

---

## Estimated Costs

| Service | Free Tier | Paid |
|---|---|---|
| Railway backend | $5 credit/month | ~$5–10/month (Hobby) |
| Vercel frontend | Free | Free |
| Tavily API | 1,000 searches/month | $0.01/search |
| Groq API | Very generous free tier | Usage-based |
| **Total** | **~$0 at low usage** | **~$10–15/month** |

One analysis = ~18 Tavily searches. Free tier covers ~55 analyses/month.
