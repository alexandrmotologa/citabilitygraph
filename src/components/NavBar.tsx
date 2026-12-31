"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ClockCounterClockwise, FileText, GitDiff, Graph } from "@phosphor-icons/react";

const NAV_ITEMS = [
  { href: "/", label: "Heatmap", shortLabel: "Heatmap", icon: FileText },
  { href: "/rewrite", label: "Rewrite Diff", shortLabel: "Diff", icon: GitDiff },
  { href: "/history", label: "History", shortLabel: "History", icon: ClockCounterClockwise },
];

export function NavBar() {
  const pathname = usePathname();

  return (
    <header className="sticky top-0 z-40 h-16 border-b border-[var(--border-crisp)] bg-[var(--surface-paper)]/95 backdrop-blur-sm">
      <div className="h-full max-w-[1400px] mx-auto px-3 sm:px-6 lg:px-8 flex items-center justify-between gap-2 sm:gap-3">
        <Link
          href="/"
          aria-label="citabilitygraph home"
          className="inline-flex items-center gap-2 text-[var(--ink-primary)] hover:opacity-90 transition-opacity shrink-0"
        >
          <span className="inline-flex h-8 w-8 items-center justify-center rounded-md bg-[var(--ink-primary)] text-white">
            <Graph size={18} weight="bold" aria-hidden="true" />
          </span>
          <span className="hidden sm:inline font-display font-bold tracking-tight text-[15px] whitespace-nowrap">
            citabilitygraph
          </span>
        </Link>

        <nav aria-label="Primary navigation" className="flex items-center gap-1">
          {NAV_ITEMS.map(({ href, label, shortLabel, icon: Icon }) => {
            const active = href === "/" ? pathname === "/" : pathname.startsWith(href);
            return (
              <Link
                key={href}
                href={href}
                aria-current={active ? "page" : undefined}
                className={`ui-tab inline-flex items-center gap-1.5 px-2.5 sm:px-3 py-1.5 rounded-md text-xs sm:text-sm font-medium transition-colors whitespace-nowrap shrink-0 ${
                  active
                    ? "bg-[var(--accent-cobalt-soft)] text-[var(--accent-cobalt)] border border-[#bfdbfe]"
                    : "text-[var(--ink-muted)] hover:text-[var(--ink-primary)] hover:bg-[var(--surface-subtle)] border border-transparent"
                }`}
              >
                <Icon size={15} weight={active ? "bold" : "regular"} aria-hidden="true" />
                <span className="sm:hidden">{shortLabel}</span>
                <span className="hidden sm:inline">{label}</span>
              </Link>
            );
          })}
        </nav>
      </div>
    </header>
  );
}
