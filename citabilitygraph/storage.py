"""Persistence layer: Supabase Postgres (anon key + RLS) with SQLite WAL fallback."""

from __future__ import annotations

import contextlib
import json
import logging
import os
import sqlite3
import threading
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from .config import Settings

logger = logging.getLogger("citabilitygraph.storage")


class StorageUnavailableError(RuntimeError):
    """Raised when the primary persistent store fails in a serverless runtime."""


class AuditStore:
    """Unified storage interface supporting Supabase PostgREST and local SQLite WAL."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._lock = threading.Lock()
        self._supabase_available = settings.use_supabase
        self._init_sqlite()

    @property
    def backend_name(self) -> str:
        return "supabase" if self._supabase_available else "sqlite"

    def _sqlite_conn(self) -> sqlite3.Connection:
        db_path = Path(self.settings.db_path)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        return conn

    @contextlib.contextmanager
    def _sqlite_session(self):
        conn = self._sqlite_conn()
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_sqlite(self) -> None:
        with self._lock:
            with self._sqlite_session() as conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS citabilitygraph_audits (
                        audit_id TEXT PRIMARY KEY,
                        workspace_id TEXT NOT NULL DEFAULT 'default',
                        source_label TEXT NOT NULL,
                        source_mode TEXT NOT NULL DEFAULT 'paste',
                        source_url TEXT,
                        original_score REAL NOT NULL,
                        rewritten_score REAL NOT NULL,
                        coverage_before REAL NOT NULL DEFAULT 0,
                        coverage_after REAL NOT NULL DEFAULT 0,
                        subscores_before TEXT NOT NULL DEFAULT '{}',
                        subscores_after TEXT NOT NULL DEFAULT '{}',
                        passages TEXT NOT NULL DEFAULT '[]',
                        passages_after TEXT NOT NULL DEFAULT '[]',
                        queries TEXT NOT NULL DEFAULT '[]',
                        citation_matrix TEXT NOT NULL DEFAULT '[]',
                        citation_matrix_after TEXT NOT NULL DEFAULT '[]',
                        json_ld_findings TEXT NOT NULL DEFAULT '{}',
                        original_markdown TEXT NOT NULL DEFAULT '',
                        rewritten_markdown TEXT NOT NULL DEFAULT '',
                        generated_jsonld TEXT NOT NULL DEFAULT '',
                        rewrite_notes TEXT NOT NULL DEFAULT '[]',
                        created_at TEXT NOT NULL
                    )
                    """
                )
                conn.execute(
                    """
                    CREATE INDEX IF NOT EXISTS idx_citabilitygraph_audits_ws_created
                    ON citabilitygraph_audits (workspace_id, created_at DESC)
                    """
                )
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS citabilitygraph_rate_limits (
                        bucket_key TEXT NOT NULL,
                        window_start INTEGER NOT NULL,
                        hit_count INTEGER NOT NULL DEFAULT 1,
                        PRIMARY KEY (bucket_key, window_start)
                    )
                    """
                )

    def _supabase_headers(self, prefer: str = "") -> dict[str, str]:
        headers = {
            "apikey": self.settings.supabase_anon_key,
            "Authorization": f"Bearer {self.settings.supabase_anon_key}",
            "Content-Type": "application/json",
        }
        if prefer:
            headers["Prefer"] = prefer
        return headers

    def consume_rate_limit(self, bucket_key: str, window_seconds: int = 60, max_hits: int | None = None) -> tuple[bool, int, int]:
        limit = max_hits if max_hits is not None else self.settings.rate_limit_per_min
        if self._supabase_available:
            try:
                with httpx.Client(timeout=5.0) as client:
                    resp = client.post(
                        f"{self.settings.supabase_url}/rest/v1/rpc/citabilitygraph_consume_rate_limit",
                        headers=self._supabase_headers(),
                        json={
                            "p_bucket_key": bucket_key[:160],
                            "p_window_seconds": window_seconds,
                            "p_max_hits": limit,
                        },
                    )
                    if resp.status_code == 200:
                        rows = resp.json()
                        if isinstance(rows, list) and rows:
                            row = rows[0]
                            return bool(row["allowed"]), int(row["current_count"]), int(row["retry_after_seconds"])
                    logger.warning("supabase_rate_limit_fallback", extra={"status": resp.status_code})
            except httpx.HTTPError as exc:
                logger.warning("supabase_rate_limit_error", extra={"error": exc.__class__.__name__})

        now_epoch = int(time.time())
        win_start = (now_epoch // window_seconds) * window_seconds
        with self._lock:
            with self._sqlite_session() as conn:
                conn.execute(
                    """
                    INSERT INTO citabilitygraph_rate_limits (bucket_key, window_start, hit_count)
                    VALUES (?, ?, 1)
                    ON CONFLICT (bucket_key, window_start)
                    DO UPDATE SET hit_count = hit_count + 1
                    """,
                    (bucket_key[:160], win_start),
                )
                row = conn.execute(
                    "SELECT hit_count FROM citabilitygraph_rate_limits WHERE bucket_key = ? AND window_start = ?",
                    (bucket_key[:160], win_start),
                ).fetchone()
                # Opportunistic pruning of old windows
                conn.execute(
                    "DELETE FROM citabilitygraph_rate_limits WHERE window_start < ?",
                    (win_start - window_seconds * 5,),
                )
        count = int(row["hit_count"]) if row else 1
        retry = max(1, window_seconds - (now_epoch % window_seconds))
        return count <= limit, count, retry

    def _to_db_row(self, audit: dict[str, Any]) -> dict[str, Any]:
        return {
            "audit_id": audit["audit_id"],
            "workspace_id": self.settings.workspace_id,
            "source_label": audit["source_label"][:240],
            "source_mode": audit.get("source_mode", "paste"),
            "source_url": audit.get("source_url"),
            "original_score": float(audit["original_score"]),
            "rewritten_score": float(audit["rewritten_score"]),
            "coverage_before": float(audit["coverage_before"]),
            "coverage_after": float(audit["coverage_after"]),
            "subscores_before": audit["subscores_before"],
            "subscores_after": audit["subscores_after"],
            "passages": audit["passages"],
            "passages_after": audit["passages_after"],
            "queries": audit["queries"],
            "citation_matrix": audit["citation_matrix"],
            "citation_matrix_after": audit["citation_matrix_after"],
            "json_ld_findings": audit["json_ld_findings"],
            "original_markdown": audit["original_markdown"],
            "rewritten_markdown": audit["rewritten_markdown"],
            "generated_jsonld": audit["generated_jsonld"],
            "rewrite_notes": audit["rewrite_notes"],
            "created_at": audit["created_at"],
        }

    def _hydrate_row(self, row: dict[str, Any], from_sqlite: bool = False) -> dict[str, Any]:
        def parse_json(val: Any, default: Any) -> Any:
            if not from_sqlite:
                return val if val is not None else default
            if isinstance(val, str):
                try:
                    return json.loads(val)
                except json.JSONDecodeError:
                    return default
            return default

        passages = parse_json(row.get("passages"), [])
        passages_after = parse_json(row.get("passages_after"), [])
        matrix = parse_json(row.get("citation_matrix"), [])
        matrix_after = parse_json(row.get("citation_matrix_after"), [])
        orig = float(row.get("original_score", 0.0))
        rew = float(row.get("rewritten_score", 0.0))
        cited_before = sum(1 for m in matrix if m.get("status") == "cited")
        cited_after = sum(1 for m in matrix_after if m.get("status") == "cited")
        unique_facts_before = {m.lower() for p in passages for m in p.get("fact_matches", [])}
        unique_facts_after = {m.lower() for p in passages_after for m in p.get("fact_matches", [])}
        doc_title = passages[0].get("heading", row["source_label"]) if passages else row["source_label"]

        return {
            "audit_id": row["audit_id"],
            "workspace_id": row.get("workspace_id", self.settings.workspace_id),
            "source_label": row["source_label"],
            "source_mode": row.get("source_mode", "paste"),
            "source_url": row.get("source_url"),
            "document_title": doc_title,
            "total_words_before": sum(int(p.get("word_count", 0)) for p in passages),
            "total_words_after": sum(int(p.get("word_count", 0)) for p in passages_after),
            "original_score": orig,
            "rewritten_score": rew,
            "score_delta": round(rew - orig, 1),
            "coverage_before": float(row.get("coverage_before", 0.0)),
            "coverage_after": float(row.get("coverage_after", 0.0)),
            "cited_queries_before": cited_before,
            "cited_queries_after": cited_after,
            "total_queries": len(matrix) or len(parse_json(row.get("queries"), [])),
            "subscores_before": parse_json(row.get("subscores_before"), {}),
            "subscores_after": parse_json(row.get("subscores_after"), {}),
            "passages": passages,
            "passages_after": passages_after,
            "queries": parse_json(row.get("queries"), []),
            "citation_matrix": matrix,
            "citation_matrix_after": matrix_after,
            "json_ld_findings": parse_json(row.get("json_ld_findings"), {}),
            "original_markdown": row.get("original_markdown", ""),
            "rewritten_markdown": row.get("rewritten_markdown", ""),
            "generated_jsonld": row.get("generated_jsonld", ""),
            "rewrite_notes": parse_json(row.get("rewrite_notes"), []),
            "cited_passage_count": sum(1 for p in passages if p.get("citation_status") == "cited"),
            "partial_passage_count": sum(1 for p in passages if p.get("citation_status") == "partial"),
            "invisible_passage_count": sum(1 for p in passages if p.get("citation_status") == "invisible"),
            "fluff_count_before": sum(len(p.get("fluff_matches", [])) for p in passages),
            "fluff_count_after": sum(len(p.get("fluff_matches", [])) for p in passages_after),
            "fact_count_before": len(unique_facts_before),
            "fact_count_after": len(unique_facts_after),
            "created_at": row.get("created_at", ""),
        }

    def save_audit(self, audit_data: dict[str, Any]) -> dict[str, Any]:
        audit_id = f"aud_{uuid.uuid4().hex[:12]}"
        created_at = datetime.now(UTC).isoformat()
        full_audit = dict(audit_data)
        full_audit["audit_id"] = audit_id
        full_audit["created_at"] = created_at
        full_audit["workspace_id"] = self.settings.workspace_id
        db_row = self._to_db_row(full_audit)

        saved_to_supabase = False
        if self._supabase_available:
            try:
                with httpx.Client(timeout=8.0) as client:
                    resp = client.post(
                        f"{self.settings.supabase_url}/rest/v1/citabilitygraph_audits",
                        headers=self._supabase_headers(prefer="return=minimal"),
                        json=db_row,
                    )
                    if resp.status_code in {200, 201, 204}:
                        saved_to_supabase = True
                    else:
                        logger.warning("supabase_insert_failed", extra={"status": resp.status_code})
            except httpx.HTTPError as exc:
                logger.warning("supabase_insert_error", extra={"error": exc.__class__.__name__})

        if not saved_to_supabase:
            if self._supabase_available and os.getenv("VERCEL"):
                raise StorageUnavailableError("Primary database is temporarily unavailable. Please retry.")
            with self._lock:
                with self._sqlite_session() as conn:
                    conn.execute(
                        """
                        INSERT INTO citabilitygraph_audits (
                            audit_id, workspace_id, source_label, source_mode, source_url,
                            original_score, rewritten_score, coverage_before, coverage_after,
                            subscores_before, subscores_after, passages, passages_after,
                            queries, citation_matrix, citation_matrix_after, json_ld_findings,
                            original_markdown, rewritten_markdown, generated_jsonld,
                            rewrite_notes, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            db_row["audit_id"],
                            db_row["workspace_id"],
                            db_row["source_label"],
                            db_row["source_mode"],
                            db_row["source_url"],
                            db_row["original_score"],
                            db_row["rewritten_score"],
                            db_row["coverage_before"],
                            db_row["coverage_after"],
                            json.dumps(db_row["subscores_before"]),
                            json.dumps(db_row["subscores_after"]),
                            json.dumps(db_row["passages"]),
                            json.dumps(db_row["passages_after"]),
                            json.dumps(db_row["queries"]),
                            json.dumps(db_row["citation_matrix"]),
                            json.dumps(db_row["citation_matrix_after"]),
                            json.dumps(db_row["json_ld_findings"]),
                            db_row["original_markdown"],
                            db_row["rewritten_markdown"],
                            db_row["generated_jsonld"],
                            json.dumps(db_row["rewrite_notes"]),
                            db_row["created_at"],
                        ),
                    )
        full_audit["storage_backend"] = "supabase" if saved_to_supabase else "sqlite"
        return full_audit

    def list_audits(self, limit: int = 25, offset: int = 0) -> dict[str, Any]:
        safe_limit = max(1, min(limit, 100))
        safe_offset = max(0, offset)

        if self._supabase_available:
            try:
                params = {
                    "workspace_id": f"eq.{self.settings.workspace_id}",
                    "select": "audit_id,source_label,source_mode,source_url,original_score,rewritten_score,coverage_before,coverage_after,created_at,json_ld_findings,passages",
                    "order": "created_at.desc",
                    "limit": str(safe_limit),
                    "offset": str(safe_offset),
                }
                with httpx.Client(timeout=6.0) as client:
                    resp = client.get(
                        f"{self.settings.supabase_url}/rest/v1/citabilitygraph_audits",
                        headers=self._supabase_headers(prefer="count=exact"),
                        params=params,
                    )
                    if resp.status_code == 200:
                        raw_rows = resp.json()
                        content_range = resp.headers.get("content-range", "")
                        total = len(raw_rows)
                        if "/" in content_range:
                            suffix = content_range.rsplit("/", 1)[1]
                            if suffix.isdigit():
                                total = int(suffix)
                        items = []
                        for r in raw_rows:
                            passages = r.get("passages") or []
                            jl = r.get("json_ld_findings") or {}
                            orig = float(r.get("original_score", 0.0))
                            rew = float(r.get("rewritten_score", 0.0))
                            items.append(
                                {
                                    "audit_id": r["audit_id"],
                                    "source_label": r["source_label"],
                                    "source_mode": r.get("source_mode", "paste"),
                                    "source_url": r.get("source_url"),
                                    "original_score": orig,
                                    "rewritten_score": rew,
                                    "score_delta": round(rew - orig, 1),
                                    "coverage_before": float(r.get("coverage_before", 0.0)),
                                    "coverage_after": float(r.get("coverage_after", 0.0)),
                                    "passage_count": len(passages),
                                    "has_valid_jsonld": int(jl.get("valid_blocks", 0)) > 0,
                                    "created_at": r.get("created_at", ""),
                                }
                            )
                        return {
                            "items": items,
                            "total": total,
                            "limit": safe_limit,
                            "offset": safe_offset,
                            "storage_backend": "supabase",
                        }
            except httpx.HTTPError as exc:
                logger.warning("supabase_list_error", extra={"error": exc.__class__.__name__})

        with self._lock:
            with self._sqlite_session() as conn:
                total_row = conn.execute(
                    "SELECT COUNT(*) AS cnt FROM citabilitygraph_audits WHERE workspace_id = ?",
                    (self.settings.workspace_id,),
                ).fetchone()
                rows = conn.execute(
                    """
                    SELECT audit_id, source_label, source_mode, source_url,
                           original_score, rewritten_score, coverage_before, coverage_after,
                           passages, json_ld_findings, created_at
                    FROM citabilitygraph_audits
                    WHERE workspace_id = ?
                    ORDER BY created_at DESC
                    LIMIT ? OFFSET ?
                    """,
                    (self.settings.workspace_id, safe_limit, safe_offset),
                ).fetchall()

        items = []
        for r in rows:
            passages = json.loads(r["passages"] or "[]")
            jl = json.loads(r["json_ld_findings"] or "{}")
            orig = float(r["original_score"])
            rew = float(r["rewritten_score"])
            items.append(
                {
                    "audit_id": r["audit_id"],
                    "source_label": r["source_label"],
                    "source_mode": r["source_mode"],
                    "source_url": r["source_url"],
                    "original_score": orig,
                    "rewritten_score": rew,
                    "score_delta": round(rew - orig, 1),
                    "coverage_before": float(r["coverage_before"]),
                    "coverage_after": float(r["coverage_after"]),
                    "passage_count": len(passages),
                    "has_valid_jsonld": int(jl.get("valid_blocks", 0)) > 0,
                    "created_at": r["created_at"],
                }
            )
        return {
            "items": items,
            "total": int(total_row["cnt"]) if total_row else len(items),
            "limit": safe_limit,
            "offset": safe_offset,
            "storage_backend": "sqlite",
        }

    def get_audit(self, audit_id: str) -> dict[str, Any] | None:
        if self._supabase_available:
            try:
                with httpx.Client(timeout=6.0) as client:
                    resp = client.get(
                        f"{self.settings.supabase_url}/rest/v1/citabilitygraph_audits",
                        headers=self._supabase_headers(),
                        params={
                            "audit_id": f"eq.{audit_id}",
                            "workspace_id": f"eq.{self.settings.workspace_id}",
                            "limit": "1",
                        },
                    )
                    if resp.status_code == 200:
                        rows = resp.json()
                        if rows:
                            hydrated = self._hydrate_row(rows[0], from_sqlite=False)
                            hydrated["storage_backend"] = "supabase"
                            return hydrated
            except httpx.HTTPError as exc:
                logger.warning("supabase_get_error", extra={"error": exc.__class__.__name__})

        with self._lock:
            with self._sqlite_session() as conn:
                row = conn.execute(
                    "SELECT * FROM citabilitygraph_audits WHERE audit_id = ? AND workspace_id = ?",
                    (audit_id, self.settings.workspace_id),
                ).fetchone()
        if not row:
            return None
        hydrated = self._hydrate_row(dict(row), from_sqlite=True)
        hydrated["storage_backend"] = "sqlite"
        return hydrated

    def delete_audit(self, audit_id: str) -> bool:
        deleted = False
        if self._supabase_available:
            try:
                with httpx.Client(timeout=6.0) as client:
                    resp = client.delete(
                        f"{self.settings.supabase_url}/rest/v1/citabilitygraph_audits",
                        headers=self._supabase_headers(prefer="return=representation"),
                        params={
                            "audit_id": f"eq.{audit_id}",
                            "workspace_id": f"eq.{self.settings.workspace_id}",
                        },
                    )
                    if resp.status_code == 200:
                        rows = resp.json()
                        deleted = bool(rows)
                    elif os.getenv("VERCEL"):
                        raise StorageUnavailableError("Primary database delete failed. Please retry.")
            except httpx.HTTPError as exc:
                logger.warning("supabase_delete_error", extra={"error": exc.__class__.__name__})
                if os.getenv("VERCEL"):
                    raise StorageUnavailableError("Primary database delete failed. Please retry.") from exc

        with self._lock:
            with self._sqlite_session() as conn:
                cur = conn.execute(
                    "DELETE FROM citabilitygraph_audits WHERE audit_id = ? AND workspace_id = ?",
                    (audit_id, self.settings.workspace_id),
                )
                if cur.rowcount > 0:
                    deleted = True
        return deleted
