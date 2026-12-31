"""LangGraph GEO Citability pipeline: parse -> queries -> simulate -> rewrite -> rescore."""

from __future__ import annotations

from typing import Any, TypedDict

from .config import Settings
from .parser import ParsedDocument, parse_document
from .queries import generate_buyer_queries
from .rewriter import rewrite_document
from .scorer import SimulationResult, simulate_and_score

try:
    from langgraph.graph import END, START, StateGraph

    _HAS_LANGGRAPH = True
except ImportError:  # pragma: no cover - optional fallback for lean environments
    END = "__end__"
    START = "__start__"
    StateGraph = None
    _HAS_LANGGRAPH = False


class AuditState(TypedDict, total=False):
    raw_content: str
    source_label: str
    source_mode: str
    source_url: str | None
    parsed_doc: ParsedDocument
    queries: list[dict[str, str]]
    before_result: SimulationResult
    rewritten_markdown: str
    generated_jsonld: str
    rewrite_notes: list[str]
    after_doc: ParsedDocument
    after_result: SimulationResult
    engine_mode: str


def _make_nodes(settings: Settings | None):
    def parse_passages(state: AuditState) -> AuditState:
        doc = parse_document(state["raw_content"], label_hint=state.get("source_label", ""))
        return {"parsed_doc": doc}

    def generate_queries(state: AuditState) -> AuditState:
        queries = generate_buyer_queries(state["parsed_doc"], settings=settings)
        return {"queries": queries}

    def simulate_retrieval(state: AuditState) -> AuditState:
        result = simulate_and_score(state["parsed_doc"], state["queries"])
        return {"before_result": result}

    def rewrite_and_rescore(state: AuditState) -> AuditState:
        doc = state["parsed_doc"]
        queries = state["queries"]
        before = state["before_result"]

        rewritten_md, jsonld_pretty, notes = rewrite_document(doc, queries, before.citation_matrix)
        # Re-parse and re-run the EXACT same retrieval + scoring pipeline on the rewritten page.
        after_doc = parse_document(rewritten_md, label_hint=doc.title)
        after_result = simulate_and_score(after_doc, queries)
        return {
            "rewritten_markdown": rewritten_md,
            "generated_jsonld": jsonld_pretty,
            "rewrite_notes": notes,
            "after_doc": after_doc,
            "after_result": after_result,
        }

    return parse_passages, generate_queries, simulate_retrieval, rewrite_and_rescore


def run_geo_audit_graph(
    raw_content: str,
    source_label: str = "",
    source_mode: str = "paste",
    source_url: str | None = None,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Execute the full GEO audit graph and return a JSON-serializable audit record."""
    parse_passages, generate_queries, simulate_retrieval, rewrite_and_rescore = _make_nodes(settings)
    initial_state: AuditState = {
        "raw_content": raw_content,
        "source_label": source_label,
        "source_mode": source_mode,
        "source_url": source_url,
    }

    if _HAS_LANGGRAPH and StateGraph is not None:
        graph = StateGraph(AuditState)
        graph.add_node("parse_passages", parse_passages)
        graph.add_node("generate_queries", generate_queries)
        graph.add_node("simulate_retrieval", simulate_retrieval)
        graph.add_node("rewrite_and_rescore", rewrite_and_rescore)
        graph.add_edge(START, "parse_passages")
        graph.add_edge("parse_passages", "generate_queries")
        graph.add_edge("generate_queries", "simulate_retrieval")
        graph.add_edge("simulate_retrieval", "rewrite_and_rescore")
        graph.add_edge("rewrite_and_rescore", END)
        compiled = graph.compile()
        final_state = compiled.invoke(initial_state)
        engine_mode = "langgraph"
    else:  # pragma: no cover
        state = dict(initial_state)
        state.update(parse_passages(state))
        state.update(generate_queries(state))
        state.update(simulate_retrieval(state))
        state.update(rewrite_and_rescore(state))
        final_state = state
        engine_mode = "sequential"

    parsed_doc: ParsedDocument = final_state["parsed_doc"]
    before: SimulationResult = final_state["before_result"]
    after: SimulationResult = final_state["after_result"]
    after_doc: ParsedDocument = final_state["after_doc"]

    # Clean markdown (without embedded raw <script> block) for UI diff comparison
    rewritten_display = final_state["rewritten_markdown"]
    script_idx = rewritten_display.lower().find('<script type="application/ld+json">')
    rewritten_markdown_clean = rewritten_display[:script_idx].strip() if script_idx >= 0 else rewritten_display

    label = source_label.strip() or parsed_doc.title

    return {
        "source_label": label[:240],
        "source_mode": source_mode,
        "source_url": source_url,
        "input_format": parsed_doc.input_format,
        "document_title": parsed_doc.title,
        "engine_mode": engine_mode,
        "total_words_before": parsed_doc.total_words,
        "total_words_after": after_doc.total_words,
        "original_score": before.overall_score,
        "rewritten_score": after.overall_score,
        "score_delta": round(after.overall_score - before.overall_score, 1),
        "coverage_before": before.coverage_pct,
        "coverage_after": after.coverage_pct,
        "cited_queries_before": before.cited_queries,
        "cited_queries_after": after.cited_queries,
        "total_queries": before.total_queries,
        "subscores_before": before.subscores,
        "subscores_after": after.subscores,
        "passages": before.passages,
        "passages_after": after.passages,
        "queries": final_state["queries"],
        "citation_matrix": before.citation_matrix,
        "citation_matrix_after": after.citation_matrix,
        "json_ld_findings": parsed_doc.json_ld.to_dict(),
        "json_ld_findings_after": after_doc.json_ld.to_dict(),
        "original_markdown": parsed_doc.clean_markdown,
        "rewritten_markdown": rewritten_markdown_clean,
        "generated_jsonld": final_state["generated_jsonld"],
        "rewrite_notes": final_state["rewrite_notes"],
        "fluff_count_before": before.fluff_count,
        "fluff_count_after": after.fluff_count,
        "fact_count_before": before.fact_count,
        "fact_count_after": after.fact_count,
        "cited_passage_count": before.cited_passage_count,
        "partial_passage_count": before.partial_passage_count,
        "invisible_passage_count": before.invisible_passage_count,
    }
