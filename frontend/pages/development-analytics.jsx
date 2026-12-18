import Head from "next/head";
import { useEffect, useState } from "react";
import DevelopmentAnalytics from "../components/DevelopmentAnalytics";
import { supportedMetrics } from "../components/analytics.mjs";

export default function DevelopmentAnalyticsPage() {
  const [metrics, setMetrics] = useState(undefined);

  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      try {
        const response = await fetch("/analytics/model-metrics.json", { signal: controller.signal });
        if (!response.ok) throw new Error("Analytics asset unavailable");
        const data = await response.json();
        if (!controller.signal.aborted) setMetrics(supportedMetrics(data) ? data : null);
      } catch {
        if (!controller.signal.aborted) setMetrics(null);
      }
    }
    load();
    return () => controller.abort();
  }, []);

  return <>
    <Head>
      <title>Codex Development Analytics · SpecGuard</title>
      <meta name="description" content="Explore SpecGuard’s recorded Codex development activity across the development lifecycle." />
    </Head>
    <a className="skip" href="#analytics-content">Skip to analytics content</a>
    <header className="analytics-top">
      <div><span className="brand-mark" aria-hidden="true">SG</span><strong>SpecGuard</strong></div>
      <a href="/">{process.env.NEXT_PUBLIC_SPECGUARD_SHOWCASE === "1" ? "Back to SpecGuard showcase" : "Back to audit workspace"}</a>
    </header>
    <main id="analytics-content" className="analytics" tabIndex={-1}>
      <header className="analytics-hero">
        <h1>Codex Development Analytics</h1>
        <p>Explore how SpecGuard was built through its recorded Codex development activity.</p>
        <p className="analytics-scope">This ledger covers Codex development. SpecGuard’s Groq-hosted runtime inference is outside its scope.</p>
      </header>
      {metrics ? <DevelopmentAnalytics metrics={metrics} /> : <p className="panel" role="status">
        {metrics === undefined ? "Loading development analytics…" : "Development analytics are unavailable. Reload to try again."}
      </p>}
    </main>
  </>;
}
