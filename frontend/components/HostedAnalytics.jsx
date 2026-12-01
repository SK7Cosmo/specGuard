import metrics from "../public/analytics/model-metrics.json";

export default function HostedAnalytics() {
  const supported = metrics.schema_name === "specguard-model-metrics" && metrics.schema_version === 2;
  const counts = Object.entries(metrics.activity_type_distribution ?? {});
  return <section className="panel">
    <h2>Codex development activity</h2>
    <p>Counts come from the validated SpecGuard development ledger. SpecGuard runtime model activity is outside this report.</p>
    {supported ? <div className="metric-grid">
      <div><strong>{metrics.distinct_task_count}</strong><span>Distinct tasks</span></div>
      <div><strong>{metrics.contemporaneous_record_count}</strong><span>Contemporaneous records</span></div>
      <div><strong>{metrics.known_platform_session_count}</strong><span>Known sessions</span></div>
    </div> : <p>Development metrics are unavailable for this schema version.</p>}
    {supported && <details><summary>Records by activity</summary><dl className="facts">
      {counts.map(([key, count]) => <div key={key}><dt>{key.replaceAll("_", " ")}</dt><dd>{count}</dd></div>)}
    </dl></details>}
  </section>;
}
