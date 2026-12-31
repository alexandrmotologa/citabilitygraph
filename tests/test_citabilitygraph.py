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
        detail_json = detail.json()
        assert detail_json["audit_id"] == audit_id
        assert detail_json["document_title"]
        assert detail_json["total_words_before"] > 0
        assert detail_json["total_words_after"] >= detail_json["total_words_before"]

        # Delete
        deleted = client.delete(f"/api/audits/{audit_id}")
        assert deleted.status_code == 200
        assert deleted.json()["deleted"] is True

        # Verify 404 after deletion
        missing = client.get(f"/api/audits/{audit_id}")
        assert missing.status_code == 404


def test_dns_rebinding_pinned_backend_blocks_private_ip(monkeypatch: pytest.MonkeyPatch) -> None:
    import socket

    from citabilitygraph.fetcher import _PinnedPublicNetworkBackend

    backend = _PinnedPublicNetworkBackend("example.com", "127.0.0.1")
    with pytest.raises(FetchSecurityError):
        backend.connect_tcp("example.com", 443)

    # Secondary unexpected host resolves and rejects loopback IP
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *_args, **_kwargs: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("169.254.169.254", 443))],
    )
    other = _PinnedPublicNetworkBackend("example.com", "93.184.216.34")
    with pytest.raises(FetchSecurityError):
        other.connect_tcp("evil.example", 443)


def test_rate_limit_key_ignores_spoofed_leftmost_xff() -> None:
    from starlette.requests import Request

    from citabilitygraph.server import _client_bucket_key

    def make_req(headers: list[tuple[bytes, bytes]]) -> Request:
        return Request({"type": "http", "headers": headers, "client": ("203.0.113.5", 12345)})

    req_a = make_req([(b"x-forwarded-for", b"1.1.1.1, 198.51.100.9")])
    req_b = make_req([(b"x-forwarded-for", b"2.2.2.2, 198.51.100.9")])
    assert _client_bucket_key(req_a, "audit") == _client_bucket_key(req_b, "audit")

    req_vercel = make_req(
        [(b"x-vercel-forwarded-for", b"198.51.100.42"), (b"x-forwarded-for", b"8.8.8.8, 9.9.9.9")]
    )
    assert "198.51.100.42" in _client_bucket_key(req_vercel, "audit")


def test_placeholder_jsonld_does_not_earn_author_credit_and_facts_dedup() -> None:
    md_with_placeholder = """# Sample App v2.4

Sample App v2.4 processes 100 requests per second.

## Repeat v2.4 Heading

Sample App v2.4 runs on 100 requests per second.

<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "SoftwareApplication",
  "name": "Sample App v2.4",
  "author": {"@type": "Organization", "name": "[ADD AUTHOR OR COMPANY NAME]"},
  "dateModified": "[ADD YOUR REAL NUMBER]"
}
</script>
"""
    doc = parse_document(md_with_placeholder)
    assert doc.json_ld.has_author_or_publisher is False
    assert doc.json_ld.has_date_modified is False

    res = run_geo_audit_graph(md_with_placeholder, source_label="Sample App v2.4")
    # Repeated title/version tokens across headings must not inflate unique fact_count.
    assert res["fact_count_after"] == res["fact_count_before"]


def test_serverless_storage_fails_closed_when_supabase_write_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    import httpx

    from citabilitygraph.config import Settings
    from citabilitygraph.storage import AuditStore, StorageUnavailableError

    with tempfile.TemporaryDirectory() as tmpdir:
        monkeypatch.setenv("VERCEL", "1")
        cfg = Settings(
            supabase_url="https://example.supabase.co",
            supabase_anon_key="dummy-anon-key",
            db_path=str(Path(tmpdir) / "fallback.db"),
            workspace_id="default",
            rate_limit_per_min=30,
            cors_origins=("http://localhost:3000",),
            openai_api_key="",
            openai_model="gpt-4o-mini",
        )
        store = AuditStore(cfg)

        def fail_post(*_args, **_kwargs):
            raise httpx.ConnectError("simulated outage")

        monkeypatch.setattr(httpx.Client, "post", fail_post)
        sample = run_geo_audit_graph(SAMPLES[0]["content"], source_label="test")
        with pytest.raises(StorageUnavailableError):
            store.save_audit(sample)

