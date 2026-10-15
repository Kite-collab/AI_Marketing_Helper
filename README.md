# AI Marketing Intelligence

A complete, evidence-driven AI Marketing Intelligence SaaS application for small and medium-sized businesses. Every recommendation is grounded in real web research, customer evidence, and marketing theory—never invented advice.

## Quick Start (Windows)

### 1. Backend Setup

```powershell
cd "D:\versions\v5 hehe\AI_Marketing_Intelligence\backend"

# Create virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt

# Configure secrets
Copy-Item .env.example .env
# Edit .env and fill in GROQ_API_KEY and TAVILY_API_KEY

# Start server
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 2. Ingest Marketing Textbook (optional but recommended)

```powershell
# With venv activated:
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/knowledge-base/ingest-path" `
  -Method POST `
  -ContentType "application/json" `
  -Body '{"pdf_path": "D:/versions/v5 hehe/marketing_management_14th_edition.pdf"}'
```

Or via Swagger UI: http://localhost:8000/docs → `POST /api/v1/knowledge-base/ingest`

### 3. Frontend Setup

```powershell
cd "D:\versions\v5 hehe\AI_Marketing_Intelligence\frontend"
npm install
npm run dev
```

Open http://localhost:3000

### 4. Run Tests

```powershell
cd "D:\versions\v5 hehe\AI_Marketing_Intelligence\backend"
.\venv\Scripts\Activate.ps1
pytest tests/ -v
```

## Architecture

See [ARCHITECTURE.md](./docs/ARCHITECTURE.md) for full architecture documentation.

## Key Design Principles

- **Evidence-grounded**: Every recommendation traces back to specific evidence items with IDs.
- **Deterministic strategy**: The LLM explains recommendations; it does NOT make them.
- **Run isolation**: Each analysis run has its own artifact directory; runs never cross-contaminate.
- **Honest empty states**: If evidence is insufficient, the system says so—no invented advice.
- **Conservative competitors**: Competitor confirmation requires multiple independent signals.

## Application Features

| Feature | Status |
|---------|--------|
| Business onboarding | ✅ |
| Web research (Tavily) | ✅ |
| Source classification | ✅ |
| Evidence extraction | ✅ |
| Customer intelligence | ✅ |
| Competitor discovery | ✅ |
| PDF knowledge base (FAISS) | ✅ |
| Marketing theory RAG | ✅ |
| Deterministic strategy engine | ✅ |
| Groq natural-language explanations | ✅ |
| Run history & isolation | ✅ |
| Full test suite | ✅ |

## Environment Variables

| Variable | Required | Purpose |
|----------|----------|---------|
| `GROQ_API_KEY` | Optional | LLM explanations (falls back to deterministic) |
| `TAVILY_API_KEY` | Optional | Web research (skipped if absent) |
| `GROQ_MODEL` | Optional | Groq model ID (default: `openai/gpt-oss-20b`) |
| `DATABASE_URL` | Optional | SQLite path (default: `sqlite:///./data/app.db`) |
| `KNOWLEDGE_BASE_PATH` | Optional | FAISS index location |

## API Documentation

Interactive API docs available at http://localhost:8000/docs when the backend is running.
