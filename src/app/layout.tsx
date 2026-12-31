import type { Metadata } from "next";
import { Inter, JetBrains_Mono, Plus_Jakarta_Sans } from "next/font/google";
import "./globals.css";
import { NavBar } from "@/components/NavBar";

const plusJakarta = Plus_Jakarta_Sans({
  subsets: ["latin"],
  weight: ["500", "600", "700"],
  variable: "--font-jakarta",
  display: "swap",
});

const inter = Inter({
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  variable: "--font-inter",
  display: "swap",
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  variable: "--font-jetbrains",
  display: "swap",
});

export const metadata: Metadata = {
  title: "citabilitygraph | GEO Citability Auditor & Passage Heatmap",
  description:
    "Audit web pages and Markdown articles for AI answer-engine citability with a 6-query hybrid retrieval simulation, passage visibility heatmap, JSON-LD checker, and live Before-to-After rewrite re-scoring.",
  metadataBase: new URL("https://citabilitygraph.vercel.app"),
  openGraph: {
    title: "citabilitygraph | GEO Citability Auditor",
    description:
      "Passage visibility heatmap, 6 simulated buyer queries, JSON-LD validation, and verified Before-to-After rewrite deltas.",
    type: "website",
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html
      lang="en"
      className={`${plusJakarta.variable} ${inter.variable} ${jetbrainsMono.variable}`}
    >
      <body className="min-h-[100dvh] bg-[var(--surface-canvas)] text-[var(--ink-primary)] font-sans flex flex-col">
        <a
          href="#main-content"
          className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-md focus:bg-[var(--ink-primary)] focus:px-3 focus:py-2 focus:text-sm focus:font-medium focus:text-white"
        >
          Skip to main content
        </a>
        <NavBar />
        <main id="main-content" className="flex-1 w-full max-w-[1400px] mx-auto px-4 sm:px-6 lg:px-8 py-6">
          {children}
        </main>
        <footer className="border-t border-[var(--border-crisp)] bg-[var(--surface-paper)]">
          <div className="max-w-[1400px] mx-auto px-4 sm:px-6 lg:px-8 py-4 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2 text-xs text-[var(--ink-muted)]">
            <span>citabilitygraph · Deterministic GEO citability auditing engine</span>
            <span className="font-mono tabular-nums">Hybrid BM25 + 384d cosine · Zero fabricated proof</span>
          </div>
        </footer>
      </body>
    </html>
  );
}
