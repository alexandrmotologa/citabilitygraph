"""Hybrid BM25 + dense retrieval simulator and 5-dimension GEO Citability scorer."""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from typing import Any

from .config import (
    BM25_WEIGHT,
    CITED_THRESHOLD,
    DENSE_WEIGHT,
    PARTIAL_THRESHOLD,
    WEIGHT_FACT_DENSITY,
    WEIGHT_FORMAT_CLARITY,
    WEIGHT_QUERY_COVERAGE,
    WEIGHT_SCHEMA_FRESHNESS,
    WEIGHT_SELF_CONTAINMENT,
)
from .embeddings import cosine_similarity, embed_text, tokenize
from .parser import ParsedDocument, Passage


@dataclass
class SimulationResult:
    overall_score: float
    coverage_pct: float
    cited_queries: int
    total_queries: int
    subscores: dict[str, dict[str, float]]
    passages: list[dict[str, Any]]
    citation_matrix: list[dict[str, Any]]
    cited_passage_count: int
    partial_passage_count: int
    invisible_passage_count: int
    fluff_count: int
    fact_count: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "overall_score": self.overall_score,
            "coverage_pct": self.coverage_pct,
            "cited_queries": self.cited_queries,
            "total_queries": self.total_queries,
            "subscores": self.subscores,
            "passages": self.passages,
            "citation_matrix": self.citation_matrix,
            "cited_passage_count": self.cited_passage_count,
            "partial_passage_count": self.partial_passage_count,
            "invisible_passage_count": self.invisible_passage_count,
            "fluff_count": self.fluff_count,
            "fact_count": self.fact_count,
        }


def _bm25_scores(query_tokens: list[str], doc_token_lists: list[list[str]], k1: float = 1.5, b: float = 0.75) -> list[float]:
    n_docs = len(doc_token_lists)
    if n_docs == 0 or not query_tokens:
        return [0.0] * n_docs

    doc_lens = [len(tokens) for tokens in doc_token_lists]
    avgdl = sum(doc_lens) / max(1, n_docs)
    df: Counter[str] = Counter()
    tf_list: list[Counter[str]] = []
    for tokens in doc_token_lists:
        tf = Counter(tokens)
        tf_list.append(tf)
        for term in tf:
            df[term] += 1

    scores: list[float] = []
    q_terms = set(query_tokens)
    for idx, tf in enumerate(tf_list):
        score = 0.0
        dl = doc_lens[idx]
        denom_base = k1 * (1.0 - b + b * (dl / max(1.0, avgdl)))
        for term in q_terms:
            freq = tf.get(term, 0)
            if freq == 0:
                continue
            term_df = df.get(term, 0)
            idf = math.log(1.0 + (n_docs - term_df + 0.5) / (term_df + 0.5))
            score += idf * (freq * (k1 + 1.0)) / (freq + denom_base)
        scores.append(score)
    return scores


def _clone_passage(p: Passage) -> Passage:
    return Passage(
        passage_id=p.passage_id,
        index=p.index,
        heading=p.heading,
        heading_level=p.heading_level,
        text=p.text,
        word_count=p.word_count,
        fact_count=p.fact_count,
        fact_matches=list(p.fact_matches),
        fluff_matches=list(p.fluff_matches),
        has_orphan_opener=p.has_orphan_opener,
        orphan_trigger=p.orphan_trigger,
        has_table=p.has_table,
        has_bullets=p.has_bullets,
        is_faq=p.is_faq,
        first_sentence_words=p.first_sentence_words,
    )


def simulate_and_score(doc: ParsedDocument, queries: list[dict[str, str]]) -> SimulationResult:
    """Run hybrid BM25 + dense retrieval simulation and compute exact 5-dimension score."""
    passages = [_clone_passage(p) for p in doc.passages]
    doc_texts = [f"{p.heading}. {p.text}" for p in passages]
    doc_tokens = [tokenize(t) for t in doc_texts]
    doc_vecs = [embed_text(t) for t in doc_texts]

    citation_matrix: list[dict[str, Any]] = []
    cited_queries = 0
    title_token_set = set(tokenize(doc.title))

    for query in queries:
        q_text = query["text"]
        q_id = query["query_id"]
        q_intent = query.get("intent", "")
        q_tokens = tokenize(q_text)
        q_vec = embed_text(q_text)
        bm25_raw = _bm25_scores(q_tokens, doc_tokens)
        dense_raw = [cosine_similarity(q_vec, dv) for dv in doc_vecs]

        candidates: list[dict[str, Any]] = []
        q_token_set = set(q_tokens)
        # Exclude product-title tokens on non-definition queries so mentioning only the brand
        # name does not falsely satisfy pricing, security, API, comparison, or proof queries.
        intent_tokens = (
            q_token_set
            if q_intent == "definition"
            else (q_token_set - title_token_set) or q_token_set
        )
        for i, p in enumerate(passages):
            bm25_norm = (bm25_raw[i] / (bm25_raw[i] + 2.2)) if bm25_raw[i] > 0 else 0.0
            dense_norm = dense_raw[i]
            p_token_set = set(doc_tokens[i])
            overlap_tokens = sorted(intent_tokens.intersection(p_token_set))
            overlap_count = len(overlap_tokens)
            intent_ratio = overlap_count / max(1, len(intent_tokens))
            hybrid = (DENSE_WEIGHT * dense_norm) + (BM25_WEIGHT * bm25_norm)
            if overlap_count == 0:
                hybrid *= 0.25
            elif intent_ratio >= 0.30:
                hybrid = min(1.0, hybrid + 0.08)
            else:
                hybrid *= 0.82

            # Bonus when passage carries concrete facts or structured format for answer extraction
            if p.fact_count >= 2 and overlap_count >= 1:
                hybrid = min(1.0, hybrid + 0.06)

            candidates.append(
                {
                    "passage_id": p.passage_id,
                    "heading": p.heading,
                    "hybrid_score": round(hybrid, 4),
                    "dense_score": round(dense_norm, 4),
                    "bm25_score": round(bm25_norm, 4),
                    "overlap_tokens": overlap_tokens[:6],
                    "overlap_count": overlap_count,
                    "_idx": i,
                }
            )

        candidates.sort(key=lambda c: c["hybrid_score"], reverse=True)
        top = candidates[0] if candidates else None
        status = "invisible"

        if top and top["hybrid_score"] >= CITED_THRESHOLD and top["overlap_count"] >= 1:
            status = "cited"
            cited_queries += 1
            winner = passages[top["_idx"]]
            winner.citation_status = "cited"
            winner.cited_by_queries.append(q_id)
            winner.max_hybrid_score = max(winner.max_hybrid_score, top["hybrid_score"])
            # Mark runner-up as partial if genuinely relevant
            if len(candidates) > 1:
                runner = candidates[1]
                if runner["hybrid_score"] >= PARTIAL_THRESHOLD and runner["overlap_count"] >= 1:
                    rp = passages[runner["_idx"]]
                    if rp.citation_status != "cited":
                        rp.citation_status = "partial"
                    rp.partial_by_queries.append(q_id)
                    rp.max_hybrid_score = max(rp.max_hybrid_score, runner["hybrid_score"])
        elif top and top["hybrid_score"] >= PARTIAL_THRESHOLD and top["overlap_count"] >= 1:
            status = "partial"
            partial_p = passages[top["_idx"]]
            if partial_p.citation_status != "cited":
                partial_p.citation_status = "partial"
            partial_p.partial_by_queries.append(q_id)
            partial_p.max_hybrid_score = max(partial_p.max_hybrid_score, top["hybrid_score"])

        ranked_clean = [
            {
                "passage_id": c["passage_id"],
                "heading": c["heading"],
                "hybrid_score": c["hybrid_score"],
                "dense_score": c["dense_score"],
                "bm25_score": c["bm25_score"],
                "overlap_tokens": c["overlap_tokens"],
            }
            for c in candidates[:3]
        ]

        citation_matrix.append(
            {
                "query_id": q_id,
                "intent": query["intent"],
                "persona": query["persona"],
                "text": q_text,
                "status": status,
                "winning_passage_id": top["passage_id"] if top and status != "invisible" else None,
                "winning_heading": top["heading"] if top and status != "invisible" else None,
                "top_score": top["hybrid_score"] if top else 0.0,
                "ranked_passages": ranked_clean,
            }
        )

    total_queries = max(1, len(queries))
    coverage_ratio = cited_queries / total_queries
    coverage_score = round(coverage_ratio * WEIGHT_QUERY_COVERAGE, 2)

    # Dimension 2: Fact & Evidence Density (25 pts)
    # Deduplicate factual tokens document-wide so repeating a title/version string across
    # headings or FAQ scaffolds never inflates the fact count artificially.
    total_words = max(1, sum(p.word_count for p in passages))
    unique_facts = {match.lower() for p in passages for match in p.fact_matches}
    total_facts = len(unique_facts)
    total_fluff = sum(len(p.fluff_matches) for p in passages)
    facts_per_100 = (total_facts / total_words) * 100.0
    fluff_per_100 = (total_fluff / total_words) * 100.0
    # 5.5 unique verifiable facts per 100 words earns full raw fact credit before fluff penalty
    raw_fact = min(1.0, facts_per_100 / 5.5) * WEIGHT_FACT_DENSITY
    fluff_penalty = min(WEIGHT_FACT_DENSITY * 0.7, fluff_per_100 * 3.0)
    fact_score = round(max(0.0, raw_fact - fluff_penalty), 2)

    # Dimension 3: Passage Self-Containment (20 pts)
    if passages:
        self_contained_points = 0.0
        for p in passages:
            p_score = 1.0
            if p.has_orphan_opener:
                p_score -= 0.45
            if p.heading.lower() in {"overview", "introduction", "untitled"}:
                p_score -= 0.2
            if p.word_count < 12:
                p_score -= 0.15
            self_contained_points += max(0.0, p_score)
        containment_score = round((self_contained_points / len(passages)) * WEIGHT_SELF_CONTAINMENT, 2)
    else:
        containment_score = 0.0

    # Dimension 4: Structured Format & Answer-First Clarity (15 pts)
    if passages:
        has_any_table = any(p.has_table for p in passages)
        has_any_faq = any(p.is_faq for p in passages)
        has_any_bullets = any(p.has_bullets for p in passages)
        concise_openers = sum(1 for p in passages if 4 <= p.first_sentence_words <= 45) / len(passages)
        format_score = 0.0
        format_score += 4.5 if has_any_table else 0.0
        format_score += 4.0 if has_any_faq else 0.0
        format_score += 3.0 if has_any_bullets else 0.0
        format_score += 3.5 * concise_openers
        format_score = round(min(WEIGHT_FORMAT_CLARITY, format_score), 2)
    else:
        format_score = 0.0

    # Dimension 5: Machine-Readable Schema & Freshness (10 pts)
    jl = doc.json_ld
    schema_score = 0.0
    if jl.valid_blocks > 0 and jl.invalid_blocks == 0:
        schema_score += 3.0
    elif jl.valid_blocks > 0:
        schema_score += 1.5
    if jl.recommended_types_present:
        schema_score += 3.0
    if jl.has_date_modified or jl.has_date_published:
        schema_score += 2.0
    if jl.has_author_or_publisher:
        schema_score += 2.0
    schema_score = round(min(WEIGHT_SCHEMA_FRESHNESS, schema_score), 2)

    overall = round(
        min(100.0, coverage_score + fact_score + containment_score + format_score + schema_score),
        1,
    )

    subscores = {
        "query_coverage": {"score": coverage_score, "max": WEIGHT_QUERY_COVERAGE},
        "fact_density": {"score": fact_score, "max": WEIGHT_FACT_DENSITY},
        "self_containment": {"score": containment_score, "max": WEIGHT_SELF_CONTAINMENT},
        "format_clarity": {"score": format_score, "max": WEIGHT_FORMAT_CLARITY},
        "schema_freshness": {"score": schema_score, "max": WEIGHT_SCHEMA_FRESHNESS},
    }

    cited_p = sum(1 for p in passages if p.citation_status == "cited")
    partial_p = sum(1 for p in passages if p.citation_status == "partial")
    invisible_p = sum(1 for p in passages if p.citation_status == "invisible")

    return SimulationResult(
        overall_score=overall,
        coverage_pct=round(coverage_ratio * 100.0, 1),
        cited_queries=cited_queries,
        total_queries=len(queries),
        subscores=subscores,
        passages=[p.to_dict() for p in passages],
        citation_matrix=citation_matrix,
        cited_passage_count=cited_p,
        partial_passage_count=partial_p,
        invisible_passage_count=invisible_p,
        fluff_count=total_fluff,
        fact_count=total_facts,
    )
