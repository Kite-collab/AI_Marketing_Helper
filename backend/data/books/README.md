# Books / Source Documents

This folder contains the marketing textbook PDF used to build the knowledge base.

## Current document

- **Marketing Management** — Philip Kotler & Kevin Lane Keller (14th Edition)
  - Ingested: 812 pages, 7,374 chunks
  - Embedding model: `all-MiniLM-L6-v2`
  - FAISS index: `../knowledge_base/faiss.index`

## Adding a new PDF

To replace or update the knowledge base:

```bash
# Upload via the API (server must be running)
curl -X POST http://localhost:8000/api/v1/knowledge-base/ingest \
  -F "file=@./your_book.pdf"
```

Or place the PDF here and use the ingest-path endpoint:
```bash
curl -X POST "http://localhost:8000/api/v1/knowledge-base/ingest-path?pdf_path=./data/books/your_book.pdf"
```

## Git LFS

PDF files in this folder are tracked with Git LFS.
Run `git lfs install` once before cloning/pulling if you need the PDF locally.
The FAISS index and chunks in `../knowledge_base/` are committed as regular binary files (≈16 MB total).
