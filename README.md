# AI Marketing Intelligence

Evidence-first marketing recommendations for small and local businesses, both consumer and B2B.

A business owner describes their business. The system researches the live web, extracts and checks evidence, identifies competitors and gaps, and returns recommendations linked to their sources and to *Marketing Management* (Kotler & Keller, 14th ed.).

**Rules choose the strategy; the LLM only explains it.** Groq rewrites already-approved recommendations in plain English. It does not search, pick competitors or choose strategies.

## Features

- **Business intake:** 6 required fields (name, industry, location, target customer, products/services, primary goal) and 4 optional ones (known competitors, price range, website, context)
- **Live progress:** 15 pipeline stages shown as 5 milestones; a run takes about 2–3 minutes
- **Dashboard:**
  - *Overview:* summary metrics, top recommendations, warnings, diagnostics
  - *Next Moves:* action, rationale, theory references, limitations, supporting evidence
  - *Customers:* likes, dislikes, frequent topics, priorities, implications
  - *Competitors:* confirmed competitors and businesses to watch
  - *Opportunities:* market gaps, flagged as hypotheses when evidence is weak
- **History:** reopen any of the 50 most recent runs

## Architecture

```mermaid
flowchart TD
    U[Browser: Next.js on AWS Amplify] -->|HTTPS| CF[AWS CloudFront]
    CF --> API[FastAPI on EC2, Docker]
    API --> P[Background analysis pipeline]
    P --> T[Tavily search]
    P --> W[Public websites]
    P --> R[FAISS textbook index]
    P --> G[Groq: openai/gpt-oss-20b]
    P --> D[(SQLite + JSON run folders)]
```

## Tech stack

| Area | Technology |
|---|---|
| Frontend | Next.js 14 (App Router), React 18, TypeScript, Tailwind CSS |
| Backend | Python, FastAPI, Pydantic v2, Uvicorn |
| Research | Tavily, httpx, BeautifulSoup |
| RAG | FAISS, `all-MiniLM-L6-v2`, PyMuPDF (ingestion) |
| LLM | Groq (`openai/gpt-oss-20b`) |
| Storage | SQLite (WAL mode), JSON files |
| Deployment | AWS Amplify, EC2, CloudFront, Docker Compose |

## How it works

| Stage | What happens |
|---|---|
| 1. Query generation | Up to 18 templated queries, adapted for B2B or consumer businesses |
| 2. Search | Tavily, up to 5 results per query |
| 3–4. Classify and rank | 8 source types; top 40 sources, at most 3 per domain |
| 5. Page fetch | Full page text, falling back to the search snippet if blocked |
| 6–7. Extract and validate | Rule-based claims marked valid, uncertain or invalid; duplicates flagged |
| 8. Customer intelligence | Uses only review, forum and social sources |
| 9. Competitor discovery | Confirmed only if score ≥ 0.65 **and** either 2+ independent sources or user-listed |
| 10–11. Fusion and opportunities | Summary metrics and 4 opportunity rules |
| 12. Textbook retrieval | Searches 7,374 chunks for page citations |
| 13–14. Strategy and validation | 7 deterministic strategy rules, 6 quality checks |
| 15. Explanation | Groq writes 2–3 plain sentences, with a deterministic fallback |

## Getting started

### Prerequisites

- Python 3.11
- Node.js 20
- Tavily and Groq API keys

```bash
git clone https://github.com/Kite-collab/AI_Marketing_Helper.git
cd AI_Marketing_Helper
```

A pre-built textbook index is included in `backend/data/knowledge_base/`.

### Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate        # Windows: .\venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env            # then add your API keys
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The API runs at `http://localhost:8000`, with interactive docs at `/docs`.

To use Docker instead, create `backend/.env` as above, then run this from the repository root. It serves the API on port 80.

```bash
docker compose up -d --build
```

### Frontend

In a second terminal, from the repository root:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`. The frontend calls `http://localhost:8000/api/v1` by default. With the Docker backend, set `NEXT_PUBLIC_API_URL=http://localhost/api/v1` in `frontend/.env.local`.

On Windows, `.\start.ps1` starts both servers once dependencies are installed. It stops any process already using port 8000.

### Tests

```bash
cd backend
pytest tests/ -v
```

### Environment variables

| Variable | Used by | Purpose |
|---|---|---|
| `TAVILY_API_KEY` | Backend | Web search. Without it, search is skipped |
| `GROQ_API_KEY` | Backend | Explanations. Without it, fallback text is used |
| `GROQ_MODEL` | Backend | Optional model override |
| `DATABASE_URL` | Backend | SQLite location |
| `KNOWLEDGE_BASE_PATH` | Backend | FAISS index location |
| `FRONTEND_ORIGIN` | Backend | Allowed CORS origin |
| `NEXT_PUBLIC_API_URL` | Frontend | API base URL including `/api/v1`, set at build time |

## API

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/v1/businesses/` | Save a business profile |
| `POST` | `/api/v1/runs/{business_id}/start` | Start an analysis (returns `202`) |
| `GET` | `/api/v1/runs/{run_id}/status` | Poll progress |
| `GET` | `/api/v1/runs/all` | List recent runs |
| `GET` | `/api/v1/runs/{run_id}/recommendations` | Approved recommendations |
| `GET` | `/api/v1/knowledge-base/status` | Textbook index status |
| `GET` | `/health` | Service readiness |

Each run also has `summary`, `customer-intelligence`, `competitors`, `opportunities`, `evidence` and `sources` endpoints. See `/docs` for the full list.

## Deployment

- **Frontend:** AWS Amplify, using `amplify.yml` with `AMPLIFY_MONOREPO_APP_ROOT=frontend`
- **Backend:** Ubuntu EC2 `t3.small` (20 GB, Elastic IP) running Docker Compose, with CPU-only PyTorch
- **HTTPS:** CloudFront in front of EC2, with `CachingDisabled`, `AllViewerExceptHostHeader`, all HTTP methods, a 60 s timeout and WAF in monitor mode

See [DEPLOYMENT.md](./DEPLOYMENT.md) for step-by-step instructions.

## Limitations

- Results depend on what is publicly available online. Small B2B firms may have few or no reviews.
- Evidence extraction and classification are keyword- and rule-based, so nuance can be missed.
- Textbook passages provide citations only; they are not passed to the LLM.
- SQLite restricts the backend to a single Uvicorn worker.
- Recommendations are decision support, not guaranteed outcomes.
