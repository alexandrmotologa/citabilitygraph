"""Configuration, scoring weights, input bounds, and fluff lexicon."""

from __future__ import annotations

import os
from dataclasses import dataclass

MAX_CONTENT_CHARS = 30_000
MAX_FETCH_BYTES = 512 * 1024  # 512 KB
FETCH_TIMEOUT_SECONDS = 8.0
ALLOWED_CONTENT_TYPES = frozenset({"text/html", "text/markdown", "text/plain", "application/xhtml+xml"})
EMBEDDING_DIM = 384
QUERY_COUNT = 6

# Hybrid retrieval thresholds
DENSE_WEIGHT = 0.55
BM25_WEIGHT = 0.45
CITED_THRESHOLD = 0.45
PARTIAL_THRESHOLD = 0.28

# 5-dimension deterministic GEO Citability scoring weights (sum = 100)
WEIGHT_QUERY_COVERAGE = 30.0
WEIGHT_FACT_DENSITY = 25.0
WEIGHT_SELF_CONTAINMENT = 20.0
WEIGHT_FORMAT_CLARITY = 15.0
WEIGHT_SCHEMA_FRESHNESS = 10.0

FLUFF_PHRASES: tuple[str, ...] = (
    "best-in-class",
    "game-changing",
    "next-generation",
    "next-gen",
    "cutting-edge",
    "world-class",
    "state-of-the-art",
    "industry-leading",
    "market-leading",
    "revolutionary",
    "unparalleled",
    "unmatched",
    "seamless",
    "seamlessly",
    "effortless",
    "effortlessly",
    "synergy",
    "synergistic",
    "turnkey",
    "paradigm shift",
    "disruptive",
    "holistic",
    "supercharge",
    "skyrocket",
    "turbocharge",
    "innovative",
    "transformative",
    "robust solution",
    "empower",
    "empowering",
    "unlock",
    "unlocking",
    "magic",
    "effortless scale",
)

ORPHAN_OPENERS: tuple[str, ...] = (
    "as mentioned above",
    "as noted above",
    "as noted earlier",
    "as discussed earlier",
    "as seen above",
    "in addition to that",
    "likewise, it",
    "it ",
    "it's ",
    "this ",
    "these ",
    "those ",
    "they ",
    "them ",
    "that ",
    "there ",
)

RECOMMENDED_SCHEMA_TYPES: frozenset[str] = frozenset(
    {
        "Article",
        "BlogPosting",
        "TechArticle",
        "FAQPage",
        "SoftwareApplication",
        "WebApplication",
        "Product",
        "HowTo",
        "WebPage",
        "Organization",
    }
)

STOPWORDS: frozenset[str] = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "but", "by", "can", "do",
        "does", "for", "from", "get", "has", "have", "how", "i", "in", "into",
        "is", "it", "its", "may", "me", "more", "most", "my", "no", "not",
        "of", "on", "or", "our", "out", "over", "should", "so", "some", "such",
        "than", "that", "the", "their", "them", "then", "there", "these", "they",
        "this", "those", "to", "up", "us", "very", "was", "we", "were", "what",
        "when", "where", "which", "who", "why", "will", "with", "would", "you",
        "your",
    }
)


@dataclass(frozen=True)
class Settings:
    supabase_url: str
    supabase_anon_key: str
    db_path: str
    workspace_id: str
    rate_limit_per_min: int
    cors_origins: tuple[str, ...]
    openai_api_key: str
    openai_model: str

    @property
    def use_supabase(self) -> bool:
        return bool(self.supabase_url and self.supabase_anon_key)


def load_settings() -> Settings:
    raw_origins = os.getenv("CITABILITYGRAPH_CORS_ORIGINS", "http://localhost:3000")
    origins = tuple(item.strip().rstrip("/") for item in raw_origins.split(",") if item.strip())
    raw_limit = os.getenv("CITABILITYGRAPH_RATE_LIMIT_PER_MIN", "30")
    try:
        limit = max(1, min(int(raw_limit), 600))
    except ValueError:
        limit = 30
    default_db = "/tmp/citabilitygraph.db" if os.getenv("VERCEL") else "./citabilitygraph.db"
    return Settings(
        supabase_url=os.getenv("SUPABASE_URL", "").strip().rstrip("/"),
        supabase_anon_key=os.getenv("SUPABASE_ANON_KEY", "").strip(),
        db_path=os.getenv("CITABILITYGRAPH_DB_PATH", default_db).strip() or default_db,
        workspace_id=(os.getenv("CITABILITYGRAPH_WORKSPACE_ID", "default").strip() or "default")[:64],
        rate_limit_per_min=limit,
        cors_origins=origins or ("http://localhost:3000",),
        openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini",
    )
