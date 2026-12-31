"use client";

import { useEffect, useState } from "react";
import type { ReactNode } from "react";
import Link from "next/link";
import { ArrowLeft, Check, Copy, DownloadSimple, WarningCircle } from "@phosphor-icons/react";
import {
  fetchAuditById,
  fetchAudits,
  readActiveAuditId,
  runAudit,
  triggerDownload,
} from "@/lib/api";
import type { AuditRecord } from "@/lib/types";
import { ScoreBreakdown } from "./ScoreBreakdown";

function highlightPlaceholders(text: string): ReactNode {
  const token = "[ADD YOUR REAL NUMBER]";
  if (!text.includes(token)) return text;
  const parts = text.split(token);
  return parts.map((part, idx) => (
    <span key={idx}>
      {part}
      {idx < parts.length - 1 && <span className="placeholder-mark">{token}</span>}
    </span>
  ));
}

export function RewriteStudio({ initialAuditId }: { initialAuditId?: string }) {
  const [audit, setAudit] = useState<AuditRecord | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [copiedKey, setCopiedKey] = useState<"jsonld" | "markdown" | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const targetId = initialAuditId || readActiveAuditId();
        if (targetId && targetId !== "preview") {
          try {
            const loaded = await fetchAuditById(targetId);
            if (!cancelled) {
              setAudit(loaded);
              setLoading(false);
              return;
            }
          } catch {
            // Fall back to latest persisted audit
          }
        }

        const list = await fetchAudits(1, 0);
        if (list.items[0]) {
          const latest = await fetchAuditById(list.items[0].audit_id);
          if (!cancelled) {
            setAudit(latest);
            setLoading(false);
            return;
          }
        }

        const preview = await runAudit({
          mode: "sample",
          sample_id: "fluffy-saas-pricing",
          persist: false,
        });
        if (!cancelled) setAudit(preview);
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load rewrite diff.");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [initialAuditId]);

  async function handleCopy(kind: "jsonld" | "markdown", text: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedKey(kind);
      window.setTimeout(() => setCopiedKey(null), 1800);
    } catch {
      setError("Clipboard permission denied. Copy the snippet manually.");
    }
  }

  if (loading) {
    return (
      <div className="space-y-4" aria-busy="true">
        <div className="h-12 w-72 rounded bg-[var(--surface-subtle)] animate-pulse" />
        <div className="h-64 rounded-lg ui-panel bg-[var(--surface-subtle)] animate-pulse" />
        <div className="h-96 rounded-lg ui-panel bg-[var(--surface-subtle)] animate-pulse" />
      </div>
    );
  }

  if (error && !audit) {
    return (
      <div role="alert" className="ui-panel rounded-lg p-6 text-sm text-[#991b1b] bg-[#fef2f2] border-[#fecaca]">
        <div className="flex items-center gap-2 font-medium">
          <WarningCircle size={18} weight="bold" aria-hidden="true" />
          <span>{error}</span>
        </div>
      </div>
    );
  }

  if (!audit) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-[var(--ink-muted)] hover:text-[var(--ink-primary)] mb-2"
          >
            <ArrowLeft size={14} aria-hidden="true" />
            <span>Back to Passage Heatmap</span>
          </Link>
          <h1 className="font-display font-bold tracking-tight text-[clamp(1.6rem,2.8vw,2.2rem)] leading-[1.15] text-[var(--ink-primary)]">
            Before → After GEO Rewrite Diff
          </h1>
          <p className="text-sm text-[var(--ink-muted)] mt-1">
            {audit.source_label} · Re-scored live through the identical retrieval and scoring pipeline
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <button
            type="button"
            onClick={() => void handleCopy("markdown", audit.rewritten_markdown)}
            className="ui-btn inline-flex items-center gap-1.5 rounded-md border border-[var(--border-strong)] bg-[var(--surface-paper)] hover:bg-[var(--surface-subtle)] px-3 py-2 text-xs font-medium text-[var(--ink-primary)] cursor-pointer"
          >
            {copiedKey === "markdown" ? <Check size={14} weight="bold" /> : <Copy size={14} />}
            <span>{copiedKey === "markdown" ? "Copied MD" : "Copy Markdown"}</span>
          </button>
          <button
            type="button"
            onClick={() =>
              triggerDownload(
                `${audit.audit_id}-rewritten.md`,
                `${audit.rewritten_markdown}\n\n<script type="application/ld+json">\n${audit.generated_jsonld}\n</script>\n`,
                "text/markdown;charset=utf-8",
              )
            }
            className="ui-btn inline-flex items-center gap-1.5 rounded-md bg-[var(--ink-primary)] hover:bg-[#1e293b] px-3 py-2 text-xs font-medium text-white cursor-pointer"
          >
            <DownloadSimple size={14} weight="bold" aria-hidden="true" />
            <span>Download .md</span>
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-7 min-w-0">
          <ScoreBreakdown
            originalScore={audit.original_score}
            rewrittenScore={audit.rewritten_score}
            coverageBefore={audit.coverage_before}
            coverageAfter={audit.coverage_after}
            subscoresBefore={audit.subscores_before}
            subscoresAfter={audit.subscores_after}
            showComparison
          />
        </div>

        <section aria-label="Rewrite summary notes" className="lg:col-span-5 ui-panel rounded-lg p-4 sm:p-5 min-w-0">
          <h2 className="font-display font-semibold text-base text-[var(--ink-primary)] pb-3 border-b border-[var(--border-crisp)]">
            Changes Applied
          </h2>
          <div className="mt-3 grid grid-cols-2 gap-3 text-xs font-mono tabular-nums pb-3 border-b border-[var(--border-crisp)]">
            <div>
              <span className="text-[var(--ink-muted)] block">Fluff Terms</span>
              <span className="text-sm font-semibold text-[var(--ink-primary)]">
                {audit.fluff_count_before} → {audit.fluff_count_after}
              </span>
            </div>
            <div>
              <span className="text-[var(--ink-muted)] block">Queries Cited</span>
              <span className="text-sm font-semibold text-[var(--ink-primary)]">
                {audit.cited_queries_before}/{audit.total_queries} → {audit.cited_queries_after}/{audit.total_queries}
              </span>
            </div>
          </div>
          <ul className="mt-3 space-y-2 text-xs text-[var(--ink-secondary)] leading-relaxed">
            {audit.rewrite_notes.map((note, idx) => (
              <li key={idx} className="flex items-start gap-2">
                <span className="mt-1.5 h-1.5 w-1.5 rounded-full bg-[#059669] shrink-0" />
                <span>{note}</span>
              </li>
            ))}
          </ul>
        </section>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <section aria-label="Original document" className="ui-panel rounded-lg overflow-hidden min-w-0">
          <div className="px-4 py-3 border-b border-[var(--border-crisp)] bg-[var(--surface-canvas)]/70 flex items-center justify-between gap-2">
            <h2 className="font-display font-semibold text-sm text-[var(--ink-primary)]">
              Original Draft
            </h2>
            <span className="font-mono text-xs tabular-nums text-[var(--ink-muted)]">
              Score {audit.original_score.toFixed(1)}
            </span>
          </div>
          <pre className="p-4 text-xs sm:text-[13px] leading-relaxed font-mono text-[var(--ink-secondary)] whitespace-pre-wrap break-words max-h-[540px] overflow-y-auto">
            {audit.original_markdown}
          </pre>
        </section>

        <section aria-label="GEO optimized rewrite" className="ui-panel rounded-lg overflow-hidden min-w-0">
          <div className="px-4 py-3 border-b border-[#a7f3d0] bg-[#ecfdf5] flex items-center justify-between gap-2">
            <h2 className="font-display font-semibold text-sm text-[#065f46]">
              GEO Rewrite (Non-Fabricating)
            </h2>
            <span className="font-mono text-xs tabular-nums font-semibold text-[#065f46]">
              Score {audit.rewritten_score.toFixed(1)}
            </span>
          </div>
          <pre className="p-4 text-xs sm:text-[13px] leading-relaxed font-mono text-[var(--ink-primary)] whitespace-pre-wrap break-words max-h-[540px] overflow-y-auto">
            {highlightPlaceholders(audit.rewritten_markdown)}
          </pre>
        </section>
      </div>

      <section aria-label="Generated JSON-LD schema" className="ui-panel rounded-lg overflow-hidden">
        <div className="px-4 sm:px-5 py-3 border-b border-[var(--border-crisp)] flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="font-display font-semibold text-base text-[var(--ink-primary)]">
              Generated JSON-LD Snippet
            </h2>
            <p className="text-xs text-[var(--ink-muted)]">
              Paste inside your page &lt;head&gt; after replacing any bracketed placeholders.
            </p>
          </div>
          <button
            type="button"
            onClick={() => void handleCopy("jsonld", audit.generated_jsonld)}
            className="ui-btn inline-flex items-center gap-1.5 rounded-md border border-[var(--border-strong)] bg-[var(--surface-paper)] hover:bg-[var(--surface-subtle)] px-3 py-1.5 text-xs font-medium text-[var(--ink-primary)] cursor-pointer"
          >
            {copiedKey === "jsonld" ? <Check size={14} weight="bold" /> : <Copy size={14} />}
            <span>{copiedKey === "jsonld" ? "Copied JSON-LD" : "Copy JSON-LD"}</span>
          </button>
        </div>
        <pre className="p-4 sm:p-5 text-xs font-mono text-[var(--ink-primary)] bg-[var(--surface-canvas)]/50 overflow-x-auto max-h-[420px]">
          {audit.generated_jsonld}
        </pre>
      </section>
    </div>
  );
}
