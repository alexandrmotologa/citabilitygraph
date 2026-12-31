"use client";

import { CheckCircle, WarningCircle } from "@phosphor-icons/react";
import type { JsonLdFindings } from "@/lib/types";

interface JsonLdViewProps {
  findings: JsonLdFindings;
}

export function JsonLdView({ findings }: JsonLdViewProps) {
  const isHealthy = findings.valid_blocks > 0 && findings.invalid_blocks === 0;

  return (
    <section aria-label="JSON-LD schema diagnostics" className="ui-panel rounded-lg p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-[var(--border-crisp)]">
        <h2 className="font-display font-semibold text-base text-[var(--ink-primary)]">
          JSON-LD Entity Check
        </h2>
        <span
          className={`ui-badge inline-flex items-center gap-1 rounded border px-2 py-0.5 text-xs font-medium ${
            isHealthy
              ? "bg-[#ecfdf5] text-[#065f46] border-[#a7f3d0]"
              : "bg-[#fffbeb] text-[#92400e] border-[#fde68a]"
          }`}
        >
          {isHealthy ? (
            <CheckCircle size={13} weight="bold" aria-hidden="true" />
          ) : (
            <WarningCircle size={13} weight="bold" aria-hidden="true" />
          )}
          {isHealthy ? `${findings.valid_blocks} valid` : findings.blocks_found === 0 ? "Missing" : "Needs fix"}
        </span>
      </div>

      <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-2.5 text-xs">
        <div>
          <dt className="text-[var(--ink-muted)]">Detected Types</dt>
          <dd className="font-mono text-[var(--ink-primary)] mt-0.5 break-words">
            {findings.detected_types.length > 0 ? findings.detected_types.join(", ") : "None"}
          </dd>
        </div>
        <div>
          <dt className="text-[var(--ink-muted)]">Freshness Date</dt>
          <dd className="font-mono tabular-nums text-[var(--ink-primary)] mt-0.5">
            {findings.date_value || "Missing"}
          </dd>
        </div>
        <div>
          <dt className="text-[var(--ink-muted)]">Author / Publisher</dt>
          <dd className="text-[var(--ink-primary)] mt-0.5 break-words">
            {findings.author_value || "Missing"}
          </dd>
        </div>
        <div>
          <dt className="text-[var(--ink-muted)]">Invalid Blocks</dt>
          <dd className="font-mono tabular-nums text-[var(--ink-primary)] mt-0.5">
            {findings.invalid_blocks}
          </dd>
        </div>
      </dl>

      {findings.errors.length > 0 && (
        <ul className="mt-3 space-y-1 text-xs text-[#991b1b] bg-[#fef2f2] border border-[#fecaca] rounded-md p-2.5">
          {findings.errors.map((err, idx) => (
            <li key={idx}>{err}</li>
          ))}
        </ul>
      )}

      {findings.recommendations.length > 0 && (
        <ul className="mt-3 space-y-1.5 text-xs text-[var(--ink-secondary)]">
          {findings.recommendations.map((rec, idx) => (
            <li key={idx} className="flex items-start gap-2">
              <span className="mt-1.5 h-1.5 w-1.5 rounded-full bg-[var(--accent-cobalt)] shrink-0" />
              <span>{rec}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
