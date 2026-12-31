import type { AuditListResponse, AuditRecord, AuditSummary, SamplePage } from "./types";

const BASE = (process.env.NEXT_PUBLIC_API_BASE_URL || "").replace(/\/$/, "");
const ACTIVE_AUDIT_KEY = "citabilitygraph:active_audit_id";

export const SUBSCORE_LABELS: Record<string, string> = {
  query_coverage: "Query Coverage",
  fact_density: "Fact & Evidence Density",
  self_containment: "Passage Self-Containment",
  format_clarity: "Structured Format & Clarity",
  schema_freshness: "Schema & Freshness",
};

async function parseError(response: Response): Promise<string> {
  try {
    const data = (await response.json()) as { detail?: string };
    if (data && typeof data.detail === "string") {
      return data.detail;
    }
  } catch {
    // Fallback to HTTP status text
  }
  return `Request failed with HTTP ${response.status}.`;
}

export async function fetchHealth(): Promise<{ status: string; storage_backend: string; llm_enhanced: boolean }> {
  const res = await fetch(`${BASE}/api/health`, { cache: "no-store" });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function fetchSamples(): Promise<SamplePage[]> {
  const res = await fetch(`${BASE}/api/samples`, { cache: "no-store" });
  if (!res.ok) throw new Error(await parseError(res));
  const data = (await res.json()) as { samples: SamplePage[] };
  return data.samples;
}

export async function runAudit(payload: {
  mode: "paste" | "url" | "sample";
  content?: string;
  url?: string;
  sample_id?: string;
  label?: string;
  persist?: boolean;
}): Promise<AuditRecord> {
  const res = await fetch(`${BASE}/api/audit`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ persist: true, ...payload }),
  });
  if (!res.ok) throw new Error(await parseError(res));
  const record = (await res.json()) as AuditRecord;
  saveActiveAuditId(record.audit_id);
  return record;
}

export async function fetchAudits(limit = 25, offset = 0): Promise<AuditListResponse> {
  const res = await fetch(`${BASE}/api/audits?limit=${limit}&offset=${offset}`, { cache: "no-store" });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function fetchAuditById(auditId: string): Promise<AuditRecord> {
  const res = await fetch(`${BASE}/api/audits/${encodeURIComponent(auditId)}`, { cache: "no-store" });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function deleteAuditById(auditId: string): Promise<void> {
  const res = await fetch(`${BASE}/api/audits/${encodeURIComponent(auditId)}`, {
    method: "DELETE",
  });
  if (!res.ok) throw new Error(await parseError(res));
}

export function saveActiveAuditId(auditId: string): void {
  if (typeof window === "undefined") return;
  try {
    if (auditId && auditId !== "preview") {
      window.sessionStorage.setItem(ACTIVE_AUDIT_KEY, auditId);
    }
  } catch {
    // Ignore storage quota errors
  }
}

export function readActiveAuditId(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.sessionStorage.getItem(ACTIVE_AUDIT_KEY);
  } catch {
    return null;
  }
}

function sanitizeCsvCell(value: string | number | boolean): string {
  const raw = String(value);
  const formulaSafe = /^[=+\-@\t\r]/.test(raw) ? `'${raw}` : raw;
  return `"${formulaSafe.replaceAll('"', '""')}"`;
}

export function triggerDownload(filename: string, content: string, mimeType: string): void {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}

export function exportAuditsToCsv(items: AuditSummary[]): void {
  const headers = [
    "audit_id",
    "source_label",
    "source_mode",
    "original_score",
    "rewritten_score",
    "score_delta",
    "coverage_before_pct",
    "coverage_after_pct",
    "passage_count",
    "has_valid_jsonld",
    "created_at",
  ];
  const lines = [
    headers.join(","),
    ...items.map((item) =>
      [
        item.audit_id,
        item.source_label,
        item.source_mode,
        item.original_score,
        item.rewritten_score,
        item.score_delta,
        item.coverage_before,
        item.coverage_after,
        item.passage_count,
        item.has_valid_jsonld,
        item.created_at,
      ]
        .map(sanitizeCsvCell)
        .join(","),
    ),
  ];
  triggerDownload("citabilitygraph-audits.csv", lines.join("\n"), "text/csv;charset=utf-8");
}

export function formatShortDate(iso: string): string {
  if (!iso) return "Just now";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso.slice(0, 10);
  return d.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}
