"use client";

import type { ReactNode } from "react";
import { CheckCircle, EyeSlash, WarningCircle } from "@phosphor-icons/react";
import type { CitationStatus, PassageItem } from "@/lib/types";

interface PassageHeatmapProps {
  passages: PassageItem[];
  activeQueryId: string | null;
  highlightedPassageId: string | null;
  selectedPassageId: string | null;
  onSelectPassage: (passageId: string) => void;
}

const STATUS_META: Record<
  CitationStatus,
  {
    label: string;
    container: string;
    badge: string;
    icon: typeof CheckCircle;
  }
> = {
  cited: {
    label: "Cited",
    container: "bg-[#f4fbf8] border-[#a7f3d0]",
    badge: "bg-[#d1fae5] text-[#065f46] border-[#6ee7b7]",
    icon: CheckCircle,
  },
  partial: {
    label: "Partial",
    container: "bg-[#fffdf5] border-[#fde68a]",
    badge: "bg-[#fef3c7] text-[#92400e] border-[#fcd34d]",
    icon: WarningCircle,
  },
  invisible: {
    label: "Invisible",
    container: "bg-[#f8fafc] border-[#dde3ea]",
    badge: "bg-[#f1f5f9] text-[#475569] border-[#cbd5e1]",
    icon: EyeSlash,
  },
};

function renderTextWithFluffHighlights(text: string, fluffMatches: string[]): ReactNode {
  if (!fluffMatches.length) {
    return text;
  }
  const escaped = [...fluffMatches]
    .sort((a, b) => b.length - a.length)
    .map((phrase) => phrase.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const regex = new RegExp(`(\\b(?:${escaped.join("|")})\\b)`, "gi");
  const parts = text.split(regex);
  return parts.map((part, idx) => {
    const isFluff = fluffMatches.some((phrase) => phrase.toLowerCase() === part.toLowerCase());
    if (isFluff) {
      return (
        <mark key={`${part}-${idx}`} className="fluff-mark" title="Vague buzzword flagged for rewrite">
          {part}
        </mark>
      );
    }
    return <span key={idx}>{part}</span>;
  });
}

export function PassageHeatmap({
  passages,
  activeQueryId,
  highlightedPassageId,
  selectedPassageId,
  onSelectPassage,
}: PassageHeatmapProps) {
  const citedCount = passages.filter((p) => p.citation_status === "cited").length;
  const partialCount = passages.filter((p) => p.citation_status === "partial").length;
  const invisibleCount = passages.filter((p) => p.citation_status === "invisible").length;

  return (
    <section aria-label="Passage visibility heatmap" className="ui-panel rounded-lg overflow-hidden">
      <div className="px-4 sm:px-5 py-3.5 border-b border-[var(--border-crisp)] flex flex-wrap items-center justify-between gap-2 bg-[var(--surface-paper)]">
        <div className="min-w-0">
          <h2 className="font-display font-semibold text-base text-[var(--ink-primary)]">
            Passage Visibility Heatmap
          </h2>
          <p className="text-xs text-[var(--ink-muted)] mt-0.5">
            {activeQueryId
              ? `Highlighting match for simulated query ${activeQueryId.toUpperCase()}`
              : "Click any passage or simulated query to inspect retrieval alignment"}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-1.5 text-xs font-mono tabular-nums">
          <span className="ui-badge inline-flex items-center gap-1 rounded px-2 py-0.5 border bg-[#ecfdf5] text-[#065f46] border-[#a7f3d0]">
            Cited {citedCount}
          </span>
          <span className="ui-badge inline-flex items-center gap-1 rounded px-2 py-0.5 border bg-[#fffbeb] text-[#92400e] border-[#fde68a]">
            Partial {partialCount}
          </span>
          <span className="ui-badge inline-flex items-center gap-1 rounded px-2 py-0.5 border bg-[#f1f5f9] text-[#475569] border-[#cbd5e1]">
            Invisible {invisibleCount}
          </span>
        </div>
      </div>

      <div className="p-4 sm:p-5 space-y-3 bg-[var(--surface-canvas)]/50">
        {passages.length === 0 ? (
          <div className="rounded-md border border-dashed border-[var(--border-strong)] bg-[var(--surface-paper)] p-6 text-center text-sm text-[var(--ink-muted)]">
            No heading-scoped passages were parsed from this input.
          </div>
        ) : (
          passages.map((passage) => {
            const meta = STATUS_META[passage.citation_status] || STATUS_META.invisible;
            const StatusIcon = meta.icon;
            const isQueryHit = highlightedPassageId === passage.passage_id;
            const isSelected = selectedPassageId === passage.passage_id;

            return (
              <button
                key={passage.passage_id}
                type="button"
                onClick={() => onSelectPassage(passage.passage_id)}
                className={`w-full text-left rounded-md border p-4 transition-all cursor-pointer ${meta.container} ${
                  isQueryHit
                    ? "ring-2 ring-[var(--accent-cobalt)] border-[var(--accent-cobalt)] shadow-[var(--shadow-raised)]"
                    : isSelected
                      ? "ring-1 ring-[var(--ink-primary)] border-[var(--ink-primary)]"
                      : "hover:border-[var(--border-strong)]"
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                  <div className="flex items-center gap-2 min-w-0">
                    <span className="font-mono text-[11px] font-medium px-1.5 py-0.5 rounded bg-[var(--surface-paper)] border border-[var(--border-crisp)] text-[var(--ink-muted)] shrink-0 tabular-nums">
                      {passage.passage_id.toUpperCase()}
                    </span>
                    <h3 className="font-display font-semibold text-sm text-[var(--ink-primary)] break-words">
                      {passage.heading}
                    </h3>
                  </div>

                  <div className="flex items-center gap-1.5 shrink-0">
                    {isQueryHit && (
                      <span className="ui-badge inline-flex items-center rounded px-2 py-0.5 text-[11px] font-semibold bg-[var(--accent-cobalt)] text-white">
                        Match
                      </span>
                    )}
                    <span
                      className={`ui-badge inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[11px] font-medium ${meta.badge}`}
                    >
                      <StatusIcon size={12} weight="bold" aria-hidden="true" />
                      {meta.label}
                    </span>
                  </div>
                </div>

                <p className="text-sm leading-relaxed text-[var(--ink-secondary)] whitespace-pre-line break-words max-w-[75ch]">
                  {renderTextWithFluffHighlights(passage.text, passage.fluff_matches)}
                </p>

                <div className="mt-3 pt-2.5 border-t border-[var(--ink-primary)]/8 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] font-mono tabular-nums text-[var(--ink-muted)]">
                  <span>{passage.word_count} words</span>
                  <span>{passage.fact_count} fact(s)</span>
                  {passage.fluff_matches.length > 0 && (
                    <span className="text-[#92400e] font-medium">
                      {passage.fluff_matches.length} fluff term(s)
                    </span>
                  )}
                  {passage.has_orphan_opener && (
                    <span className="text-[#92400e] font-medium">
                      Orphan opener: &ldquo;{passage.orphan_trigger}&rdquo;
                    </span>
                  )}
                  {passage.cited_by_queries.length > 0 && (
                    <span className="text-[#065f46] font-medium">
                      Cited by {passage.cited_by_queries.map((q) => q.toUpperCase()).join(", ")}
                    </span>
                  )}
                  {passage.max_hybrid_score > 0 && (
                    <span className="ml-auto">peak {passage.max_hybrid_score.toFixed(2)}</span>
                  )}
                </div>
              </button>
            );
          })
        )}
      </div>
    </section>
  );
}
