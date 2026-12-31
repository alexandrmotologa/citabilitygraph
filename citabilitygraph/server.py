"""FastAPI REST API server for citabilitygraph."""

from __future__ import annotations

import logging
import time
import uuid
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .config import MAX_CONTENT_CHARS, load_settings
from .fetcher import FetchSecurityError, fetch_public_page
from .graph import run_geo_audit_graph
from .seed import SAMPLES
from .storage import AuditStore, StorageUnavailableError

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("citabilitygraph.server")

settings = load_settings()
store = AuditStore(settings)

app = FastAPI(
    title="citabilitygraph API",
    version="0.1.0",
    description="GEO citability auditor, passage visibility heatmap, JSON-LD checker, and live re-scored rewrite studio.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type"],
)


@app.middleware("http")
async def security_headers_and_logging(request: Request, call_next):
    req_id = uuid.uuid4().hex[:8]
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-Request-Id"] = req_id
    logger.info(
        "http_request method=%s path=%s status=%s duration_ms=%s req_id=%s",
        request.method,
        request.url.path,
        response.status_code,
        elapsed_ms,
        req_id,
    )
    return response


class AuditRequest(BaseModel):
    mode: Literal["paste", "url", "sample"] = "paste"
    content: str = Field(default="", max_length=MAX_CONTENT_CHARS)
    url: str = Field(default="", max_length=2048)
    sample_id: str = Field(default="", max_length=80)
    label: str = Field(default="", max_length=240)
    persist: bool = True


def _client_bucket_key(request: Request, scope: str) -> str:
    # Prefer proxy-controlled headers over spoofable leftmost X-Forwarded-For entries.
    vercel_ip = request.headers.get("x-vercel-forwarded-for", "").strip()
    if vercel_ip:
        client_ip = vercel_ip.split(",", 1)[0].strip()
    else:
        real_ip = request.headers.get("x-real-ip", "").strip()
        if real_ip:
            client_ip = real_ip
        else:
            forwarded = request.headers.get("x-forwarded-for", "").strip()
            if forwarded:
                # Take the rightmost hop appended by the closest reverse proxy.
                client_ip = forwarded.rsplit(",", 1)[-1].strip()
            else:
                client_ip = request.client.host if request.client else "unknown"
    return f"cg:{scope}:{client_ip[:64]}"


@app.get("/api/health")
@app.get("/health")
def health_check() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "citabilitygraph",
        "version": "0.1.0",
        "storage_backend": store.backend_name,
        "llm_enhanced": bool(settings.openai_api_key),
    }


@app.get("/api/samples")
def list_samples() -> dict[str, Any]:
    return {"samples": SAMPLES}


@app.post("/api/audit")
def create_audit(payload: AuditRequest, request: Request) -> JSONResponse:
    allowed, _count, retry_after = store.consume_rate_limit(_client_bucket_key(request, "audit"))
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit exceeded. Retry in {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )

    raw_content = ""
    source_url: str | None = None
    source_label = payload.label.strip()

    if payload.mode == "sample":
        sample = next((s for s in SAMPLES if s["id"] == payload.sample_id), None)
        if sample is None:
            raise HTTPException(status_code=400, detail="Unknown sample_id provided.")
        raw_content = sample["content"]
        source_label = source_label or sample["label"]
    elif payload.mode == "url":
        try:
            raw_content, _content_type = fetch_public_page(payload.url)
            source_url = payload.url.strip()
        except FetchSecurityError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    else:
        raw_content = payload.content.strip()

    if len(raw_content) < 20:
        raise HTTPException(
            status_code=400,
            detail="Provide at least 20 characters of HTML or Markdown content to run a GEO audit.",
        )

    result = run_geo_audit_graph(
        raw_content=raw_content,
        source_label=source_label,
        source_mode=payload.mode,
        source_url=source_url,
        settings=settings,
    )

    if payload.persist:
        try:
            saved = store.save_audit(result)
        except StorageUnavailableError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        return JSONResponse(status_code=201, content=saved)

    result["audit_id"] = "preview"
    result["created_at"] = ""
    result["storage_backend"] = "none"
    return JSONResponse(status_code=200, content=result)


@app.get("/api/audits")
def get_audits(
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    return store.list_audits(limit=limit, offset=offset)


@app.get("/api/audits/{audit_id}")
def get_audit_detail(audit_id: str) -> dict[str, Any]:
    if not audit_id or len(audit_id) > 64:
        raise HTTPException(status_code=400, detail="Invalid audit_id.")
    audit = store.get_audit(audit_id)
    if audit is None:
        raise HTTPException(status_code=404, detail="Audit not found.")
    return audit


@app.delete("/api/audits/{audit_id}")
def remove_audit(audit_id: str) -> dict[str, Any]:
    if not audit_id or len(audit_id) > 64:
        raise HTTPException(status_code=400, detail="Invalid audit_id.")
    try:
        deleted = store.delete_audit(audit_id)
    except StorageUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if not deleted:
        raise HTTPException(status_code=404, detail="Audit not found.")
    return {"deleted": True, "audit_id": audit_id}
