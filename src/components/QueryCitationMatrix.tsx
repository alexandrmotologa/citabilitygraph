"use client";

import { CheckCircle, EyeSlash, WarningCircle } from "@phosphor-icons/react";
import type { CitationMatrixRow, CitationStatus } from "@/lib/types";

interface QueryCitationMatrixProps {
  matrix: CitationMatrixRow[];
  activeQueryId: string | null;
  onSelectQuery: (queryId: string) => void;
}

const BADGE_STYLE: Record<CitationStatus, { label: string; cls: string; icon: typeof CheckCircle }> = {
  cited: {
    label: "Cited",
    cls: "bg-[#ecfdf5] text-[#065f46] border-[#a7f3d0]",
    icon: CheckCircle,
  },
  partial: {
    label: "Partial",
    cls: "bg-[#fffbeb] text-[#92400e] border-[#fde68a]",
    icon: WarningCircle,
  },
  invisible: {
    label: "Missed",
    cls: "bg-[#f1f5f9] text-[#475569] border-[#cbd5e1]",
    icon: EyeSlash,
  },
};

export function QueryCitationMatrix({
  matrix,
  activeQueryId,
  onSelectQuery,
}: QueryCitationMatrixProps) {
  return (
    <section aria-label="Simulated buyer query citation matrix" className="ui-panel rounded-lg overflow-hidden">
      <div className="px-4 sm:px-5 py-3.5 border-b border-[var(--border-crisp)] flex items-center justify-between gap-2">
        <h2 className="font-display font-semibold text-base text-[var(--ink-primary)]">
          6 Simulated Buyer Queries
        </h2>
        <span className="font-mono text-xs tabular-nums text-[var(--ink-muted)] whitespace-nowrap">
          {matrix.filter((row) => row.status === "cited").length}/{matrix.length} cited
        </span>
      </div>

      <div className="divide-y divide-[var(--border-crisp)]">
        {matrix.map((row) => {
          const isActive = activeQueryId === row.query_id;
          const badge = BADGE_STYLE[row.status] || BADGE_STYLE.invisible;
          const StatusIcon = badge.icon;

          return (
            <button
              key={row.query_id}
              type="button"
              onClick={() => onSelectQuery(row.query_id)}
              aria-pressed={isActive}
              className={`w-full text-left px-4 sm:px-5 py-3.5 transition-colors cursor-pointer ${
                isActive ? "bg-[var(--accent-cobalt-soft)]" : "hover:bg-[var(--surface-canvas)]"
              }`}
            >
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-1.5 mb-1">
                    <span className="font-mono text-[11px] font-semibold text-[var(--ink-muted)] tabular-nums">
                      {row.query_id.toUpperCase()}
                    </span>
                    <span className="text-[11px] text-[var(--ink-muted)] capitalize">
                      {row.intent}
                    </span>
                  </div>
                  <p className="text-sm font-medium text-[var(--ink-primary)] leading-snug break-words">
                    {row.text}
                  </p>
                </div>

                <div className="flex flex-col items-end gap-1 shrink-0">
                  <span
                    className={`ui-badge inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[11px] font-medium ${badge.cls}`}
                  >
                    <StatusIcon size={12} weight="bold" aria-hidden="true" />
                    {badge.label}
                  </span>
                  <span className="font-mono text-[11px] tabular-nums text-[var(--ink-muted)]">
                    {row.top_score.toFixed(2)}
                  </span>
                </div>
              </div>

              {isActive && row.ranked_passages.length > 0 && (
                <div className="mt-3 pt-2.5 border-t border-[#bfdbfe] space-y-1.5">
                  {row.ranked_passages.map((cand) => (
                    <div
                      key={cand.passage_id}
                      className="flex items-center justify-between gap-2 text-xs font-mono tabular-nums"
                    >
                      <span className="text-[var(--ink-secondary)] truncate">
                        {cand.passage_id.toUpperCase()} · {cand.heading}
                      </span>
                      <span className="text-[var(--ink-muted)] shrink-0">
                        H {cand.hybrid_score.toFixed(2)} · D {cand.dense_score.toFixed(2)} · B {cand.bm25_score.toFixed(2)}
                      </span>
                    </div>
                  ))}
                  {row.ranked_passages[0]?.overlap_tokens?.length > 0 && (
                    <p className="text-[11px] text-[var(--ink-muted)]">
                      Matched tokens: {row.ranked_passages[0].overlap_tokens.join(", ")}
                    </p>
                  )}
                </div>
              )}
            </button>
          );
        })}
      </div>
    </section>
  );
}
