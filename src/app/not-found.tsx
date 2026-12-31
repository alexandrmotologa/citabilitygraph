import Link from "next/link";

export default function NotFound() {
  return (
    <div className="ui-panel rounded-lg p-10 max-w-lg mx-auto my-12 text-center space-y-4">
      <p className="font-mono text-xs text-[var(--ink-muted)]">404</p>
      <h1 className="font-display font-bold text-xl text-[var(--ink-primary)]">Page not found</h1>
      <p className="text-sm text-[var(--ink-muted)]">
        This route does not exist in citabilitygraph.
      </p>
      <Link
        href="/"
        className="ui-btn inline-flex items-center rounded-md bg-[var(--accent-cobalt)] px-4 py-2 text-sm font-medium text-white"
      >
        Return to Heatmap
      </Link>
    </div>
  );
}
