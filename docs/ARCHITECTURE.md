# Architecture

`citabilitygraph` pairs a Next.js App Router frontend with a Python 3.12 FastAPI and LangGraph audit engine.

## High-Level Flow

```text
Next.js UI (/, /rewrite, /history)
        |
        | REST JSON (/api/*)
        v
FastAPI Server (citabilitygraph/server.py)
        |
        v
LangGraph Pipeline (citabilitygraph/graph.py)
  1. parse_passages       HTML/Markdown -> heading-scoped chunks + JSON-LD + dates + authors
  2. generate_queries     6 realistic buyer and technical questions
  3. simulate_retrieval   Hybrid dense (384-dim deterministic embeddings) + BM25 scoring
  4. score_citability     5-dimension deterministic score (0..100)
  5. rewrite_and_rescore  Non-fabricating rewrite + JSON-LD generation + full pipeline re-score
        |
        v
Persistence Layer (citabilitygraph/storage.py)
  - Primary: Supabase Postgres via REST API using SUPABASE_ANON_KEY + strict RLS
  - Fallback: Local SQLite in WAL mode (zero external dependency)
```

## Module Responsibilities

| Module | Purpose |
| --- | --- |
| `citabilitygraph/config.py` | Scoring weights, input caps, fluff lexicon, environment config. |
| `citabilitygraph/parser.py` | Safe stdlib `html.parser` stripping, Markdown/HTML heading-scoped chunker, `JSON-LD` extractor. |
| `citabilitygraph/fetcher.py` | Strict anti-SSRF HTTPS fetcher (`follow_redirects=False`, DNS resolution IP checks, `512 KB` cap). |
| `citabilitygraph/embeddings.py` | Deterministic 384-dim hash-projected unit embeddings and cosine similarity. |
| `citabilitygraph/queries.py` | Generates 6 buyer/technical queries deterministically from page headings and topics, with optional OpenAI enhancement. |
| `citabilitygraph/scorer.py` | Hybrid dense + BM25 passage ranking and 5-dimension GEO Citability scoring. |
| `citabilitygraph/rewriter.py` | Non-fabricating passage rewriter (inserts `[ADD YOUR REAL NUMBER]` placeholders) and valid `JSON-LD` builder. |
| `citabilitygraph/graph.py` | Compiles and invokes the LangGraph `StateGraph` (with pure-Python fallback if LangGraph runtime is unavailable). |
| `citabilitygraph/storage.py` | Dual backend persistence (Supabase PostgREST with `anon` key + RLS, or SQLite WAL) and rate limiting. |
| `citabilitygraph/seed.py` | 3 realistic sample pages (`Fluffy B2B SaaS Page`, `API Developer Docs Page`, `Well-Structured Comparison Post`). |
| `citabilitygraph/server.py` | FastAPI endpoints, structured JSON logging, rate-limit enforcement, CORS, security headers, and `/health`. |

## Security Boundaries

- **Anti-SSRF URL Fetcher:** Only `https://` URLs without embedded credentials are permitted. Every resolved IP (IPv4 and IPv6) is rejected if loopback, private, link-local, multicast, reserved, or unspecified. Redirects are disabled (`follow_redirects=False`). Only `text/html`, `text/markdown`, and `text/plain` content types are read up to `512 KB`.
- **No Raw HTML Rendering:** User input is parsed with stdlib `html.parser` into plain text and structured metadata. The UI never uses `dangerouslySetInnerHTML`.
- **Strict Input Caps:** Pasted documents are capped at `30,000` characters. Export CSV cells neutralize spreadsheet formula injection prefixes (`=`, `+`, `-`, `@`).
- **Database Isolation:** All Supabase tables use the `citabilitygraph_` prefix with RLS enabled. Database functions run as `SECURITY INVOKER` using the project `SUPABASE_ANON_KEY`.
- **Non-Fabrication Guarantee:** Automated rewrites never invent metrics, percentages, customer counts, or testimonials. Missing evidence is marked explicitly with `[ADD YOUR REAL NUMBER]`.
