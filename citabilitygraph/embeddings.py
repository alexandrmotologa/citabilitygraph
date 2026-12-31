"""Deterministic 384-dim feature-hashed embeddings and cosine similarity."""

from __future__ import annotations

import hashlib
import math
import re

from .config import EMBEDDING_DIM, STOPWORDS

_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9\-+.#]{1,}")


def tokenize(text: str, keep_stopwords: bool = False) -> list[str]:
    tokens = _TOKEN_RE.findall(text.lower())
    out: list[str] = []
    for tok in tokens:
        cleaned = tok.strip(".-")
        if len(cleaned) < 2:
            continue
        if not keep_stopwords and cleaned in STOPWORDS:
            continue
        # Lightweight deterministic suffix stemmer for retrieval alignment.
        if len(cleaned) > 5 and cleaned.endswith("ing"):
            cleaned = cleaned[:-3]
        elif len(cleaned) > 4 and cleaned.endswith("ies"):
            cleaned = cleaned[:-3] + "y"
        elif len(cleaned) > 4 and cleaned.endswith("ed"):
            cleaned = cleaned[:-2]
        elif len(cleaned) > 4 and cleaned.endswith("es") and not cleaned.endswith("sses"):
            cleaned = cleaned[:-2]
        elif len(cleaned) > 3 and cleaned.endswith("s") and not cleaned.endswith("ss"):
            cleaned = cleaned[:-1]
        out.append(cleaned)
    return out


def _feature_bucket(feature: str) -> tuple[int, float]:
    digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
    val = int.from_bytes(digest, "little")
    idx = val % EMBEDDING_DIM
    sign = 1.0 if ((val >> 32) & 1) == 0 else -1.0
    return idx, sign


def embed_text(text: str) -> list[float]:
    """Generate a deterministic L2-normalized 384-dim embedding vector."""
    vec = [0.0] * EMBEDDING_DIM
    tokens = tokenize(text)
    if not tokens:
        return vec

    # Unigrams (highest weight)
    for tok in tokens:
        idx, sign = _feature_bucket(f"u:{tok}")
        vec[idx] += sign * 1.6

    # Bigrams capture short technical/buyer phrases (e.g. "pricing tier", "soc 2")
    for i in range(len(tokens) - 1):
        idx, sign = _feature_bucket(f"b:{tokens[i]}_{tokens[i + 1]}")
        vec[idx] += sign * 1.1

    # Character 4-grams help bridge morphological variants and acronyms
    for tok in tokens:
        if len(tok) >= 4:
            padded = f"<{tok}>"
            for i in range(len(padded) - 3):
                idx, sign = _feature_bucket(f"c:{padded[i:i + 4]}")
                vec[idx] += sign * 0.25

    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0.0:
        inv = 1.0 / norm
        vec = [v * inv for v in vec]
    return vec


def cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    if dot <= 0.0:
        return 0.0
    return min(1.0, dot)
