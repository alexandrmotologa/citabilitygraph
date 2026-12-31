"""Safe HTML/Markdown passage parser and JSON-LD schema extractor."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Any

from .config import FLUFF_PHRASES, MAX_CONTENT_CHARS, ORPHAN_OPENERS, RECOMMENDED_SCHEMA_TYPES

_HEADING_MD_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_TABLE_ROW_RE = re.compile(r"^\|.+\|\s*$")
_BULLET_RE = re.compile(r"^\s*(?:[-*+]|\d+\.)\s+")
_HTML_TAG_HINT_RE = re.compile(r"<(?:html|head|body|article|main|section|div|p|h[1-6]|script|meta|table|ul|ol)\b", re.IGNORECASE)
_META_DATE_RE = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")
_AUTHOR_BYLINE_RE = re.compile(r"\b(?:by|author)\s*[:\-]?\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2})\b")
_FACT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\$\s?\d[\d,]*(?:\.\d+)?(?:\s?(?:k|m|b|mo|month|yr|year|seat|user))?", re.IGNORECASE),
    re.compile(r"\b\d+(?:\.\d+)?\s?%"),
    re.compile(r"\b\d+(?:\.\d+)?\s?(?:ms|sec|secs|second|seconds|min|mins|minute|minutes|hr|hrs|hour|hours|day|days|week|weeks|month|months|year|years|x|kb|mb|gb|tb|rps|qps|tokens?)\b", re.IGNORECASE),
    re.compile(r"\bv?\d+\.\d+(?:\.\d+)?\b"),
    re.compile(r"\b(?:SOC\s?2|ISO\s?27001|HIPAA|GDPR|PCI[- ]DSS|WCAG\s?\d(?:\.\d)?|SLA|REST|GraphQL|gRPC|JSON-LD|PostgreSQL|pgvector|Redis|OAuth\s?2(?:\.0)?|SAML|TLS\s?1\.\d|HTTP/\d(?:\.\d)?)\b", re.IGNORECASE),
    re.compile(r"\b\d{1,3}(?:,\d{3})+\b"),
    re.compile(r"\b\d+\s+(?:integrations|endpoints|regions|languages|tables|nodes|queries|seats|users|customers|plans|tiers|steps|checks|metrics|dimensions)\b", re.IGNORECASE),
)
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


@dataclass
class Passage:
    passage_id: str
    index: int
    heading: str
    heading_level: int
    text: str
    word_count: int
    fact_count: int
    fact_matches: list[str] = field(default_factory=list)
    fluff_matches: list[str] = field(default_factory=list)
    has_orphan_opener: bool = False
    orphan_trigger: str | None = None
    has_table: bool = False
    has_bullets: bool = False
    is_faq: bool = False
    first_sentence_words: int = 0
    citation_status: str = "invisible"
    cited_by_queries: list[str] = field(default_factory=list)
    partial_by_queries: list[str] = field(default_factory=list)
    max_hybrid_score: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "passage_id": self.passage_id,
            "index": self.index,
            "heading": self.heading,
            "heading_level": self.heading_level,
            "text": self.text,
            "word_count": self.word_count,
            "fact_count": self.fact_count,
            "fact_matches": self.fact_matches,
            "fluff_matches": self.fluff_matches,
            "has_orphan_opener": self.has_orphan_opener,
            "orphan_trigger": self.orphan_trigger,
            "has_table": self.has_table,
            "has_bullets": self.has_bullets,
            "is_faq": self.is_faq,
            "first_sentence_words": self.first_sentence_words,
            "citation_status": self.citation_status,
            "cited_by_queries": self.cited_by_queries,
            "partial_by_queries": self.partial_by_queries,
            "max_hybrid_score": round(self.max_hybrid_score, 4),
        }


@dataclass
class JsonLdFindings:
    blocks_found: int = 0
    valid_blocks: int = 0
    invalid_blocks: int = 0
    detected_types: list[str] = field(default_factory=list)
    recommended_types_present: list[str] = field(default_factory=list)
    has_date_modified: bool = False
    has_date_published: bool = False
    date_value: str | None = None
    has_author_or_publisher: bool = False
    author_value: str | None = None
    errors: list[str] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)
    raw_blocks: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "blocks_found": self.blocks_found,
            "valid_blocks": self.valid_blocks,
            "invalid_blocks": self.invalid_blocks,
            "detected_types": self.detected_types,
            "recommended_types_present": self.recommended_types_present,
            "has_date_modified": self.has_date_modified,
            "has_date_published": self.has_date_published,
            "date_value": self.date_value,
            "has_author_or_publisher": self.has_author_or_publisher,
            "author_value": self.author_value,
            "errors": self.errors,
            "recommendations": self.recommendations,
        }


@dataclass
class ParsedDocument:
    title: str
    input_format: str
    clean_markdown: str
    passages: list[Passage]
    json_ld: JsonLdFindings
    total_words: int
    raw_has_author_hint: bool = False
    raw_has_date_hint: bool = False


class _SafeHTMLToMarkdown(HTMLParser):
    """Stdlib HTMLParser converting untrusted HTML into safe Markdown + JSON-LD strings."""

    _SKIP_TAGS = frozenset({"script", "style", "noscript", "svg", "iframe", "object", "embed"})
    _BLOCK_TAGS = frozenset({"p", "div", "section", "article", "main", "header", "footer", "blockquote", "pre", "br", "hr"})

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.lines: list[str] = []
        self._buf: list[str] = []
        self.json_ld_scripts: list[str] = []
        self._in_json_ld = False
        self._json_ld_buf: list[str] = []
        self._skip_depth = 0
        self._in_heading: int | None = None
        self._in_title = False
        self.title: str = ""
        self._in_li = False
        self._in_table_cell = False
        self._table_row: list[str] = []
        self.meta_dates: list[str] = []
        self.meta_authors: list[str] = []

    def _flush_buf(self, prefix: str = "") -> None:
        text = re.sub(r"\s+", " ", "".join(self._buf)).strip()
        self._buf.clear()
        if text:
            self.lines.append(f"{prefix}{text}")

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}

        if tag == "meta":
            name = (attr_map.get("name") or attr_map.get("property") or "").lower()
            content = attr_map.get("content", "").strip()
            if content:
                if "date" in name or "modified" in name or "published" in name:
                    self.meta_dates.append(content)
                elif "author" in name:
                    self.meta_authors.append(content)
            return

        if tag == "script":
            script_type = attr_map.get("type", "").lower().strip()
            if script_type == "application/ld+json":
                self._in_json_ld = True
                self._json_ld_buf.clear()
            else:
                self._skip_depth += 1
            return

        if self._skip_depth > 0:
            if tag in self._SKIP_TAGS:
                self._skip_depth += 1
            return

        if tag in self._SKIP_TAGS:
            self._skip_depth += 1
            return

        if tag == "title":
            self._in_title = True
            return

        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self._flush_buf()
            self._in_heading = int(tag[1])
            return

        if tag == "li":
            self._flush_buf()
            self._in_li = True
            return

        if tag == "tr":
            self._flush_buf()
            self._table_row.clear()
            return

        if tag in {"td", "th"}:
            self._buf.clear()
            self._in_table_cell = True
            return

        if tag in self._BLOCK_TAGS:
            self._flush_buf()

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "script":
            if self._in_json_ld:
                self.json_ld_scripts.append("".join(self._json_ld_buf).strip())
                self._json_ld_buf.clear()
                self._in_json_ld = False
            elif self._skip_depth > 0:
                self._skip_depth -= 1
            return

        if self._skip_depth > 0:
            if tag in self._SKIP_TAGS:
                self._skip_depth -= 1
            return

        if tag == "title":
            self._in_title = False
            return

        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"} and self._in_heading is not None:
            level = self._in_heading
            self._in_heading = None
            text = re.sub(r"\s+", " ", "".join(self._buf)).strip()
            self._buf.clear()
            if text:
                if level == 1 and not self.title:
                    self.title = text
                self.lines.append(f"{'#' * level} {text}")
            return

        if tag == "li" and self._in_li:
            self._in_li = False
            self._flush_buf(prefix="- ")
            return

        if tag in {"td", "th"} and self._in_table_cell:
            self._in_table_cell = False
            cell = re.sub(r"\s+", " ", "".join(self._buf)).strip().replace("|", "/")
            self._buf.clear()
            self._table_row.append(cell)
            return

        if tag == "tr" and self._table_row:
            self.lines.append("| " + " | ".join(self._table_row) + " |")
            self._table_row.clear()
            return

        if tag in self._BLOCK_TAGS:
            self._flush_buf()

    def handle_data(self, data: str) -> None:
        if self._in_json_ld:
            self._json_ld_buf.append(data)
            return
        if self._skip_depth > 0:
            return
        if self._in_title:
            self.title = (self.title + " " + data).strip()
            return
        self._buf.append(data)

    def get_markdown(self) -> str:
        self._flush_buf()
        return "\n\n".join(line for line in self.lines if line.strip())


def _extract_inline_jsonld_from_markdown(text: str) -> tuple[str, list[str]]:
    """Allow users pasting Markdown with embedded <script type='application/ld+json'> blocks."""
    pattern = re.compile(
        r"<script[^>]*type=[\"']application/ld\+json[\"'][^>]*>(.*?)</script>",
        re.IGNORECASE | re.DOTALL,
    )
    scripts = [m.group(1).strip() for m in pattern.finditer(text) if m.group(1).strip()]
    cleaned = pattern.sub("", text).strip()
    return cleaned, scripts


def _inspect_json_ld_node(node: Any, findings: JsonLdFindings) -> None:
    if isinstance(node, list):
        for item in node:
            _inspect_json_ld_node(item, findings)
        return
    if not isinstance(node, dict):
        return

    raw_type = node.get("@type")
    if isinstance(raw_type, str):
        types = [raw_type]
    elif isinstance(raw_type, list):
        types = [t for t in raw_type if isinstance(t, str)]
    else:
        types = []

    for schema_type in types:
        if schema_type not in findings.detected_types:
            findings.detected_types.append(schema_type)
        if schema_type in RECOMMENDED_SCHEMA_TYPES and schema_type not in findings.recommended_types_present:
            findings.recommended_types_present.append(schema_type)

    if node.get("dateModified"):
        findings.has_date_modified = True
        findings.date_value = str(node["dateModified"])[:32]
    if node.get("datePublished"):
        findings.has_date_published = True
        if not findings.date_value:
            findings.date_value = str(node["datePublished"])[:32]

    author = node.get("author") or node.get("publisher")
    if author:
        findings.has_author_or_publisher = True
        if isinstance(author, dict):
            name = author.get("name")
            if name and not findings.author_value:
                findings.author_value = str(name)[:80]
        elif isinstance(author, str) and not findings.author_value:
            findings.author_value = author[:80]

    graph = node.get("@graph")
    if isinstance(graph, list):
        for item in graph:
            _inspect_json_ld_node(item, findings)


def analyze_json_ld(scripts: list[str], meta_dates: list[str], meta_authors: list[str], clean_text: str) -> JsonLdFindings:
    findings = JsonLdFindings(blocks_found=len(scripts))

    for idx, raw in enumerate(scripts):
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as exc:
            findings.invalid_blocks += 1
            findings.errors.append(f"JSON-LD block {idx + 1} failed to parse: {exc.msg}")
            continue
        if not isinstance(parsed, (dict, list)):
            findings.invalid_blocks += 1
            findings.errors.append(f"JSON-LD block {idx + 1} must be a JSON object or array.")
            continue
        findings.valid_blocks += 1
        if isinstance(parsed, dict):
            findings.raw_blocks.append(parsed)
        _inspect_json_ld_node(parsed, findings)

    if not findings.date_value and meta_dates:
        findings.date_value = meta_dates[0][:32]
    if not findings.author_value and meta_authors:
        findings.author_value = meta_authors[0][:80]

    # Recommendations based on real gaps
    if findings.blocks_found == 0:
        findings.recommendations.append(
            "Add a <script type=\"application/ld+json\"> block declaring FAQPage and Article or SoftwareApplication."
        )
    elif findings.invalid_blocks > 0:
        findings.recommendations.append("Fix invalid JSON syntax in embedded JSON-LD script blocks.")

    if not findings.recommended_types_present:
        findings.recommendations.append(
            "Include at least one AI-preferred @type: Article, FAQPage, SoftwareApplication, or HowTo."
        )
    if not (findings.has_date_modified or findings.has_date_published):
        date_hint = _META_DATE_RE.search(clean_text)
        msg = "Add dateModified (ISO-8601) inside JSON-LD to signal content freshness."
        if date_hint:
            msg = f"Promote visible date ({date_hint.group(1)}) into JSON-LD dateModified."
        findings.recommendations.append(msg)
    if not findings.has_author_or_publisher:
        findings.recommendations.append("Add author or publisher entity attribution (name + url) in JSON-LD.")

    return findings


def detect_fluff(text: str) -> list[str]:
    low = text.lower()
    found: list[str] = []
    for phrase in FLUFF_PHRASES:
        pattern = r"\b" + re.escape(phrase) + r"\b"
        if re.search(pattern, low):
            found.append(phrase)
    return found


def detect_facts(text: str) -> list[str]:
    seen: list[str] = []
    for pat in _FACT_PATTERNS:
        for match in pat.finditer(text):
            token = match.group(0).strip()
            if token and token.lower() not in {s.lower() for s in seen}:
                seen.append(token)
    return seen


def detect_orphan_opener(text: str) -> str | None:
    stripped = text.lstrip(" -*+0123456789.").strip()
    low = stripped.lower()
    for opener in ORPHAN_OPENERS:
        if low.startswith(opener):
            return opener.strip()
    return None


def _build_passage(index: int, heading: str, heading_level: int, lines: list[str]) -> Passage | None:
    body = "\n".join(line.rstrip() for line in lines).strip()
    if not body:
        return None
    words = re.findall(r"[A-Za-z0-9][A-Za-z0-9$%./'-]*", body)
    word_count = len(words)
    if word_count == 0:
        return None

    fact_matches = detect_facts(body)
    fluff_matches = detect_fluff(body)
    orphan_trigger = detect_orphan_opener(body)
    has_table = sum(1 for line in lines if _TABLE_ROW_RE.match(line.strip())) >= 2
    has_bullets = sum(1 for line in lines if _BULLET_RE.match(line)) >= 2
    is_faq = heading.strip().endswith("?") or bool(re.match(r"^(?:faq|frequently asked|q:|how |what |why |when |does |can )", heading.strip(), re.IGNORECASE))

    first_sentence = _SENTENCE_SPLIT_RE.split(body.replace("\n", " "), maxsplit=1)[0]
    first_sentence_words = len(re.findall(r"[A-Za-z0-9]+", first_sentence))

    return Passage(
        passage_id=f"p{index + 1}",
        index=index,
        heading=heading.strip() or "Overview",
        heading_level=heading_level,
        text=body,
        word_count=word_count,
        fact_count=len(fact_matches),
        fact_matches=fact_matches[:12],
        fluff_matches=fluff_matches[:12],
        has_orphan_opener=orphan_trigger is not None,
        orphan_trigger=orphan_trigger,
        has_table=has_table,
        has_bullets=has_bullets,
        is_faq=is_faq,
        first_sentence_words=first_sentence_words,
    )


def chunk_markdown_passages(markdown_text: str) -> tuple[str, list[Passage]]:
    """Split Markdown content into heading-scoped standalone passages."""
    title = ""
    current_heading = "Overview"
    current_level = 1
    current_lines: list[str] = []
    passages: list[Passage] = []

    def flush() -> None:
        nonlocal current_lines
        if not current_lines:
            return
        # If a section is very long, split by blank-line blocks when each chunk is substantial.
        blocks: list[list[str]] = []
        buf: list[str] = []
        for line in current_lines:
            if not line.strip():
                if buf:
                    blocks.append(buf)
                    buf = []
            else:
                buf.append(line)
        if buf:
            blocks.append(buf)

        merged_blocks: list[list[str]] = []
        acc: list[str] = []
        acc_words = 0
        for blk in blocks:
            blk_words = len(" ".join(blk).split())
            if acc and (acc_words + blk_words > 140):
                merged_blocks.append(acc)
                acc = list(blk)
                acc_words = blk_words
            else:
                if acc:
                    acc.append("")
                acc.extend(blk)
                acc_words += blk_words
        if acc:
            merged_blocks.append(acc)

        for mb in merged_blocks:
            passage = _build_passage(len(passages), current_heading, current_level, mb)
            if passage is not None:
                passages.append(passage)
        current_lines = []

    for raw_line in markdown_text.splitlines():
        line = raw_line.rstrip()
        match = _HEADING_MD_RE.match(line.strip())
        if match:
            level = len(match.group(1))
            text = match.group(2).strip()
            if level == 1 and not title:
                title = text
            flush()
            current_heading = text
            current_level = level
        else:
            current_lines.append(line)
    flush()

    if not passages and markdown_text.strip():
        fallback = _build_passage(0, title or "Overview", 1, markdown_text.splitlines())
        if fallback:
            passages.append(fallback)

    if not title:
        if passages:
            title = passages[0].heading
        else:
            title = "Untitled Page"

    return title, passages


def parse_document(raw_content: str, label_hint: str = "") -> ParsedDocument:
    """Safely parse pasted HTML or Markdown (capped at MAX_CONTENT_CHARS)."""
    trimmed = raw_content[:MAX_CONTENT_CHARS].strip()
    without_jsonld, inline_scripts = _extract_inline_jsonld_from_markdown(trimmed)
    is_html = bool(_HTML_TAG_HINT_RE.search(without_jsonld))

    if is_html:
        parser = _SafeHTMLToMarkdown()
        parser.feed(trimmed)
        parser.close()
        clean_md = parser.get_markdown()
        scripts = parser.json_ld_scripts
        meta_dates = parser.meta_dates
        meta_authors = parser.meta_authors
        html_title = parser.title.strip()
        input_format = "html"
    else:
        clean_md = without_jsonld
        scripts = inline_scripts
        meta_dates = []
        meta_authors = []
        html_title = ""
        input_format = "markdown"

    title, passages = chunk_markdown_passages(clean_md)
    if html_title and title in {"Overview", "Untitled Page"}:
        title = html_title
    elif label_hint and title in {"Overview", "Untitled Page"}:
        title = label_hint.strip()

    json_ld = analyze_json_ld(scripts, meta_dates, meta_authors, clean_md)
    total_words = sum(p.word_count for p in passages)
    raw_has_author_hint = bool(meta_authors or _AUTHOR_BYLINE_RE.search(clean_md))
    raw_has_date_hint = bool(meta_dates or _META_DATE_RE.search(clean_md))

    return ParsedDocument(
        title=title[:140],
        input_format=input_format,
        clean_markdown=clean_md,
        passages=passages,
        json_ld=json_ld,
        total_words=total_words,
        raw_has_author_hint=raw_has_author_hint,
        raw_has_date_hint=raw_has_date_hint,
    )
