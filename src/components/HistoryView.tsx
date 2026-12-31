"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { DownloadSimple, Trash, WarningCircle } from "@phosphor-icons/react";
import {
  deleteAuditById,
  exportAuditsToCsv,
  fetchAudits,
  formatShortDate,
  triggerDownload,
} from "@/lib/api";
import type { AuditSummary } from "@/lib/types";

export function HistoryView() {
  const [items, setItems] = useState<AuditSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [backend, setBackend] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchAudits(50, 0);
      setItems(data.items);
      setTotal(data.total);
      setBackend(data.storage_backend);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to fetch audit history.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load();
  }, []);

  async function handleDelete(auditId: string) {
    setBusyId(auditId);
    setError(null);
    try {
      await deleteAuditById(auditId);
      setItems((prev) => prev.filter((item) => item.audit_id !== auditId));
      setTotal((prev) => Math.max(0, prev - 1));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete audit.");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <h1 className="font-display font-bold tracking-tight text-[clamp(1.6rem,2.8vw,2.2rem)] leading-[1.15] text-[var(--ink-primary)]">
            Saved Page Audits
          </h1>
          <p className="text-sm text-[var(--ink-muted)] mt-1">
            {total} saved record(s){backend ? ` · Storage: ${backend}` : ""}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <button
            type="button"
            disabled={items.length === 0}
            onClick={() => exportAuditsToCsv(items)}
            className="ui-btn inline-flex items-center gap-1.5 rounded-md border border-[var(--border-strong)] bg-[var(--surface-paper)] hover:bg-[var(--surface-subtle)] disabled:opacity-50 px-3 py-2 text-xs font-medium text-[var(--ink-primary)] cursor-pointer"
          >
            <DownloadSimple size={14} weight="bold" aria-hidden="true" />
            <span>Export CSV</span>
          </button>
          <button
            type="button"
            disabled={items.length === 0}
            onClick={() =>
              triggerDownload(
                "citabilitygraph-audits.json",
                JSON.stringify(items, null, 2),
                "application/json",
              )
            }
            className="ui-btn inline-flex items-center gap-1.5 rounded-md bg-[var(--ink-primary)] hover:bg-[#1e293b] disabled:opacity-50 px-3 py-2 text-xs font-medium text-white cursor-pointer"
          >
            <DownloadSimple size={14} weight="bold" aria-hidden="true" />
            <span>Export JSON</span>
          </button>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-md border border-[#fecaca] bg-[#fef2f2] px-4 py-3 text-sm text-[#991b1b]"
        >
          <WarningCircle size={18} weight="bold" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      <section className="ui-panel rounded-lg overflow-hidden">
        {loading ? (
          <div className="p-8 text-center text-sm text-[var(--ink-muted)]">Loading saved audits...</div>
        ) : items.length === 0 ? (
          <div className="p-10 text-center space-y-3">
            <p className="text-sm font-medium text-[var(--ink-primary)]">No saved audits yet</p>
            <p className="text-xs text-[var(--ink-muted)]">
              Run an audit from the Heatmap page to store scores, diffs, and JSON-LD snapshots here.
            </p>
            <Link
              href="/"
              className="ui-btn inline-flex items-center rounded-md bg-[var(--accent-cobalt)] px-4 py-2 text-xs font-medium text-white"
            >
              Open Audit Studio
            </Link>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm border-collapse min-w-[720px]">
              <thead className="bg-[var(--surface-canvas)] border-b border-[var(--border-crisp)] text-xs font-medium text-[var(--ink-muted)]">
                <tr>
                  <th className="py-3 px-4">Page</th>
                  <th className="py-3 px-3">Mode</th>
                  <th className="py-3 px-3 text-right">Before</th>
                  <th className="py-3 px-3 text-right">After</th>
                  <th className="py-3 px-3 text-right">Delta</th>
                  <th className="py-3 px-3 text-right">Coverage</th>
                  <th className="py-3 px-3">Date</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-crisp)]">
                {items.map((item) => (
                  <tr key={item.audit_id} className="hover:bg-[var(--surface-canvas)]/60 transition-colors">
                    <td className="py-3 px-4">
                      <Link
                        href={`/?id=${encodeURIComponent(item.audit_id)}`}
                        className="font-medium text-[var(--ink-primary)] hover:text-[var(--accent-cobalt)]"
                      >
                        {item.source_label}
                      </Link>
                      <div className="font-mono text-[11px] text-[var(--ink-muted)] tabular-nums">
                        {item.audit_id} · {item.passage_count} passages
                      </div>
                    </td>
                    <td className="py-3 px-3">
                      <span className="ui-badge inline-flex rounded px-2 py-0.5 text-[11px] font-mono bg-[var(--surface-subtle)] border border-[var(--border-crisp)] text-[var(--ink-secondary)] capitalize">
                        {item.source_mode}
                      </span>
                    </td>
                    <td className="py-3 px-3 text-right font-mono tabular-nums text-[var(--ink-secondary)]">
                      {item.original_score.toFixed(1)}
                    </td>
                    <td className="py-3 px-3 text-right font-mono tabular-nums font-semibold text-[var(--ink-primary)]">
                      {item.rewritten_score.toFixed(1)}
                    </td>
                    <td className="py-3 px-3 text-right font-mono tabular-nums">
                      <span
                        className={`ui-badge inline-flex rounded px-2 py-0.5 text-[11px] font-semibold border ${
                          item.score_delta > 0
                            ? "bg-[#ecfdf5] text-[#065f46] border-[#a7f3d0]"
                            : "bg-[#f1f5f9] text-[#475569] border-[#cbd5e1]"
                        }`}
                      >
                        {item.score_delta > 0 ? `+${item.score_delta.toFixed(1)}` : item.score_delta.toFixed(1)}
                      </span>
                    </td>
                    <td className="py-3 px-3 text-right font-mono tabular-nums text-xs text-[var(--ink-muted)] whitespace-nowrap">
                      {item.coverage_before.toFixed(0)}% → {item.coverage_after.toFixed(0)}%
                    </td>
                    <td className="py-3 px-3 text-xs text-[var(--ink-muted)] whitespace-nowrap">
                      {formatShortDate(item.created_at)}
                    </td>
                    <td className="py-3 px-4 text-right">
                      <div className="inline-flex items-center gap-2">
                        <Link
                          href={`/rewrite?id=${encodeURIComponent(item.audit_id)}`}
                          className="ui-btn text-xs font-medium text-[var(--accent-cobalt)] hover:underline"
                        >
                          Diff
                        </Link>
                        <button
                          type="button"
                          onClick={() => void handleDelete(item.audit_id)}
                          disabled={busyId === item.audit_id}
                          aria-label={`Delete audit ${item.source_label}`}
                          className="ui-btn inline-flex items-center justify-center rounded p-1.5 text-[var(--ink-muted)] hover:text-[#b91c1c] hover:bg-[#fef2f2] disabled:opacity-50 cursor-pointer"
                        >
                          <Trash size={15} aria-hidden="true" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
