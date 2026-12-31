"""Generate 6 realistic buyer/technical queries (deterministic + optional OpenAI)."""

from __future__ import annotations

import json
import logging
import re
from collections import Counter
from typing import Any

import httpx

from .config import QUERY_COUNT, Settings
from .embeddings import tokenize
from .parser import ParsedDocument

logger = logging.getLogger("citabilitygraph.queries")

_GENERIC_HEADINGS = frozenset(
    {"overview", "introduction", "intro", "summary", "conclusion", "about", "home", "welcome", "hero"}
)


def _clean_subject(title: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9\s\-&]", " ", title).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    words = cleaned.split()
    if len(words) > 6:
        return " ".join(words[:6])
    return cleaned or "this product"


def _top_topic_terms(doc: ParsedDocument, limit: int = 8) -> list[str]:
    counts: Counter[str] = Counter()
    for p in doc.passages:
        for tok in tokenize(f"{p.heading} {p.text}"):
            if len(tok) >= 3 and tok not in {"add", "real", "number", "page", "http", "https", "com"}:
                counts[tok] += 1
    return [term for term, _ in counts.most_common(limit)]


def _deterministic_queries(doc: ParsedDocument) -> list[dict[str, str]]:
    subject = _clean_subject(doc.title)
    headings = [
        p.heading.strip()
        for p in doc.passages
        if p.heading.strip()
        and p.heading.strip().lower() not in _GENERIC_HEADINGS
        and len(p.heading.strip()) >= 4
    ]
    unique_headings: list[str] = []
    seen_h: set[str] = set()
    for h in headings:
        key = h.lower()
        if key not in seen_h:
            seen_h.add(key)
            unique_headings.append(h)

    topics = _top_topic_terms(doc, limit=6)
    focus_term = topics[0] if topics else "workflows"
    second_term = topics[1] if len(topics) > 1 else "integration"

    raw_templates: list[tuple[str, str, str]] = []

    raw_templates.append(("definition", f"What is {subject} and who is it built for?", "buyer_intro"))
    raw_templates.append(("pricing", f"How much does {subject} cost and what pricing tiers exist?", "commercial"))
    raw_templates.append(("integration", f"How does {subject} integrate with existing {second_term} and APIs?", "technical"))
    raw_templates.append(("security", f"What security, compliance, or SLA guarantees does {subject} provide?", "risk_audit"))
    raw_templates.append(("comparison", f"How does {subject} compare to alternatives for {focus_term}?", "evaluation"))
    raw_templates.append(("proof", f"What measurable performance benchmarks or setup time does {subject} achieve?", "evidence"))

    # Anchor specific query phrasing to actual headings when available
    for idx, heading in enumerate(unique_headings[:3]):
        low = heading.lower()
        if any(k in low for k in ("price", "pricing", "plan", "cost", "tier")):
            raw_templates[1] = ("pricing", f"What does {heading.rstrip('?')} include and how is it priced?", "commercial")
        elif any(k in low for k in ("api", "sdk", "auth", "integrat", "install", "quick")):
            raw_templates[2] = ("integration", f"How do developers configure {heading.rstrip('?')}?", "technical")
        elif any(k in low for k in ("secur", "soc", "gdpr", "compliance", "sla", "trust")):
            raw_templates[3] = ("security", f"What controls are covered under {heading.rstrip('?')}?", "risk_audit")
        elif any(k in low for k in ("vs", "compar", "alternative", "benchmark")):
            raw_templates[4] = ("comparison", f"Key differences explained in {heading.rstrip('?')}?", "evaluation")
        elif idx == 0 and heading.lower() != subject.lower():
            raw_templates[0] = ("definition", f"What does {subject} explain about {heading.rstrip('?')}?", "buyer_intro")

    queries: list[dict[str, str]] = []
    for i, (intent, text, persona) in enumerate(raw_templates[:QUERY_COUNT]):
        queries.append(
            {
                "query_id": f"q{i + 1}",
                "intent": intent,
                "persona": persona,
                "text": text,
                "source": "deterministic",
            }
        )
    return queries


def _openai_queries(doc: ParsedDocument, settings: Settings) -> list[dict[str, str]] | None:
    if not settings.openai_api_key:
        return None
    excerpt = doc.clean_markdown[:3500]
    prompt = (
        "Generate exactly 6 realistic buyer or technical search queries an AI answer engine "
        "user would ask when deciding whether to cite or choose the page below. "
        "Return strict JSON: {\"queries\": [{\"intent\": \"definition|pricing|integration|security|comparison|proof\", "
        "\"persona\": \"buyer_intro|commercial|technical|risk_audit|evaluation|evidence\", \"text\": \"...\"}]}.\n\n"
        f"TITLE: {doc.title}\nCONTENT:\n{excerpt}"
    )
    try:
        with httpx.Client(timeout=12.0) as client:
            resp = client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                json={
                    "model": settings.openai_model,
                    "temperature": 0.2,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": "You produce concise JSON search query lists."},
                        {"role": "user", "content": prompt},
                    ],
                },
            )
            resp.raise_for_status()
            payload: dict[str, Any] = resp.json()
            content = payload["choices"][0]["message"]["content"]
            parsed = json.loads(content)
            items = parsed.get("queries", [])
            if not isinstance(items, list) or len(items) < QUERY_COUNT:
                return None
            out: list[dict[str, str]] = []
            for idx, item in enumerate(items[:QUERY_COUNT]):
                q_text = str(item.get("text", "")).strip()
                if len(q_text) < 8:
                    return None
                out.append(
                    {
                        "query_id": f"q{idx + 1}",
                        "intent": str(item.get("intent", "evaluation"))[:24],
                        "persona": str(item.get("persona", "buyer_intro"))[:24],
                        "text": q_text[:180],
                        "source": "openai",
                    }
                )
            return out
    except Exception as exc:
        logger.warning("openai_query_fallback", extra={"reason": exc.__class__.__name__})
        return None


def generate_buyer_queries(doc: ParsedDocument, settings: Settings | None = None) -> list[dict[str, str]]:
    """Return 6 simulated buyer/technical queries with deterministic fallback."""
    if settings and settings.openai_api_key:
        llm_queries = _openai_queries(doc, settings)
        if llm_queries:
            return llm_queries
    return _deterministic_queries(doc)
