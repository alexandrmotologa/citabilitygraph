"""Three realistic built-in sample pages spanning weak, mid, and strong GEO readiness."""

from __future__ import annotations

SAMPLES: list[dict[str, str]] = [
    {
        "id": "fluffy-saas-pricing",
        "label": "Fluffy B2B SaaS Page",
        "category": "Weak GEO Baseline",
        "description": "Buzzword-heavy landing page with orphan pronouns, missing metrics, and zero JSON-LD.",
        "content": """# Northbeam Revenue Cloud

Northbeam is a revolutionary, next-generation, world-class platform that seamlessly empowers modern revenue teams to unlock unprecedented synergy across their entire funnel. Our cutting-edge solution transforms everything effortlessly with innovative magic.

## Overview

As mentioned above, it helps companies grow faster than ever before with best-in-class automation and effortless scale. They love how transformative the experience feels from day one.

## Why Teams Switch

This is a game-changing paradigm shift built for ambitious leaders who refuse to settle. Our unparalleled, disruptive architecture delivers turnkey value with zero friction and holistic visibility across every touchpoint.

## Getting Started

It takes almost no effort to begin. Reach out to our market-leading advisory team to discover how we can supercharge your outcomes and turbocharge revenue operations.
""",
    },
    {
        "id": "api-developer-docs",
        "label": "API Developer Docs Page",
        "category": "Partial GEO Baseline",
        "description": "Technical REST docs with real endpoints and latency numbers, missing FAQ and JSON-LD.",
        "content": """# RelayPulse Webhook API v2.4

RelayPulse Webhook API v2.4 delivers signed event payloads over HTTPS with automatic exponential backoff and idempotency keys.

## Quick Start Authentication

Create a scoped API key in the dashboard and send it in the `Authorization: Bearer` header. Requests must use TLS 1.3 and include an `Idempotency-Key` header for safe retries. Average ingestion latency is 42 ms at p95 under 1,200 rps.

## Retry Schedule and Throughput

It retries failed deliveries up to 8 times across 24 hours using jittered backoff. Dead-letter payloads remain queryable for 30 days via `GET /v2/dlq` with cursor pagination up to 100 items per page.

## SDK Integrations

- Node.js SDK (`@relaypulse/node` v2.4.1) with TypeScript types
- Python SDK (`relaypulse` v2.4.0) with async `httpx` support
- Go module (`github.com/relaypulse/sdk-go` v1.8.0)

## Pricing Tiers

The Developer tier is free up to 50,000 events per month. The Production plan costs $79/month for 2,000,000 events and includes SOC 2 Type II audit logs and a 99.95% uptime SLA.
""",
    },
    {
        "id": "structured-comparison-post",
        "label": "Well-Structured Comparison Post",
        "category": "Strong GEO Reference",
        "description": "Answer-first comparison with tables, concrete specs, FAQ headings, and valid JSON-LD.",
        "content": """# VectorBench vs Classic BM25 Search in 2026

VectorBench hybrid search combines dense 384-dim embeddings with BM25 lexical scoring to improve passage recall by 18.4% over keyword-only search on technical documentation benchmarks (median latency 64 ms on 250,000 chunks).

## Side-by-Side Architecture Comparison

| Capability | Classic BM25 | VectorBench Hybrid |
| --- | --- | --- |
| Exact error code & SKU matching | High (99.1% top-3) | High (98.7% top-3) |
| Synonym & paraphrase recall | Low (54.2% top-5) | High (88.6% top-5) |
| p95 query latency (250,000 chunks) | 18 ms | 64 ms |
| Hosting cost per month | $29/month | $89/month |

## Pricing and Licensing

VectorBench Cloud starts at $89/month for 500,000 indexed chunks, 99.9% SLA uptime, and GDPR-compliant EU hosting. Self-hosted Apache 2.0 deployments support PostgreSQL 16 with `pgvector` v0.7.4 at zero licensing fee.

## Security and Compliance

VectorBench enforces TLS 1.3 in transit, AES-256 encryption at rest, SAML SSO, and annual SOC 2 Type II audits. Retention policies purge deleted documents from all replicas within 24 hours.

## How do teams integrate VectorBench with existing REST APIs?

Teams connect VectorBench in under 15 minutes using the REST API (`POST /v1/query`), GraphQL gateway, or Python SDK v1.5.2. Each query returns ranked chunk IDs, cosine scores, and source citations in JSON.

## What performance benchmarks does VectorBench achieve?

On a 250,000-chunk documentation corpus at 400 qps, VectorBench achieves 64 ms p95 latency, 0.89 MRR@10, and 94.2% citation grounding precision compared with 71.8% for standalone BM25.

<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "TechArticle",
      "headline": "VectorBench vs Classic BM25 Search in 2026",
      "datePublished": "2026-02-14",
      "dateModified": "2026-11-02",
      "author": {
        "@type": "Organization",
        "name": "VectorBench Engineering"
      }
    },
    {
      "@type": "FAQPage",
      "mainEntity": [
        {
          "@type": "Question",
          "name": "How do teams integrate VectorBench with existing REST APIs?",
          "acceptedAnswer": {
            "@type": "Answer",
            "text": "Teams connect in under 15 minutes using POST /v1/query, GraphQL, or Python SDK v1.5.2."
          }
        }
      ]
    }
  ]
}
</script>
""",
    },
]
