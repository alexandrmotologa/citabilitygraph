<p align="center">
  <img src="docs/images/logo.png?raw=true" alt="citabilitygraph Logo" width="130" style="border-radius: 24px;" />
</p>

<h1 align="center">citabilitygraph</h1>

<p align="center">
  Generative Engine Optimization (GEO) citability auditor, 6-query hybrid retrieval simulator, passage visibility heatmap, JSON-LD checker, and live Before-to-After rewrite studio.
</p>

<p align="center">
  <a href="https://citabilitygraph.vercel.app">Live Demo</a> ·
  <a href="docs/ARCHITECTURE.md">Architecture</a> ·
  <a href="docs/GEO_SCORING_METHODOLOGY.md">Scoring Methodology</a> ·
  <a href="LICENSE">MIT License</a>
</p>

---

`citabilitygraph` splits a web page or Markdown article into heading-scoped passages, simulates 6 buyer and technical questions with hybrid dense + BM25 retrieval, colors each passage by citation visibility (`cited`, `partial`, `invisible`), checks `JSON-LD` schema, rewrites weak passages without inventing statistics (`[ADD YOUR REAL NUMBER]`), and re-runs the identical audit pipeline to verify the real `Before -> After` delta.

## Live Demo

<p align="center">
  <img src="docs/images/citabilitygraph_demo.gif" alt="citabilitygraph animated walkthrough" width="900" />
</p>

Try the deployed studio at **[citabilitygraph.vercel.app](https://citabilitygraph.vercel.app)**.

## Screenshots

| Passage Visibility Heatmap (Fluffy B2B SaaS Page) | API Developer Docs Audit |
| --- | --- |
| ![Passage Visibility Heatmap](docs/images/citabilitygraph_heatmap.png) | ![API Developer Docs Audit](docs/images/citabilitygraph_docs.png) |

| Before to After Rewrite Diff | Saved Page Audits History |
| --- | --- |
| ![Before to After Rewrite Diff](docs/images/citabilitygraph_rewrite.png) | ![Saved Page Audits History](docs/images/citabilitygraph_history.png) |

## Real Benchmark Scores (Built-in Samples)

| Sample Page | Before | After Rewrite | Query Coverage | Unique Facts |
| --- | --- | --- | --- | --- |
| Fluffy B2B SaaS Page | `24.8` | `67.7` (`+42.9`) | `16.7%` -> `83.3%` | `0` -> `0` |
| API Developer Docs Page | `64.7` | `97.6` (`+32.9`) | `50.0%` -> `100.0%` | `18` -> `18` |
| Well-Structured Comparison Post | `96.4` | `96.6` (`+0.2`) | `100.0%` -> `100.0%` | `39` -> `39` |

Rewrites never invent customer stats, certifications, or uptime figures. Unique factual tokens are deduplicated document-wide and placeholder values (`[ADD ...]`) never earn schema or fact credit.

## Features

- **Passage Visibility Heatmap:** Heading-scoped chunk inspection showing citation status (`cited`, `partial`, `invisible`), orphan pronoun warnings, and inline buzzword highlights.
- **6-Query Buyer Simulation:** Generates 6 buyer and developer queries from page content (deterministic by default, optional OpenAI enhancement via `OPENAI_API_KEY`) and ranks chunks using saturated Okapi BM25 + deterministic 384-dim cosine similarity.
- **5-Dimension GEO Score (`0..100`):** Query Coverage (`30`), Fact & Evidence Density (`25`), Passage Self-Containment (`20`), Structured Format & Answer-First Clarity (`15`), and Schema & Freshness (`10`).
- **Non-Fabricating Rewrite Studio (`/rewrite`):** Stacked Before/After subscore bars, section diff badges (`Added`, `Modified`, `Unchanged`), `[ADD YOUR REAL NUMBER]` chips, and copyable `JSON-LD` (`@graph` with `Article`/`SoftwareApplication` + `FAQPage`).
- **Strict Anti-SSRF URL Fetcher:** Paste HTML or Markdown directly (recommended default) or fetch public `https://` URLs with single-lookup DNS pinning (mitigates DNS rebinding), disabled redirects, private/loopback/metadata IP blocking, content-type checks, and a `512 KB` limit.
- **Persistence & Exports (`/history`):** Supabase Postgres (`SUPABASE_ANON_KEY` + RLS + `SECURITY INVOKER` rate-limit RPC) with local SQLite WAL fallback, plus formula-safe CSV, JSON, and Markdown exports.

## Architecture

- **Frontend:** Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS v4 (Swiss Search-Intelligence Light UI, WCAG 100/100 across `/`, `/rewrite`, `/history`).
- **Backend:** Python 3.12, FastAPI, LangGraph, Pydantic v2, httpx.
- **Storage:** Supabase Postgres (`citabilitygraph_*` tables) or local SQLite WAL.
- **Docs:** [docs/INDEX.md](docs/INDEX.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/GEO_SCORING_METHODOLOGY.md](docs/GEO_SCORING_METHODOLOGY.md).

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

Open `http://localhost:3000`. API calls to `/api/*` proxy to `http://127.0.0.1:8000` during development via `next.config.ts`.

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
- `GET /api/samples` - 3 built-in sample pages (`Fluffy B2B SaaS Page`, `API Developer Docs Page`, `Well-Structured Comparison Post`).
- `POST /api/audit` - Runs the LangGraph GEO audit and rewrite pipeline on pasted text, a sample page, or a safe `https://` URL.
- `GET /api/audits` - Paginated audit history (`limit`, `offset`).
- `GET /api/audits/{audit_id}` - Retrieves a saved audit with heatmap, query matrix, schema findings, and rewrite diff.
- `DELETE /api/audits/{audit_id}` - Deletes a saved audit record.

## Supabase Setup (Optional)

Run [docs/supabase_schema.sql](docs/supabase_schema.sql) in your Supabase SQL editor and set `SUPABASE_URL` and `SUPABASE_ANON_KEY`. The schema uses RLS and `SECURITY INVOKER` functions exclusively. When unset, the app falls back automatically to local SQLite WAL.

## License

MIT License. See [LICENSE](LICENSE).
