# citabilitygraph

Generative Engine Optimization (GEO) citability auditor that splits a web page or Markdown article into heading-scoped passages, simulates 6 buyer and technical queries with hybrid dense + BM25 retrieval, visualizes a Passage Visibility Heatmap (cited vs partial vs invisible), validates `JSON-LD` schema, rewrites weak passages without inventing metrics (`[ADD YOUR REAL NUMBER]`), and genuinely re-scores the `Before -> After` delta.

## Features

- **Passage Visibility Heatmap:** Interactive document view linking each heading-scoped chunk to its citation status (`cited`, `partial`, `invisible`) and highlighting marketing fluff words inline.
- **6-Query Buyer Simulation:** Generates 6 realistic buyer and developer questions from your content (deterministic by default, with optional OpenAI enhancement) and ranks passages using hybrid BM25 + 384-dim embedding similarity.
- **5-Dimension GEO Score (`0..100`):** Transparently scores Query Coverage (`30`), Fact & Evidence Density (`25`), Passage Self-Containment (`20`), Structured Format & Answer-First Clarity (`15`), and Schema & Freshness (`10`).
- **Non-Fabricating Rewrite Studio:** Tightens weak and invisible passages, resolves orphan pronouns, appends structured FAQ/table scaffolding with `[ADD YOUR REAL NUMBER]` placeholders, generates valid `JSON-LD`, and runs the identical audit pipeline again to verify the real score delta.
- **Strict Anti-SSRF URL Fetcher:** Paste HTML or Markdown directly (recommended default) or fetch public `https://` URLs with DNS private-IP blocking, disabled redirects, content-type filtering, and a `512 KB` body cap.
- **History & Exports:** Persists audits to Supabase Postgres (using `SUPABASE_ANON_KEY` + RLS) with automatic SQLite WAL fallback, and exports results as CSV (formula-injection safe), JSON, or Markdown.

## Architecture

- **Frontend:** Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS v4 (Swiss Search-Intelligence Light UI).
- **Backend:** Python 3.12, FastAPI, LangGraph, Pydantic v2, httpx.
- **Storage:** Supabase Postgres (`citabilitygraph_*` tables with RLS and `SECURITY INVOKER` rate-limit RPC) with local SQLite WAL fallback.
- **Docs:** See [docs/INDEX.md](docs/INDEX.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), and [docs/GEO_SCORING_METHODOLOGY.md](docs/GEO_SCORING_METHODOLOGY.md).

## Ecosystem Positioning

| Project | Focus | Boundary vs `citabilitygraph` |
| --- | --- | --- |
| [brokenlens](https://github.com/alexandrmotologa/brokenlens) | Broken link and HTTP status crawler | Checks dead URLs/404s; does not simulate AI buyer queries or score passage citability. |
| [reranklab](https://github.com/alexandrmotologa/reranklab) | Internal RAG benchmark for Dense, BM25, RRF, and Reranking | Evaluates retrieval algorithms on internal datasets; `citabilitygraph` audits public content pages for AI answer visibility. |
| [scoutgraph](https://github.com/alexandrmotologa/scoutgraph) | Parallel deep-research synthesizer across multiple docs | Builds multi-doc briefs; does not score landing page GEO citability or produce `Before -> After` rewrites. |
| [promptevolve](https://github.com/alexandrmotologa/promptevolve) | Automated LLM prompt optimizer | Optimizes system prompts; unrelated to web-page passages or `JSON-LD` schema verification. |
| `citabilitygraph` | Public-page GEO citability graph, heatmap, schema audit, and live re-scored rewrite studio | Dedicated AI-search and citability auditing tool. |

## Local Development

### 1. Python backend

```bash
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
pip install -e ".[dev]"
cp .env.example .env
uvicorn citabilitygraph.server:app --reload --port 8000
```

### 2. Next.js frontend

```bash
npm install
npm run dev
```

Open `http://localhost:3000`. API requests to `/api/*` proxy to `http://127.0.0.1:8000` in development via `next.config.ts`.

## Verification Commands

```bash
pytest -q
ruff check citabilitygraph api tests
npx tsc --noEmit
npm run lint
npm run build
```

## API Endpoints

- `GET /api/health` - Readiness check and active storage backend (`supabase` or `sqlite`).
- `GET /api/samples` - 3 realistic built-in sample pages (`Fluffy B2B SaaS Page`, `API Developer Docs Page`, `Well-Structured Comparison Post`).
- `POST /api/audit` - Runs the full LangGraph GEO audit and rewrite pipeline on pasted text or a safe `https://` URL.
- `GET /api/audits` - Paginated audit history (`limit`, `offset`).
- `GET /api/audits/{audit_id}` - Retrieves a saved audit with full heatmap, matrix, schema findings, and rewrite diff.
- `DELETE /api/audits/{audit_id}` - Deletes a saved audit record.

## Supabase Setup (Optional)

Run [docs/supabase_schema.sql](docs/supabase_schema.sql) in your Supabase SQL editor. Configure `SUPABASE_URL` and `SUPABASE_ANON_KEY` in `.env` (or deployment environment variables). The schema uses RLS and `SECURITY INVOKER` functions exclusively. When unset, the app uses a local SQLite WAL database automatically.

## License

MIT License. See [LICENSE](LICENSE).
