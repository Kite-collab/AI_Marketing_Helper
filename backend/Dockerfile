# ── AI Marketing Intelligence — Backend Dockerfile ───────────────────────────
# Build context: repository root
# Dockerfile path: backend/Dockerfile
#
# Mount a persistent host directory at /app/data (see docker-compose.yml) so
# SQLite, run artifacts, and the FAISS knowledge base survive redeployments.

FROM python:3.11-slim

# ── System dependencies ────────────────────────────────────────────────────────
# libgl1 + libglib2.0-0  : PyMuPDF (fitz) rendering libs
# libgomp1               : OpenMP for faiss-cpu
# libxml2 + libxslt1.1   : lxml HTML parser
# curl                   : health-check
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    libgomp1 \
    libxml2 \
    libxslt1.1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# ── Working directory ─────────────────────────────────────────────────────────
WORKDIR /app

# ── Python dependencies ───────────────────────────────────────────────────────
# Copy requirements first to leverage Docker layer caching.
# Install CPU-only PyTorch first so sentence-transformers does not pull ~2.5 GB of NVIDIA CUDA libs.
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.3.1 \
    && pip install --no-cache-dir -r requirements.txt

# ── Application source ────────────────────────────────────────────────────────
COPY backend/ .

# ── Data directories ──────────────────────────────────────────────────────────
# These are created inside the image as a fallback.
# In production, /app/data is backed by the host bind mount (./backend/data).
RUN mkdir -p data/runs data/knowledge_base data/uploads

# ── Port ──────────────────────────────────────────────────────────────────────
# Optional $PORT override at runtime. 8000 is the default.
EXPOSE 8000

# ── Health check ──────────────────────────────────────────────────────────────
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:${PORT:-8000}/health || exit 1

# ── Startup ───────────────────────────────────────────────────────────────────
# Shell form so ${PORT:-8000} is expanded.
# --host 0.0.0.0 allows Docker / CloudFront traffic from outside the container.
# --workers 1 because SQLite WAL does not support multi-process writes safely.
CMD ["sh", "-c", "python -m uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
