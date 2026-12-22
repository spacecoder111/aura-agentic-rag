# ◈ AURA — Intelligence, Grounded.

> **AURA** is a production-ready, full-stack Agentic RAG research platform engineered by **Akash Kumar**.  
> Built with a **7-stage Corrective RAG (CRAG) execution graph**, **Hybrid BM25 + Dense Vector retrieval (RRF + MMR)**, **per-page PDF OCR**, a **monochrome Knowledge Base with interactive folder cards**, a **force-directed Knowledge Map**, and a **built-in Benchmarks suite**.

---

## ✨ Key Capabilities

| Layer | Highlights |
|---|---|
| **Agentic CRAG Pipeline** | 7-stage stateful workflow: `Analyze Intent → Decompose → Hybrid Retrieve → CRAG Grade → Adaptive Rewrite → Stream Synthesis → Verify Citations` with live SSE streaming and visual DAG trace inspector |
| **Hybrid Retrieval Engine** | SQLite FTS5 BM25 lexical search fused with dense semantic embeddings (Gemini `text-embedding-004` or zero-dependency subword/bigram local embeddings) via **Reciprocal Rank Fusion (RRF)** + **MMR** diversity re-ranking |
| **Universal Ingestion & OCR** | PDF (independent per-page native extraction + automatic Tesseract OCR fallback with grayscale/autocontrast), DOCX, Markdown, TXT, CSV, JSON, HTML with SHA-256 deduplication and structure-aware chunking |
| **Knowledge Base UI** | React 19, TypeScript, Tailwind CSS v4, layered monochrome dark aesthetic (`#0B0B0C` / `#121214` / `#161618`), interactive matte folder cards with fanning paper sheets, nested L-shaped tree sidebar, `⌘K` Quick Jump palette, light/dark toggle, clickable inline citations |
| **Knowledge Graph** | Automatic entity/concept extraction & co-occurrence graph rendered on an interactive drag/zoom force-directed canvas — click any node to query AURA |
| **Evaluation Lab** | Built-in deterministic RAG benchmark suite measuring **Recall@K**, **Citation Coverage**, **Grounding Score**, and **Node Latency** with Recharts visualizations |
| **Multi-Provider BYOK** | Seamless `auto` mode supporting **Google Gemini**, **OpenAI-compatible** APIs (Groq, OpenRouter, Ollama), and a **zero-key Local Grounded Synthesizer** so the app works immediately out of the box |
| **Security & Isolation** | Traversal-proof ID/filename sanitization, strict workspace directory & DB partitioning, upload extension/size validation, sliding-window rate limiting, and security headers |

---

## 🏗️ Architecture

```
┌────────────────────────────────────────────────────────────────┐
│            React 19 + TypeScript + Three.js + Recharts         │
│   Chat (SSE) · Evidence Drawer · Knowledge Base · Graph · Eval │
└───────────────────────────────┬────────────────────────────────┘
                                │ REST + Server-Sent Events
┌───────────────────────────────▼────────────────────────────────┐
│                    FastAPI Production API                      │
│     Rate Limiter · Security Headers · Workspace Isolation      │
├────────────────────────────────────────────────────────────────┤
│                 7-Stage Agentic CRAG Pipeline                  │
│  Intent → Decompose → Hybrid Retrieve → Grade → Rewrite →     │
│                 Stream Synthesis → Verify Citations            │
├───────────────────────────────┬────────────────────────────────┤
│   SQLite WAL + FTS5 (BM25)    │    OCR & Document Ingestion    │
│ Dense Embeddings + RRF + MMR  │ PyMuPDF + Tesseract + Chunking │
└───────────────────────────────┴────────────────────────────────┘
```

---

## 🚀 Quick Start (Local Development)

### 1. Backend
```bash
cd RAG
python -m pip install -r requirements.txt
uvicorn api.main:app --host 127.0.0.1 --port 8000 --reload
```

### 2. Frontend
```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173** — AURA automatically seeds the **AI Systems Research** demo workspace on first launch so you can immediately explore grounded chat, citations, Knowledge Graph, and the Eval Lab.

---

## 🐳 Docker & Railway Deployment

AURA compiles its React frontend and FastAPI + Tesseract OCR backend into a **single lightweight Docker container** (~260 MB, zero PyTorch bloat):

```bash
docker build -t aura-2 .
docker run -p 8000:8000 -e GEMINI_API_KEY=your_key aura-2
```

For **Railway**, simply connect this repository (`railway.toml` + `Dockerfile` are pre-configured with `/api/health` readiness probes). Optionally set:

- `GEMINI_API_KEY` — enables Gemini generative reasoning + `text-embedding-004`
- `OPENAI_API_KEY` — optional OpenAI-compatible provider
- `AURA_DATA_DIR=/data` — attach a Railway Volume for persistent storage across redeploys

---

## 🧪 Testing & CI

```bash
cd RAG
pytest -v

cd ../frontend
npx tsc --noEmit
npm run build
```

GitHub Actions (`.github/workflows/ci.yml`) automatically runs backend unit/security/RAG/eval tests and frontend TypeScript + Vite production builds on every push and PR.

---

## 👤 Author

**Akash Kumar** — [spacecoder111/aura-agentic-rag](https://github.com/spacecoder111/aura-agentic-rag)
