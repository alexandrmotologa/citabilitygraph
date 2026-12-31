"""Non-fabricating GEO passage rewriter and valid JSON-LD schema builder."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from typing import Any

from .config import FLUFF_PHRASES, ORPHAN_OPENERS
from .parser import ParsedDocument

PLACEHOLDER = "[ADD YOUR REAL NUMBER]"

_FLUFF_REPLACEMENTS: dict[str, str] = {
    "best-in-class": "measured",
    "game-changing": "measurable",
    "next-generation": "modern",
    "next-gen": "modern",
    "cutting-edge": "current",
    "world-class": "verified",
    "state-of-the-art": "tested",
    "industry-leading": "documented",
    "market-leading": "documented",
    "revolutionary": "focused",
    "unparalleled": "distinct",
    "unmatched": "distinct",
    "seamless": "direct",
    "seamlessly": "directly",
    "effortless": "guided",
    "effortlessly": "directly",
    "synergy": "integration",
    "synergistic": "integrated",
    "turnkey": "ready-to-configure",
    "paradigm shift": "workflow change",
    "disruptive": "new",
    "holistic": "complete",
    "supercharge": "speed up",
    "skyrocket": "increase",
    "turbocharge": "accelerate",
    "innovative": "practical",
    "transformative": "measurable",
    "robust solution": "system",
    "empower": "help",
    "empowering": "helping",
    "unlock": "access",
    "unlocking": "accessing",
    "magic": "automated logic",
    "effortless scale": "configurable scale",
}


def _strip_fluff_phrases(text: str) -> tuple[str, int]:
    removed = 0
    updated = text
    # Sort longest first to avoid partial shadowing (e.g. "next-generation" vs "next-gen")
    for phrase in sorted(FLUFF_PHRASES, key=len, reverse=True):
        pattern = re.compile(r"\b" + re.escape(phrase) + r"\b", re.IGNORECASE)
        replacement = _FLUFF_REPLACEMENTS.get(phrase, "specific")
        updated, count = pattern.subn(replacement, updated)
        removed += count
    return updated, removed


def _resolve_orphan_opener(heading: str, title: str, text: str) -> tuple[str, bool]:
    stripped = text.lstrip()
    low = stripped.lower()
    if heading.lower() in {"overview", "introduction", "untitled"} or heading.lower() == title.lower():
        subject = title
    elif title.lower() in heading.lower():
        subject = heading
    else:
        subject = f"{title} ({heading})"
    for opener in ORPHAN_OPENERS:
        if low.startswith(opener):
            remainder = stripped[len(opener):].lstrip(" ,:-")
            if remainder:
                # Re-attach cleanly with explicit noun subject
                if opener.strip() in {"it", "this", "that"}:
                    return f"{subject} {remainder}", True
                if opener.strip() in {"they", "these", "those"}:
                    return f"{subject} capabilities {remainder}", True
                if opener.strip() == "it's":
                    return f"{subject} is {remainder}", True
                return f"For {subject}, {remainder[0].lower() + remainder[1:] if len(remainder) > 1 else remainder}", True
    return text, False


def build_json_ld_block(
    doc: ParsedDocument,
    faq_pairs: list[tuple[str, str]],
) -> dict[str, Any]:
    """Generate a valid @graph JSON-LD block matching page headings and FAQ answers."""
    today_iso = datetime.now(UTC).strftime("%Y-%m-%d")
    date_value = doc.json_ld.date_value or today_iso
    author_name = doc.json_ld.author_value or "[ADD AUTHOR OR COMPANY NAME]"

    primary_type = "SoftwareApplication" if any(
        kw in doc.clean_markdown.lower() for kw in ("api", "pricing", "saas", "sdk", "platform", "plan", "tier")
    ) else "Article"

    primary_node: dict[str, Any] = {
        "@type": primary_type,
        "name" if primary_type == "SoftwareApplication" else "headline": doc.title,
        "dateModified": date_value,
        "datePublished": date_value,
        "publisher": {
            "@type": "Organization",
            "name": author_name,
        },
        "author": {
            "@type": "Organization",
            "name": author_name,
        },
    }
    if primary_type == "SoftwareApplication":
        primary_node["applicationCategory"] = "BusinessApplication"
        primary_node["offers"] = {
            "@type": "Offer",
            "price": PLACEHOLDER,
            "priceCurrency": "USD",
        }

    faq_node = {
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": question,
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": answer,
                },
            }
            for question, answer in faq_pairs
        ],
    }

    return {
        "@context": "https://schema.org",
        "@graph": [primary_node, faq_node],
    }


def rewrite_document(
    doc: ParsedDocument,
    queries: list[dict[str, str]],
    citation_matrix: list[dict[str, Any]],
) -> tuple[str, str, list[str]]:
    """Produce a non-fabricating GEO rewrite + JSON-LD snippet and human-readable changelog."""
    notes: list[str] = []
    rewritten_sections: list[str] = []
    total_fluff_removed = 0
    orphans_fixed = 0
    placeholders_added = 0

    status_by_passage: dict[str, str] = {}
    for p in doc.passages:
        status_by_passage[p.passage_id] = "invisible"
    for row in citation_matrix:
        if row.get("status") == "cited" and row.get("winning_passage_id"):
            status_by_passage[row["winning_passage_id"]] = "cited"
        elif row.get("status") == "partial" and row.get("winning_passage_id"):
            pid = row["winning_passage_id"]
            if status_by_passage.get(pid) != "cited":
                status_by_passage[pid] = "partial"

    seen_h1 = False
    for p in doc.passages:
        heading = p.heading
        level = p.heading_level
        if heading.lower() in {"overview", "introduction", "untitled"}:
            heading = f"{doc.title} Overview"

        if level == 1 and not seen_h1:
            seen_h1 = True
            header_line = f"# {heading}"
        else:
            header_line = f"{'#' * max(2, min(level, 4))} {heading}"

        body, removed = _strip_fluff_phrases(p.text)
        total_fluff_removed += removed

        body, fixed_orphan = _resolve_orphan_opener(heading, doc.title, body)
        if fixed_orphan:
            orphans_fixed += 1

        # Add structured non-fabricating prompt only when a passage lacks concrete evidence.
        if p.fact_count == 0 and status_by_passage.get(p.passage_id) != "cited":
            body = (
                f"{body}\n\n"
                f"- Verified scope for {heading}: {PLACEHOLDER} units/metrics.\n"
                f"- Target outcome or service level: {PLACEHOLDER}."
            )
            placeholders_added += 2

        rewritten_sections.append(f"{header_line}\n\n{body}")

    # Guarantee an executive summary table for answer-engine fact extraction.
    has_table = any(p.has_table for p in doc.passages)
    if not has_table:
        summary_rows = [
            f"## {doc.title} Quick Reference",
            "",
            "| Attribute | Verified Value |",
            "| --- | --- |",
            f"| Primary Use Case | Core workflow described in {doc.title} |",
            f"| Pricing / Starting Tier | {PLACEHOLDER} per month |",
            f"| Integration & API | {PLACEHOLDER} (document endpoints, SDKs, or webhook formats) |",
            f"| Security & Compliance | {PLACEHOLDER} (list audited certifications and encryption standard) |",
            f"| Setup Time / Service Level | {PLACEHOLDER} (onboarding duration and committed uptime) |",
        ]
        rewritten_sections.append("\n".join(summary_rows))
        placeholders_added += 5
        notes.append("Added structured Quick Reference table with bracketed placeholders for missing metrics.")

    # Add crisp FAQ answers strictly for any missed (partial or invisible) simulated queries
    # without inventing fake numbers.
    faq_pairs: list[tuple[str, str]] = []
    uncovered = [row for row in citation_matrix if row.get("status") != "cited"]
    target_queries = uncovered if uncovered else citation_matrix[:3]

    faq_lines = [f"## Frequently Asked Questions About {doc.title}", ""]
    for row in target_queries:
        q_text = row["text"]
        intent = row.get("intent", "evaluation")
        if intent == "pricing":
            ans = (
                f"{doc.title} pricing starts at {PLACEHOLDER} per month with tier limits of {PLACEHOLDER}. "
                "Replace these placeholders with verified plan rates before publishing."
            )
        elif intent == "security":
            ans = (
                f"{doc.title} documents security and compliance controls including {PLACEHOLDER} "
                "(specify encryption, audit certifications, and uptime commitment)."
            )
        elif intent == "integration":
            ans = (
                f"{doc.title} integrates via {PLACEHOLDER} (list exact APIs, webhooks, SDK versions, and setup steps)."
            )
        elif intent == "comparison":
            ans = (
                f"Compared to alternatives, {doc.title} differentiates on {PLACEHOLDER} "
                "(add factual benchmark scope, latency, or supported workflows)."
            )
        elif intent == "proof":
            ans = (
                f"{doc.title} reports verified benchmark results of {PLACEHOLDER} under documented test conditions "
                "(replace with measured latency, throughput, or onboarding time)."
            )
        else:
            ans = (
                f"{doc.title} addresses {q_text.rstrip('?').lower()} for teams needing {PLACEHOLDER} "
                "(state the primary buyer role and core measurable workflow)."
            )
        faq_pairs.append((q_text, ans))
        faq_lines.append(f"### {q_text}")
        faq_lines.append("")
        faq_lines.append(ans)
        faq_lines.append("")
        placeholders_added += 1

    rewritten_sections.append("\n".join(faq_lines).strip())

    if total_fluff_removed > 0:
        notes.append(f"Replaced {total_fluff_removed} vague marketing buzzword(s) with neutral factual wording.")
    if orphans_fixed > 0:
        notes.append(f"Rewrote {orphans_fixed} orphan pronoun opener(s) with explicit topic context.")
    notes.append(
        f"Added {len(faq_pairs)} answer-first FAQ block(s) targeting uncovered simulated buyer queries."
    )
    notes.append(
        f"Inserted {placeholders_added} explicit {PLACEHOLDER} placeholder(s); zero customer stats were fabricated."
    )

    json_ld_obj = build_json_ld_block(doc, faq_pairs)
    json_ld_pretty = json.dumps(json_ld_obj, indent=2)
    notes.append("Generated valid schema.org JSON-LD (@graph with Article/SoftwareApplication + FAQPage).")

    rewritten_body = "\n\n".join(rewritten_sections).strip()
    rewritten_with_schema = (
        f"{rewritten_body}\n\n"
        f"<script type=\"application/ld+json\">\n{json_ld_pretty}\n</script>"
    )
    return rewritten_with_schema, json_ld_pretty, notes
