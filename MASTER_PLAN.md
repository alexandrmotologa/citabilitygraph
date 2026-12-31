# `citabilitygraph`: Architecture, Engineering and Vercel Deployment Master Plan

> Generative Engine Optimization (GEO) Citability Auditor, Multi-Query AI Answer Simulation Graph, Passage Visibility Heatmap, JSON-LD Schema Verifier, and `Before -> After` Rewrite Diff Studio built with Python 3.12, FastAPI, LangGraph, PostgreSQL (`pgvector`), and Next.js.
> Target Positioning: Applied AI & Search Engineer, GEO / AI-SEO Automation Architect, Full-Stack Python + Next.js Developer.
> Ecosystem Synergy: Audits **how well a web page or article gets retrieved and cited by AI answer engines** (ChatGPT, Perplexity, Claude Search, Google AI Overviews), maintaining `0%` overlap with broken-link checkers, geofencing proxies, or internal RAG pipeline benchmarks.

---

## 1. Executive Summary and Strategic Positioning

### 1.1 Real-World Business Problem
SaaS founders, B2B marketing teams, and technical writers write long blog posts and landing pages that rank in classic search yet stay **completely invisible inside AI answers**:
1. **Fluff-Heavy Uncitable Prose:** Paragraphs full of vague adjectives (*"leading next-gen solution"*) lack extractable numeric facts, concrete definitions, or crisp comparisons that RAG-based answer engines prefer to cite.
2. **Poor Heading & Passage Independence:** Sections relying on earlier pronouns (*"As mentioned above, it costs less"*) break chunk retrieval when search engines split pages into standalone snippets.
3. **Missing Machine-Readable Entities & Schema:** Missing `JSON-LD` (`FAQPage`, `SoftwareApplication`, `HowTo`, `Article`), broken authorship/date freshness, or weak comparison tables lower citation likelihood.
4. **No Simulation Before Publishing:** Teams cannot test *which specific paragraphs* get pulled for real buyer questions or preview the exact rewrite impact before hitting publish.

### 1.2 Ecosystem Positioning Across Related Public Repositories (`0% Overlap`)

| Companion Project | Primary Responsibility | Clear Boundary vs `citabilitygraph` |
| --- | --- | --- |
| [brokenlens](https://github.com/alexandrmotologa/brokenlens) | Broken link & HTTP status crawler | Checks dead URLs/404s; does not simulate AI buyer-query retrieval, score passage citability, or generate GEO rewrite diffs |
| [reranklab](https://github.com/alexandrmotologa/reranklab) | Internal RAG benchmark comparing Dense, BM25, RRF, and Reranking | Evaluates *retrieval algorithms* on internal datasets; `citabilitygraph` audits *public content pages* for external AI answer-engine visibility |
| [scoutgraph](https://github.com/alexandrmotologa/scoutgraph) | Parallel deep-research harness synthesizing multiple docs | Creates executive briefs from multi-doc sources; does not score a landing page's GEO citability or rewrite it for AI search |
| [promptevolve](https://github.com/alexandrmotologa/promptevolve) | Automated LLM prompt optimizer | Optimizes system prompts; unrelated to web-page passage citability or `JSON-LD` structured data |
| `citabilitygraph` (this project) | **LangGraph GEO Citability Graph & Passage Heatmap** splitting a page into answer-engine chunks, simulating 6 buyer queries (`pgvector` + BM25 hybrid match), coloring **Cited vs Invisible passages**, auditing `JSON-LD` & fact density, and producing a scored **`Before -> After` Rewrite Diff** | Dedicated AI-search / GEO citability studio |

### 1.3 Portfolio and GitHub Positioning
- **GitHub Metadata Coupling (13 Topics across 4 Dimensions):**
  - *Primary Domain*: `geo`, `ai-seo`, `citability`, `applied-ai`
  - *Protocols / Formats*: `json-ld`, `html-parser`, `pgvector`, `markdown`
  - *Engineering Patterns*: `langgraph`, `hybrid-retrieval`, `content-audit`, `before-after-diff`
  - *Stack / Category*: `python`, `fastapi`, `nextjs`
- **90-Second Demo Hook:** Paste a SaaS landing page or technical article (or pick *`Fluffy B2B SaaS Pricing Page`*). Watch the **LangGraph Audit Flow** parse headings + `JSON-LD`, run **6 simulated buyer questions** against your page's passages, color the document as a **Passage Visibility Heatmap** (**emerald = frequently cited**, **slate = invisible/never retrieved**), show exact **`Fact Density / Self-Containment / Schema` scores**, click **`Generate GEO Rewrite`**, and inspect the **Before -> After Diff** lifting simulated Citation Coverage from e.g. `33%` to `83%` (real re-scored delta, never hardcoded!).

---

## 2. System Architecture

```text
+-----------------------------------------------------------------------+
|     Next.js Swiss Search-Intelligence Studio (src/app/)               |
|  Page Input -> Query-to-Passage Heatmap -> Before/After Rewrite Diff  |
+-----------------------------------------------------------------------+
                                   |
                         REST JSON (/api/*)
                                   v
+-----------------------------------------------------------------------+
|       Python 3.12 FastAPI + LangGraph GEO Engine (citabilitygraph/)   |
|                                                                       |
|  [START] -> [parse_passages]   (HTML/MD -> heading-scoped chunks      |
|                   |             + JSON-LD / date / entity extraction) |
|                   v                                                   |
|           [generate_queries]   (6 realistic buyer/technical queries)  |
|                   |                                                   |
|                   v                                                   |
|           [simulate_retrieval] (hybrid dense + BM25 passage ranking)  |
|                   |                                                   |
|                   v                                                   |
|            [score_citability]  (fact density, independence, schema,   |
|                   |             anti-fluff ratio, citation coverage)  |
|                   v                                                   |
|            [rewrite_and_rescore] (tightens top invisible passages,    |
|                                   adds FAQ/JSON-LD, RE-SCORES live!)  |
+-----------------------------------------------------------------------+
                                   |
                                   v
+-----------------------------------------------------------------------+
|   Supabase Postgres (citabilitygraph_* audits & history)              |
|   + SQLite WAL local fallback when offline                            |
+-----------------------------------------------------------------------+
```

---

## 3. Scoring Formulas & Anti-SSRF Specifications

### 3.1 Deterministic GEO Citability Score (`0..100`)
Transparently calculated from 5 measurable dimensions (zero black-box magic numbers):
1. **Simulated Query Coverage (`30 pts`):** Fraction of the 6 simulated buyer/technical questions where at least one page passage ranks strongly (`hybrid_score >= 0.45` and lexical overlap present).
2. **Fact & Evidence Density (`25 pts`):** Counts concrete verifiable units per 100 words (numbers, currencies, percentages, benchmarks, timeframes, named standards/versions) minus fluff buzzwords (`"revolutionary"`, `"cutting-edge"`, `"seamless"`, `"world-class"`, `"best-in-class"`).
3. **Passage Self-Containment (`20 pts`):** Penalizes chunks starting with unresolved pronouns/anaphora (`"It"`, `"This"`, `"They"`, `"As noted above"`) or lacking descriptive `H2/H3` context headers.
4. **Structured Format & Answer-First Clarity (`15 pts`):** Rewards crisp Q&A blocks, comparison Markdown tables, bulleted facts, and short direct opening definitions (`<= 45` words).
5. **Machine-Readable Schema & Freshness (`10 pts`):** Parses `<script type="application/ld+json">` verifying valid JSON-LD types (`Article`, `FAQPage`, `SoftwareApplication`, `HowTo`), `dateModified`, and clear author/entity attribution.

### 3.2 Real `Before -> After` Rewrite Re-Scoring
- Rewrites weak invisible passages deterministically (or via optional LLM key when configured) to:
  - replace vague marketing filler with answer-first factual templates (marking `[INSERT VERIFIED METRIC]` instead of **ever** inventing fake customer stats!);
  - prepend explicit subject/topic context removing orphan pronouns;
  - synthesize valid copyable `JSON-LD` (`FAQPage` / `SoftwareApplication`) matching page headings.
- **Honest Verification:** Runs the **exact same `simulate_retrieval` + `score_citability` pipeline** on the rewritten text so the Before -> After score delta is genuinely computed!

### 3.3 Storage Schema (`citabilitygraph_*` & SQLite Fallback)
- `citabilitygraph_audits` (`audit_id`, `workspace_id`, `source_label`, `original_score`, `rewritten_score`, `subscores_before jsonb`, `subscores_after jsonb`, `passages jsonb`, `queries jsonb`, `citation_matrix jsonb`, `json_ld_findings jsonb`, `rewritten_markdown`, `generated_jsonld`, `created_at`)
- `citabilitygraph_rate_limits` + RPC `citabilitygraph_consume_rate_limit`

### 3.4 Edge Cases & Security Guardrails
1. **Strict Anti-SSRF for Optional URL Fetch:** Users can paste Markdown/HTML directly (recommended default) OR fetch a public URL. URL mode strictly enforces `https://`, blocks embedded credentials, resolves DNS and blocks loopback/private/link-local/metadata IPs, disables auto-redirects (`follow_redirects=False`), checks `Content-Type` (`text/html`, `text/markdown`, `text/plain`), and caps body at `512 KB`.
2. **Never Fabricate Proof:** Automated rewrites explicitly insert bracketed placeholders (`[ADD YOUR REAL NUMBER]`) when factual metrics are missing rather than hallucinating fake percentages or testimonials.
3. **XSS & Payload Safety:** Pasted HTML is stripped via stdlib `html.parser` safely (zero script execution, zero `dangerouslySetInnerHTML`); input capped at `30,000` chars.
4. **Deterministic Parity:** Full audit, heatmap, query simulation, schema check, and rewrite re-scoring work cleanly with zero external paid LLM dependency.

---

## 4. Core Workflows and UI Routes

1. **`/` (Passage Visibility Heatmap & Citation Audit):**
   - Paste Markdown/HTML, fetch a safe public URL, or load 1 of 3 realistic pages (`Fluffy B2B SaaS Page`, `API Developer Docs Page`, `Well-Structured Comparison Post`).
   - Left pane: **Color-Coded Passage Heatmap** (Emerald = high citations across queries, Amber = partial, Muted Slate = invisible) with fluff-word underlines.
   - Right pane: **Citability Score Dial (`0..100`)**, **6 Simulated Buyer Queries Matrix** (click any query to highlight the exact winning passage), and **`JSON-LD` Entity Diagnostics**.
2. **`/rewrite` (`Before -> After` Diff & `JSON-LD` Generator):**
   - Side-by-side original vs GEO-optimized rewrite showing real re-scored delta (`Subscore Bars Before vs After`), copyable valid **`JSON-LD` snippet**, and Markdown download.
3. **`/history` (Saved Page Audits & CSV Benchmark):**
   - Compare multiple audited pages/revisions side by side and export audit scores as CSV/JSON.

---

## 5. UX, Visual Design Identity and Technical Stack

### 5.1 Distinct Visual Identity (Swiss Search-Intelligence Studio)
- **Genre & Palette:** *Ultra-Crisp Editorial Search Light UI* on Snow Paper (`#FFFFFF`), Soft Canvas (`#F5F7FA`), Crisp Border (`#DDE3EA`), Ink Black (`#0F172A`), Muted Steel (`#526071`), Cited Electric Cobalt (`#1D4ED8`), High-Cite Mint (`#059669`), Partial Amber (`#D97706`), Fluff/Invisible Slate (`#94A3B8`).
- **Typography:** `Plus Jakarta Sans` for sharp headings and score displays, `Inter` for body reading panes, `JetBrains Mono` (`tabular-nums`) for scores, query ranks, `JSON-LD`, and diffs.
- **Anti-Slop Floor:** Zero gradient text, zero unnecessary pills/eyebrows, `white-space: nowrap; flex-shrink: 0` on all buttons/tabs/badges, WCAG 2.1 AA contrast, full keyboard support.
- **Distinct Home (`/`) Layout:** **Document Passage Heatmap (left) linked interactively to 6-Query Citation Matrix (right)**.

### 5.2 Stack & Vercel Deployment
- **Frontend:** Next.js 15+ (App Router), React 19, TypeScript, Tailwind CSS (`src/`).
- **Backend:** Python 3.12 FastAPI + LangGraph + Pydantic v2 + Supabase Postgres + SQLite WAL fallback (`citabilitygraph/`, `api/index.py`).
- **Vercel Hybrid Routing:** `vercel.json` + `next.config.ts` dev rewrite.

---

## 6. Directory Structure

```text
citabilitygraph/
├── api/
│   └── index.py                             # Vercel Python FastAPI ASGI entrypoint
├── citabilitygraph/
│   ├── __init__.py
│   ├── config.py                            # Weights, bounds, fluff lexicon, env config
│   ├── parser.py                            # Safe HTML/MD passage splitter & JSON-LD extractor
│   ├── fetcher.py                           # Anti-SSRF HTTPS public URL fetcher
│   ├── embeddings.py                        # Deterministic 384-dim embeddings
│   ├── queries.py                           # 6-query buyer/technical simulator (det. + optional LLM)
│   ├── scorer.py                            # 5-dimension deterministic GEO Citability scorer
│   ├── rewriter.py                          # Non-fabricating passage rewriter & JSON-LD builder
│   ├── graph.py                             # LangGraph audit -> simulate -> score -> rewrite -> rescore
│   ├── storage.py                           # Supabase Postgres + SQLite WAL persistence
│   ├── seed.py                              # 3 realistic sample pages (fluffy, docs, strong GEO)
│   └── server.py                            # FastAPI REST endpoints
├── src/
│   ├── app/                                 # /, /rewrite, /history + globals.css + layout.tsx
│   ├── components/                          # PassageHeatmap, QueryCitationMatrix, ScoreBreakdown, JsonLdView, NavBar
│   └── lib/                                 # Typed API client, MD/CSV/JSON download helpers
├── docs/
│   ├── ARCHITECTURE.md
│   ├── GEO_SCORING_METHODOLOGY.md
│   ├── supabase_schema.sql
│   └── images/
├── tests/                                   # pytest suite (parser, anti-SSRF, scorer, rewriter, API)
├── pyproject.toml
├── requirements.txt
├── package.json
├── next.config.ts
├── vercel.json
├── .env.example
├── LICENSE
├── README.md
└── MASTER_PLAN.md
```

---

## 7. Implementation and Verification Roadmap

1. **Phase 1: Ecosystem Audit, Docs & Public GitHub Repo**
   - Document `0%` overlap, create public GitHub repo (`About` + 12-14 topics), add `LICENSE`, `.env.example`, `docs/`, and initial `README.md`.
2. **Phase 2: Supabase Schema & SQLite WAL Parity**
   - Author `docs/supabase_schema.sql` (`citabilitygraph_*` tables, RLS, rate-limit RPC) + SQLite parity.
3. **Phase 3: Python GEO Graph Engine (`citabilitygraph/`, `api/`, `tests/`)**
   - Implement safe HTML/MD parser, anti-SSRF fetcher, query simulator, 5-dimension scorer, non-fabricating rewriter + `JSON-LD` generator, LangGraph pipeline, and full `pytest` + `ruff` suite.
4. **Phase 4: Next.js Search-Intelligence UI (`src/`)**
   - Build `/`, `/rewrite`, `/history` with interactive Passage Heatmap <-> Query Citation Matrix, Before/After live re-score diff, `JSON-LD` snippet copy, and CSV exports.
5. **Phase 5: Automated QA, Vercel Live Deployment & Responsive/A11y Audit**
   - Verify `pytest`, `ruff`, `tsc --noEmit`, `eslint .`, `next build`, deploy to Vercel, test live audits + SSRF block + rewrite re-scoring, and run 6-viewport Playwright + accessibility checks.
6. **Phase 6 (Deferred to Final Stage): Branding, Screenshots & Demo GIF**
   - Logo, live screenshots, and `docs/images/citabilitygraph_demo.gif` deferred until the final stage.
