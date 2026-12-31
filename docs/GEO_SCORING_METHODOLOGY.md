# GEO Scoring Methodology

Every audit produces a deterministic score between `0` and `100` from five measurable dimensions. The same pipeline scores both the original document and the rewritten document so the `Before -> After` delta is genuinely recomputed.

## Dimensions and Weights

| Dimension | Max Points | Measurement |
| --- | --- | --- |
| Simulated Query Coverage | `30` | Fraction of the 6 simulated buyer queries where at least one passage meets `hybrid_score >= 0.45` and lexical overlap `>= 1` token. |
| Fact & Evidence Density | `25` | Verifiable numeric/unit/standard tokens per 100 words (numbers, currencies, percentages, timeframes, versions, named specs) minus fluff buzzword penalties. |
| Passage Self-Containment | `20` | Penalizes passages opening with unresolved anaphora (`It`, `This`, `They`, `These`, `As mentioned above`, `As noted earlier`) or missing descriptive heading context. |
| Structured Format & Answer-First Clarity | `15` | Rewards Markdown tables, Q&A heading patterns, bulleted facts, and concise opening sentences (`<= 45` words) with direct answers. |
| Machine-Readable Schema & Freshness | `10` | Validates `<script type="application/ld+json">` blocks for schema types (`Article`, `FAQPage`, `SoftwareApplication`, `HowTo`), `dateModified`/`datePublished`, and author or publisher attribution. |

## Hybrid Retrieval Model

For each simulated query `q` and passage `p`:

- **BM25 Lexical Score:** Standard Okapi BM25 (`k1=1.5`, `b=0.75`) over lowercase stemmed tokens with stopword removal, min-max normalized per query across passages.
- **Dense Similarity Score:** Deterministic 384-dim unit-normalized feature-hashed embedding vector (unigrams + character n-grams + technical tokens) scored via clamped cosine similarity.
- **Hybrid Score:** `0.55 * dense_norm + 0.45 * bm25_norm`.
- **Citation Thresholds:**
  - `cited` (Emerald): `hybrid_score >= 0.45` with lexical overlap `>= 1` token (top match per query).
  - `partial` (Amber): `0.28 <= hybrid_score < 0.45` or runner-up match with lexical overlap.
  - `invisible` (Slate): never selected as cited or partial across the 6 queries.

## Non-Fabricating Rewrite Rules

1. Remove buzzwords from the fluff lexicon (`revolutionary`, `cutting-edge`, `seamless`, `world-class`, `best-in-class`, `game-changing`, `next-generation`, `unparalleled`, `synergy`, `turnkey`).
2. Prepend explicit subject/heading context to passages starting with orphan pronouns.
3. Convert vague claims into answer-first sentences containing explicit `[ADD YOUR REAL NUMBER]` placeholders instead of invented statistics.
4. Append a structured FAQ block and summary specification table derived directly from the document headings and topics.
5. Generate valid `JSON-LD` (`FAQPage` + `Article`/`SoftwareApplication`) synchronized with the document title, headings, and FAQ questions.

## Limitations

- Deterministic 384-dim embeddings approximate semantic matching without external inference cost. They prioritize reproducibility and zero latency over full transformer-scale embeddings.
- Real answer engines also factor domain authority, crawlability, backlinks, and live freshness signals outside the text of a single page.
