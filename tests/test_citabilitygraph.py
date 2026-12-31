"""Automated test suite for citabilitygraph GEO audit engine and REST API."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from citabilitygraph.fetcher import FetchSecurityError, validate_public_https_url
from citabilitygraph.graph import run_geo_audit_graph
from citabilitygraph.parser import parse_document
from citabilitygraph.rewriter import PLACEHOLDER
from citabilitygraph.seed import SAMPLES


def test_html_parser_strips_scripts_and_extracts_jsonld() -> None:
    html = """
    <!doctype html>
    <html>
      <head>
        <title>EdgeDB Test Page</title>
        <script>window.alert('xss')</script>
        <script type="application/ld+json">
          {
            "@context": "https://schema.org",
            "@type": "Article",
            "headline": "EdgeDB Latency Benchmark",
            "dateModified": "2026-10-01",
            "author": {"@type": "Organization", "name": "EdgeDB Labs"}
          }
        </script>
      </head>
      <body>
        <h1>EdgeDB Latency Benchmark</h1>
        <p>EdgeDB delivers 14 ms p95 read latency across 50,000 requests per second with PostgreSQL 16 compatibility.</p>
        <h2>How does authentication work?</h2>
        <ul>
          <li>OAuth 2.0 scoped tokens</li>
          <li>TLS 1.3 transport encryption</li>
        </ul>
        <table>
          <tr><th>Plan</th><th>Cost</th></tr>
          <tr><td>Team</td><td>$49/month</td></tr>
        </table>
      </body>
    </html>
    """
    doc = parse_document(html)
    assert doc.input_format == "html"
    assert "alert(" not in doc.clean_markdown
    assert doc.json_ld.valid_blocks == 1
    assert doc.json_ld.invalid_blocks == 0
    assert "Article" in doc.json_ld.recommended_types_present
    assert doc.json_ld.has_date_modified is True
    assert doc.json_ld.has_author_or_publisher is True
    assert any(p.has_table for p in doc.passages)
    assert any(p.has_bullets for p in doc.passages)
    assert any(p.is_faq for p in doc.passages)


def test_invalid_jsonld_is_reported() -> None:
    md = """
    # Sample Tool

    Sample Tool processes 120 requests per second.

    <script type="application/ld+json">{ invalid json </script>
    """
    doc = parse_document(md)
    assert doc.json_ld.blocks_found == 1
    assert doc.json_ld.valid_blocks == 0
    assert doc.json_ld.invalid_blocks == 1
    assert doc.json_ld.errors


@pytest.mark.parametrize(
    "bad_url",
    [
        "",
        "http://example.com",
        "ftp://example.com/file",
        "https://user:pass@example.com",
        "https://localhost/secret",
        "https://127.0.0.1/admin",
        "https://169.254.169.254/latest/meta-data/",
        "https://10.0.0.5/internal",
        "https://192.168.1.10/",
        "https://metadata.google.internal/",
        "https://service.local/",
    ],
)
def test_anti_ssrf_blocks_unsafe_urls(bad_url: str) -> None:
    with pytest.raises(FetchSecurityError):
        validate_public_https_url(bad_url)


def test_sample_scoring_order_and_honest_rewrite_delta() -> None:
    by_id = {s["id"]: s for s in SAMPLES}
    fluffy = run_geo_audit_graph(by_id["fluffy-saas-pricing"]["content"], source_label="fluffy", source_mode="sample")
    docs = run_geo_audit_graph(by_id["api-developer-docs"]["content"], source_label="docs", source_mode="sample")
    strong = run_geo_audit_graph(by_id["structured-comparison-post"]["content"], source_label="strong", source_mode="sample")

    assert fluffy["original_score"] < docs["original_score"] < strong["original_score"]
    assert fluffy["fluff_count_before"] > 5
    assert fluffy["fluff_count_after"] < fluffy["fluff_count_before"]

    # Non-fabricating rewrite must use explicit placeholder and generate valid JSON-LD.
    assert PLACEHOLDER in fluffy["rewritten_markdown"]
    parsed_jsonld = json.loads(fluffy["generated_jsonld"])
    assert parsed_jsonld["@context"] == "https://schema.org"
    assert "@graph" in parsed_jsonld
    assert len(fluffy["queries"]) == 6
    assert len(fluffy["citation_matrix"]) == 6
    assert fluffy["rewritten_score"] > fluffy["original_score"]
    assert fluffy["score_delta"] == round(fluffy["rewritten_score"] - fluffy["original_score"], 1)


def test_rewriter_does_not_fabricate_standards_or_facts() -> None:
    raw = """# Acme Sync

    Acme Sync is a revolutionary, seamless, world-class platform.

    ## Overview

    As mentioned above, it helps teams move faster.
    """
    result = run_geo_audit_graph(raw, source_label="Acme Sync")
    assert PLACEHOLDER in result["rewritten_markdown"]
    # Placeholder table must not sneak in fake certifications like SOC 2 Type II or fake uptime numbers.
    assert "SOC 2 Type II" not in result["rewritten_markdown"]
    assert "99.9%" not in result["rewritten_markdown"]
    assert result["fact_count_after"] == 0


def test_api_end_to_end_sqlite_lifecycle() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        db_file = str(Path(tmpdir) / "test.db")
        os.environ["CITABILITYGRAPH_DB_PATH"] = db_file
        os.environ["SUPABASE_URL"] = ""
        os.environ["SUPABASE_ANON_KEY"] = ""

        # Reload server module against isolated SQLite temp DB
        import importlib

        import citabilitygraph.server as srv

        importlib.reload(srv)
        client = TestClient(srv.app)

        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"
        assert health.json()["storage_backend"] == "sqlite"

        samples = client.get("/api/samples")
        assert samples.status_code == 200
        assert len(samples.json()["samples"]) == 3

        # Reject short payload
        bad_short = client.post("/api/audit", json={"mode": "paste", "content": "too short"})
        assert bad_short.status_code == 400

        # Reject SSRF URL
        bad_ssrf = client.post("/api/audit", json={"mode": "url", "url": "http://127.0.0.1:8000/health"})
        assert bad_ssrf.status_code == 400

        # Create audit from sample
        created = client.post(
            "/api/audit",
            json={"mode": "sample", "sample_id": "fluffy-saas-pricing", "persist": True},
        )
        assert created.status_code == 201
        data = created.json()
        audit_id = data["audit_id"]
        assert audit_id.startswith("aud_")
        assert data["rewritten_score"] > data["original_score"]

        # List paginated
        listed = client.get("/api/audits?limit=10&offset=0")
        assert listed.status_code == 200
        assert listed.json()["total"] == 1
        assert listed.json()["items"][0]["audit_id"] == audit_id

        # Get detail
        detail = client.get(f"/api/audits/{audit_id}")
        assert detail.status_code == 200
        assert detail.json()["audit_id"] == audit_id

        # Delete
        deleted = client.delete(f"/api/audits/{audit_id}")
        assert deleted.status_code == 200
        assert deleted.json()["deleted"] is True

        # Verify 404 after deletion
        missing = client.get(f"/api/audits/{audit_id}")
        assert missing.status_code == 404
