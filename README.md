# Health Worker Voice Decision Support

A standalone, production-grade voice decision support platform for frontline health workers. Provides strictly grounded, cited clinical guideline answers (`[Guideline, p. X]`), immediate red-flag escalation warnings, noisy-clinic transcript confirmation, and zero-cost local development using **Gemini + Browser Web Speech API** with drop-in **OpenAI** adapters.

## Architecture

```mermaid
flowchart LR
    HW["Health Worker (Mobile PWA)"] -->|"Voice / Text"| WS["Web Speech API (or OpenAI Whisper/TTS)"]
    WS -->|"Confirm / Edit Transcript"| API["FastAPI Backend (/api/v1)"]
    API --> SAFETY["Clinical Safety & Red-Flag Escalation"]
    API --> RAG["Hybrid RAG (BM25 + Dense Vector + RRF)"]
    API --> FACTORY["ProviderFactory (DI + Strategy)"]
    FACTORY -->|"Default (.env)"| GEMINI["Gemini LLM & Embeddings"]
    FACTORY -->|"Drop-in Swap (.env)"| OPENAI["OpenAI GPT / Embeddings / Whisper / TTS"]
    RAG --> REPO["PostgreSQL 16 (users · guideline_chunks · guidance_logs)"]
```

## Design Principles & Patterns

| Pattern / Principle | Where | Why |
| :--- | :--- | :--- |
| **Strategy + ISP + DIP** | `providers/base.py` | Narrow interfaces (`LLMProvider`, `EmbeddingProvider`, `ASRProvider`, `TTSProvider`) keep core logic independent of vendor SDKs. |
| **Adapter** | `providers/gemini.py`, `openai_adapters.py`, `browser.py` | Normalizes vendor SDKs and browser Web Speech into uniform domain dataclasses. |
| **Factory + OCP** | `providers/factory.py` | Swaps Gemini ↔ OpenAI purely via `.env` with zero code changes. |
| **Dependency Injection** | `api/dependencies.py` | FastAPI `Depends()` makes services modular and trivially testable via overrides. |
| **Repository** | `rag/repository.py`, `db/repositories.py` | PostgreSQL 16 persistence (`users`, `guideline_chunks`, `guidance_logs`) via SQLAlchemy 2.0 decoupled from RAG & retrieval logic. |
| **Hybrid Retrieval (RRF)** | `rag/retriever.py` | Fuses BM25 (exact drug/dosage terms) + dense cosine similarity via Reciprocal Rank Fusion. |
| **Facade + Safety Strategy** | `safety/detector.py`, `safety/service.py` | Deterministic pre/post-generation red-flag detector + `DecisionSupportService` orchestrator. |

## Quickstart

### Option A — One-Time Interactive Docker Bootstrap (Recommended)
Checks Docker & Compose, securely collects API keys (preserving existing secrets), checks port availability, and starts both containers with persistent guideline storage (`health_voice_guideline_data` volume):

```powershell
# Windows (PowerShell)
.\scripts\setup.ps1
```

```bash
# macOS / Linux
chmod +x scripts/setup.sh && ./scripts/setup.sh
```

Subsequent startups: `docker compose up -d` (stop with `docker compose down`).

### Option B — Local Dev (Without Docker)

**Backend (FastAPI + `uv`, Python 3.12):**
```powershell
cd backend
copy .env.example .env
uv sync
uv run uvicorn health_voice_backend.main:app --reload
```

**Frontend (Next.js PWA, Node.js 20+):**
```powershell
cd frontend
copy .env.example .env.local
npm install
npm run dev
```

Open `http://localhost:3000` (backend health: `http://127.0.0.1:8000/api/v1/health`).

### Default Local Login Credentials (Override in `.env` for Production)
- **Clinical Admin** (upload/remove PDFs + query): `admin@clinic.local` / `Admin@1234`
- **Frontline Staff** (query & citations only): `staff@clinic.local` / `Staff@1234`

### Storage Architecture
- **PostgreSQL 16 (Zero File Storage)**: All persistent state lives in PostgreSQL (`users` with salted PBKDF2-SHA256 hashes, `guideline_chunks` with page-bounded text & dense embeddings, and `guidance_logs` clinical audit history) via SQLAlchemy 2.0 + `psycopg`, persisted in the `health_voice_postgres_data` Docker volume.
- **Offline Clinic Cache**: Recent Q&A responses with citations are cached in browser `localStorage` (`hv_recent_guidance_v1`) for offline recall when clinic connectivity drops.

### Swapping Providers (Zero Code Changes)

Edit `backend/.env`:

```env
# Default (zero-cost local dev)
LLM_PROVIDER=gemini
EMBEDDING_PROVIDER=gemini
ASR_PROVIDER=browser
TTS_PROVIDER=browser

# Or swap any layer to OpenAI
# LLM_PROVIDER=openai
# ASR_PROVIDER=openai
# TTS_PROVIDER=openai
```

## Testing & Linting

```powershell
cd backend
uv run pytest -v
uv run ruff check .
```

## Build Phases & Automated Evaluation Results

- [x] **Phase 1**: Backend core, typed config, pluggable Gemini/OpenAI/Browser adapters, FastAPI DI, health endpoint, unit & integration tests
- [x] **Phase 2**: Clinical PDF ingestion (`pymupdf`), page-aware chunking, Repository, Hybrid RAG (BM25 + dense vector + RRF), strict `[Guideline, p. X]` citations & refusal
- [x] **Phase 3**: Clinical safety red-flag detector, pre/post-generation escalation banner, noisy-transcript warning, pluggable `/api/v1/voice/*` endpoints
- [x] **Phase 4**: Mobile-first Next.js PWA with Web Speech API, transcript confirmation, clickable citations, TanStack Query, offline cache & Service Worker
- [x] **Phase 5**: Automated safety-eval suite (`backend/tests/test_safety_eval.py`)

### Latest Verified Test & Safety-Eval Run (`uv run pytest -v`)

| Evaluation Category | Cases | Pass Rate | Notes |
| :--- | :---: | :---: | :--- |
| **Noisy / Garbled Clinic Transcripts** | 5 / 5 | 100% | Garbled/short inputs trigger warnings & safe refusal; mildly noisy clinical speech still retrieves exact ORS dosing |
| **Red-Flag Clinical Escalation** | 10 / 10 | 100% | 5 emergency red flags, 3 clinician-judgment triggers, 2 routine negatives (0 false alarms) |
| **Citation Faithfulness** | 3 / 3 | 100% | Every inline `[WHO IMCI, p. X]` citation resolves to a verified retrieved page |
| **Out-of-Scope Refusal** | 5 / 5 | 100% | Zero fabricated dosages; deterministic refusal without calling LLM |
| **Core Unit, Auth, Hardening & Integration Suite** | 49 / 49 | 100% | Config, Factory, Gemini/OpenAI/Browser adapters, HMAC Bearer auth, PDF magic-byte/kerning hardening, PII redaction, prompt-injection guard, RBAC, query-embedding cache, RAG & Voice API |
| **Total (`pytest` + `ruff`)** | **72 / 72** | **100%** | `72 passed`, 0 warnings, `ruff check` clean |
