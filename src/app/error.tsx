"use client";

import { useEffect } from "react";
import { WarningCircle } from "@phosphor-icons/react";

export default function ErrorBoundary({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error("citabilitygraph_ui_error", error.message);
  }, [error]);

  return (
    <div className="ui-panel rounded-lg p-8 max-w-lg mx-auto my-12 text-center space-y-4">
      <div className="inline-flex h-10 w-10 items-center justify-center rounded-full bg-[#fef2f2] text-[#b91c1c]">
        <WarningCircle size={22} weight="bold" aria-hidden="true" />
      </div>
      <h1 className="font-display font-bold text-lg text-[var(--ink-primary)]">
        Something went wrong
      </h1>
      <p className="text-sm text-[var(--ink-muted)]">
        The audit view encountered an unexpected error. Retry the action or return to the main page.
      </p>
      <button
        type="button"
        onClick={reset}
        className="ui-btn inline-flex items-center rounded-md bg-[var(--ink-primary)] px-4 py-2 text-sm font-medium text-white cursor-pointer"
      >
        Try Again
      </button>
    </div>
  );
}
