"use client";

import { SUBSCORE_LABELS } from "@/lib/api";
import type { SubscoresMap } from "@/lib/types";

interface ScoreBreakdownProps {
  originalScore: number;
  rewrittenScore: number;
  coverageBefore: number;
  coverageAfter: number;
  subscoresBefore: SubscoresMap;
  subscoresAfter?: SubscoresMap;
  showComparison?: boolean;
}

export function ScoreBreakdown({
  originalScore,
  rewrittenScore,
  coverageBefore,
  coverageAfter,
  subscoresBefore,
  subscoresAfter,
  showComparison = false,
}: ScoreBreakdownProps) {
  const delta = Math.round((rewrittenScore - originalScore) * 10) / 10;
  const keys = Object.keys(SUBSCORE_LABELS);

  return (
    <section aria-label="GEO citability score breakdown" className="ui-panel rounded-lg p-4 sm:p-5">
      <div className="flex flex-wrap items-baseline justify-between gap-3 pb-4 border-b border-[var(--border-crisp)]">
        <div>
          <p className="text-xs font-medium text-[var(--ink-muted)]">
            {showComparison ? "Verified Score Delta" : "Citability Score"}
          </p>
          <div className="flex items-baseline gap-2.5 mt-1 font-display tabular-nums">
            <span className="text-4xl font-bold tracking-tight text-[var(--ink-primary)]">
              {showComparison ? rewrittenScore.toFixed(1) : originalScore.toFixed(1)}
            </span>
            <span className="text-sm text-[var(--ink-muted)] font-mono">/ 100</span>
            {delta !== 0 && (
              <span
                className={`ui-badge inline-flex items-center rounded px-2 py-0.5 text-xs font-mono font-semibold border ${
                  delta > 0
                    ? "bg-[#ecfdf5] text-[#065f46] border-[#a7f3d0]"
                    : "bg-[#f1f5f9] text-[#475569] border-[#cbd5e1]"
                }`}
              >
                {delta > 0 ? `+${delta.toFixed(1)}` : delta.toFixed(1)} after rewrite
              </span>
            )}
          </div>
        </div>

        <div className="text-left sm:text-right font-mono tabular-nums">
          <p className="text-[11px] text-[var(--ink-muted)]">Query Coverage</p>
          <p className="text-sm font-semibold text-[var(--ink-primary)] mt-0.5">
            {coverageBefore.toFixed(0)}% → {coverageAfter.toFixed(0)}%
          </p>
        </div>
      </div>

      <div className="mt-4 space-y-3">
        {keys.map((key) => {
          const before = subscoresBefore[key] ?? { score: 0, max: 1 };
          const after = subscoresAfter?.[key];
          const pctBefore = Math.max(0, Math.min(100, (before.score / Math.max(1, before.max)) * 100));
          const pctAfter = after
            ? Math.max(0, Math.min(100, (after.score / Math.max(1, after.max)) * 100))
            : pctBefore;

          return (
            <div key={key} className="space-y-1.5">
              <div className="flex items-center justify-between gap-2 text-xs">
                <span className="font-medium text-[var(--ink-secondary)]">{SUBSCORE_LABELS[key]}</span>
                <span className="font-mono tabular-nums text-[var(--ink-muted)] whitespace-nowrap">
                  {showComparison && after ? (
                    <>
                      <span>{before.score.toFixed(1)}</span>
                      <span className="mx-1">→</span>
                      <span className="font-semibold text-[var(--ink-primary)]">
                        {after.score.toFixed(1)}
                      </span>
                      <span> / {before.max.toFixed(0)}</span>
                    </>
                  ) : (
                    <>
                      <span className="font-semibold text-[var(--ink-primary)]">
                        {before.score.toFixed(1)}
                      </span>
                      <span> / {before.max.toFixed(0)}</span>
                    </>
                  )}
                </span>
              </div>
              {showComparison && after ? (
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="w-10 text-[10px] font-mono text-[var(--ink-muted)] shrink-0">Before</span>
                    <div className="h-1.5 flex-1 rounded-full bg-[var(--surface-subtle)] overflow-hidden">
                      <div
                        className="h-full rounded-full bg-[var(--accent-cobalt)] transition-all duration-300"
                        style={{ width: `${pctBefore}%` }}
                      />
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="w-10 text-[10px] font-mono text-[var(--ink-muted)] shrink-0">After</span>
                    <div className="h-1.5 flex-1 rounded-full bg-[var(--surface-subtle)] overflow-hidden">
                      <div
                        className={`h-full rounded-full transition-all duration-300 ${
                          after.score > before.score
                            ? "bg-[#059669]"
                            : after.score < before.score
                              ? "bg-[#d97706]"
                              : "bg-[#64748b]"
                        }`}
                        style={{ width: `${pctAfter}%` }}
                      />
                    </div>
                  </div>
                </div>
              ) : (
                <div className="h-2 w-full rounded-full bg-[var(--surface-subtle)] overflow-hidden">
                  <div
                    className="h-full rounded-full bg-[var(--accent-cobalt)] transition-all duration-300"
                    style={{ width: `${pctBefore}%` }}
                  />
                </div>
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
}
