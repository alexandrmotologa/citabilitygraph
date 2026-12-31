"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  ClipboardText,
  Globe,
  Play,
  Sparkle,
  WarningCircle,
} from "@phosphor-icons/react";
import { fetchAuditById, fetchSamples, readActiveAuditId, runAudit } from "@/lib/api";
import type { AuditRecord, SamplePage } from "@/lib/types";
import { JsonLdView } from "./JsonLdView";
import { PassageHeatmap } from "./PassageHeatmap";
import { QueryCitationMatrix } from "./QueryCitationMatrix";
import { ScoreBreakdown } from "./ScoreBreakdown";

type InputTab = "sample" | "paste" | "url";

export function AuditWorkspace({ initialAuditId }: { initialAuditId?: string }) {
  const [samples, setSamples] = useState<SamplePage[]>([]);
  const [activeTab, setActiveTab] = useState<InputTab>("sample");
  const [selectedSampleId, setSelectedSampleId] = useState<string>("fluffy-saas-pricing");
  const [pasteContent, setPasteContent] = useState<string>("");
  const [pasteLabel, setPasteLabel] = useState<string>("");
  const [urlLabel, setUrlLabel] = useState<string>("");
  const [targetUrl, setTargetUrl] = useState<string>("");

  const [audit, setAudit] = useState<AuditRecord | null>(null);
  const [activeQueryId, setActiveQueryId] = useState<string | null>(null);
  const [selectedPassageId, setSelectedPassageId] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function bootstrap() {
      setLoading(true);
      setError(null);
      try {
        const sampleList = await fetchSamples();
        if (cancelled) return;
        setSamples(sampleList);
        if (sampleList[0]) {
          setSelectedSampleId(sampleList[0].id);
        }

        const requestedId = initialAuditId || readActiveAuditId();
        if (requestedId) {
          try {
            const loaded = await fetchAuditById(requestedId);
            if (!cancelled) {
              setAudit(loaded);
              setActiveQueryId(loaded.citation_matrix[0]?.query_id ?? null);
              setLoading(false);
              return;
            }
          } catch {
            // Fall through to running the default sample preview cleanly
          }
        }

        if (sampleList[0]) {
          const initial = await runAudit({
            mode: "sample",
            sample_id: sampleList[0].id,
            persist: false,
          });
          if (!cancelled) {
            setAudit(initial);
            setActiveQueryId(initial.citation_matrix[0]?.query_id ?? null);
          }
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to initialize GEO audit workspace.");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    void bootstrap();
    return () => {
      cancelled = true;
    };
  }, [initialAuditId]);

  const highlightedPassageId = useMemo(() => {
    if (!audit || !activeQueryId) return null;
    const row = audit.citation_matrix.find((item) => item.query_id === activeQueryId);
    return row?.winning_passage_id ?? null;
  }, [audit, activeQueryId]);

  async function handleRunAudit(overrideSampleId?: string) {
    setSubmitting(true);
    setError(null);
    try {
      let result: AuditRecord;
      if (overrideSampleId) {
        setSelectedSampleId(overrideSampleId);
        result = await runAudit({
          mode: "sample",
          sample_id: overrideSampleId,
          persist: true,
        });
      } else if (activeTab === "sample") {
        result = await runAudit({
          mode: "sample",
          sample_id: selectedSampleId,
          persist: true,
        });
      } else if (activeTab === "url") {
        if (!targetUrl.trim()) {
          throw new Error("Enter a public https:// URL to fetch and audit.");
        }
        result = await runAudit({
          mode: "url",
          url: targetUrl.trim(),
          label: urlLabel.trim() || undefined,
          persist: true,
        });
      } else {
        if (pasteContent.trim().length < 20) {
          throw new Error("Paste at least 20 characters of HTML or Markdown content.");
        }
        result = await runAudit({
          mode: "paste",
          content: pasteContent,
          label: pasteLabel.trim() || undefined,
          persist: true,
        });
      }
      setAudit(result);
      setActiveQueryId(result.citation_matrix[0]?.query_id ?? null);
      setSelectedPassageId(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Audit failed. Check your input and retry.");
    } finally {
      setSubmitting(false);
    }
  }

  function handleSelectPassage(passageId: string) {
    setSelectedPassageId(passageId);
    if (!audit) return;
    const match = audit.citation_matrix.find(
      (row) => row.winning_passage_id === passageId || row.ranked_passages[0]?.passage_id === passageId,
    );
    if (match) {
      setActiveQueryId(match.query_id);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-4">
        <div className="max-w-2xl">
          <h1 className="font-display font-bold tracking-tight text-[clamp(1.75rem,3vw,2.4rem)] leading-[1.12] text-[var(--ink-primary)]">
            AI Answer-Engine Citability Audit
          </h1>
          <p className="text-sm sm:text-[15px] text-[var(--ink-muted)] mt-2 leading-relaxed">
            Split any page into heading-scoped passages, simulate 6 buyer questions via hybrid BM25 and
            dense retrieval, verify JSON-LD schema, and preview non-fabricating rewrite deltas.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          {audit && (
            <Link
              href={audit.audit_id !== "preview" ? `/rewrite?id=${encodeURIComponent(audit.audit_id)}` : "/rewrite"}
              className="ui-btn inline-flex items-center gap-2 rounded-md bg-[var(--accent-cobalt)] hover:bg-[var(--accent-cobalt-hover)] px-4 py-2 text-sm font-medium text-white transition-colors"
            >
              <span>Inspect Rewrite Diff</span>
              <ArrowRight size={16} weight="bold" aria-hidden="true" />
            </Link>
          )}
          <button
            type="button"
            onClick={() => void handleRunAudit()}
            disabled={submitting}
            className="ui-btn inline-flex items-center gap-2 rounded-md bg-[var(--ink-primary)] hover:bg-[#1e293b] disabled:opacity-60 px-4 py-2 text-sm font-medium text-white transition-colors cursor-pointer"
          >
            <Play size={15} weight="fill" aria-hidden="true" />
            <span>{submitting ? "Running Audit..." : "Run & Save Audit"}</span>
          </button>
        </div>
      </div>

      <section aria-label="Document input controls" className="ui-panel rounded-lg overflow-hidden">
        <div
          role="tablist"
          aria-label="Document input mode"
          className="px-4 sm:px-5 pt-3 border-b border-[var(--border-crisp)] flex flex-wrap items-center gap-1.5 bg-[var(--surface-canvas)]/60"
        >
          {[
            { id: "sample" as const, label: "Sample Pages", icon: Sparkle },
            { id: "paste" as const, label: "Paste HTML / MD", icon: ClipboardText },
            { id: "url" as const, label: "Fetch HTTPS URL", icon: Globe },
          ].map(({ id, label, icon: Icon }) => {
            const active = activeTab === id;
            return (
              <button
                key={id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => setActiveTab(id)}
                className={`ui-tab inline-flex items-center gap-1.5 px-3 py-2 text-xs sm:text-sm font-medium rounded-t-md border-b-2 transition-colors cursor-pointer ${
                  active
                    ? "border-[var(--accent-cobalt)] text-[var(--accent-cobalt)] bg-[var(--surface-paper)]"
                    : "border-transparent text-[var(--ink-muted)] hover:text-[var(--ink-primary)]"
                }`}
              >
                <Icon size={15} weight={active ? "bold" : "regular"} aria-hidden="true" />
                <span>{label}</span>
              </button>
            );
          })}
        </div>

        <div className="p-4 sm:p-5">
          {activeTab === "sample" && (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              {samples.map((sample) => {
                const selected = selectedSampleId === sample.id;
                return (
                  <button
                    key={sample.id}
                    type="button"
                    onClick={() => void handleRunAudit(sample.id)}
                    disabled={submitting}
                    className={`text-left rounded-md border p-3.5 transition-all cursor-pointer ${
                      selected
                        ? "border-[var(--accent-cobalt)] bg-[var(--accent-cobalt-soft)]/60"
                        : "border-[var(--border-crisp)] bg-[var(--surface-paper)] hover:border-[var(--border-strong)]"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-display font-semibold text-sm text-[var(--ink-primary)]">
                        {sample.label}
                      </span>
                      <span className="ui-badge rounded px-1.5 py-0.5 text-[10px] font-mono bg-[var(--surface-subtle)] text-[var(--ink-muted)] border border-[var(--border-crisp)]">
                        {sample.category.split(" ")[0]}
                      </span>
                    </div>
                    <p className="text-xs text-[var(--ink-muted)] mt-1.5 leading-relaxed">
                      {sample.description}
                    </p>
                  </button>
                );
              })}
            </div>
          )}

          {activeTab === "paste" && (
            <div className="space-y-3">
              <div>
                <label htmlFor="paste-label" className="block text-xs font-medium text-[var(--ink-secondary)] mb-1">
                  Page Label (optional)
                </label>
                <input
                  id="paste-label"
                  type="text"
                  value={pasteLabel}
                  onChange={(e) => setPasteLabel(e.target.value)}
                  placeholder="e.g. Pricing Page v2"
                  className="w-full sm:max-w-sm rounded-md border border-[var(--border-strong)] bg-[var(--surface-paper)] px-3 py-2 text-sm text-[var(--ink-primary)] placeholder:text-[var(--ink-muted)]"
                />
              </div>
              <div>
                <label htmlFor="paste-content" className="block text-xs font-medium text-[var(--ink-secondary)] mb-1">
                  HTML or Markdown Source (up to 30,000 characters)
                </label>
                <textarea
                  id="paste-content"
                  rows={7}
                  value={pasteContent}
                  onChange={(e) => setPasteContent(e.target.value)}
                  placeholder="# Product Name&#10;&#10;Paste full Markdown or raw HTML including any <script type='application/ld+json'> blocks..."
                  className="w-full rounded-md border border-[var(--border-strong)] bg-[var(--surface-paper)] px-3 py-2 text-sm font-mono text-[var(--ink-primary)] placeholder:text-[var(--ink-muted)]"
                />
              </div>
            </div>
          )}

          {activeTab === "url" && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              <div>
                <label htmlFor="target-url" className="block text-xs font-medium text-[var(--ink-secondary)] mb-1">
                  Public HTTPS URL
                </label>
                <input
                  id="target-url"
                  type="url"
                  value={targetUrl}
                  onChange={(e) => setTargetUrl(e.target.value)}
                  placeholder="https://example.com/pricing"
                  className="w-full rounded-md border border-[var(--border-strong)] bg-[var(--surface-paper)] px-3 py-2 text-sm font-mono text-[var(--ink-primary)] placeholder:text-[var(--ink-muted)]"
                />
                <p className="text-[11px] text-[var(--ink-muted)] mt-1">
                  Anti-SSRF enforced: HTTPS only, redirects blocked, private/loopback IPs denied, 512 KB cap.
                </p>
              </div>
              <div>
                <label htmlFor="url-label" className="block text-xs font-medium text-[var(--ink-secondary)] mb-1">
                  Page Label (optional)
                </label>
                <input
                  id="url-label"
                  type="text"
                  value={urlLabel}
                  onChange={(e) => setUrlLabel(e.target.value)}
                  placeholder="e.g. Competitor Benchmark"
                  className="w-full rounded-md border border-[var(--border-strong)] bg-[var(--surface-paper)] px-3 py-2 text-sm text-[var(--ink-primary)] placeholder:text-[var(--ink-muted)]"
                />
              </div>
            </div>
          )}

          {error && (
            <div
              role="alert"
              className="mt-3 flex items-start gap-2 rounded-md border border-[#fecaca] bg-[#fef2f2] px-3 py-2.5 text-sm text-[#991b1b]"
            >
              <WarningCircle size={18} weight="bold" className="shrink-0 mt-0.5" aria-hidden="true" />
              <span>{error}</span>
            </div>
          )}
        </div>
      </section>

      {loading ? (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5" aria-busy="true">
          <div className="lg:col-span-7 h-96 rounded-lg ui-panel animate-pulse bg-[var(--surface-subtle)]" />
          <div className="lg:col-span-5 space-y-4">
            <div className="h-56 rounded-lg ui-panel animate-pulse bg-[var(--surface-subtle)]" />
            <div className="h-64 rounded-lg ui-panel animate-pulse bg-[var(--surface-subtle)]" />
          </div>
        </div>
      ) : audit ? (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
          <div className="lg:col-span-7 min-w-0">
            <PassageHeatmap
              passages={audit.passages}
              activeQueryId={activeQueryId}
              highlightedPassageId={highlightedPassageId}
              selectedPassageId={selectedPassageId}
              onSelectPassage={handleSelectPassage}
            />
          </div>

          <div className="lg:col-span-5 space-y-5 min-w-0">
            <ScoreBreakdown
              originalScore={audit.original_score}
              rewrittenScore={audit.rewritten_score}
              coverageBefore={audit.coverage_before}
              coverageAfter={audit.coverage_after}
              subscoresBefore={audit.subscores_before}
              subscoresAfter={audit.subscores_after}
            />
            <QueryCitationMatrix
              matrix={audit.citation_matrix}
              activeQueryId={activeQueryId}
              onSelectQuery={(qid) => setActiveQueryId(qid)}
            />
            <JsonLdView findings={audit.json_ld_findings} />
          </div>
        </div>
      ) : null}
    </div>
  );
}
