import { useState } from "react";
import metrics from "../public/analytics/model-metrics.json";
import { filterActivity } from "./analytics.mjs";

export default function HostedAnalytics() {
  const [model, setModel] = useState("");
  const [effort, setEffort] = useState("");
  const supported = metrics.schema_name === "specguard-model-metrics" && metrics.schema_version === 2;
  const { counts, total } = filterActivity(metrics.timeline ?? [], { model, reasoning_effort: effort });
  const latestDate = metrics.timeline?.at(-1)?.date;
  return <section className="panel">
    <h2>Codex development activity</h2>
    <p>Counts come from the validated SpecGuard development ledger. SpecGuard runtime model activity is outside this report.</p>
    <p><a href="/development-analytics.html">Explore the dashboard</a></p>
    {supported ? <>
      <h3>Ledger snapshot</h3>
      <p>Latest recorded ledger date {latestDate ? <time dateTime={latestDate}>{latestDate}</time> : "unavailable"}.</p>
      <div className="metric-grid">
        <div><strong>{metrics.recorded_execution_count}</strong><span>Recorded executions</span></div>
        <div><strong>{metrics.known_platform_session_count}</strong><span>Known platform sessions</span></div>
        <div><strong>{metrics.missing_session_id_count}</strong><span>Records missing a session ID</span></div>
        <div><strong>{metrics.distinct_task_count}</strong><span>Distinct tasks</span></div>
        <div><strong>{metrics.contemporaneous_record_count}</strong><span>Contemporaneous records</span></div>
      </div>
      <details><summary>Recorded executions by development phase</summary>
        <dl className="facts">{metrics.phases.map((phase) =>
          <div key={phase.phase_id}><dt>{phase.display_name}</dt><dd>{phase.recorded_execution_count}</dd></div>
        )}</dl>
      </details>
    </> : <p>Development metrics are unavailable for this schema version.</p>}
    {supported && <details>
      <summary>Records by activity</summary>
      <p>Filter the recorded activity below. The ledger snapshot totals stay fixed.</p>
      <div className="form-grid">
        <label>Model<select aria-label="Model" value={model} onChange={event => setModel(event.target.value)}>
          <option value="">All models</option>
          {Object.keys(metrics.model_distribution).map(value => <option key={value}>{value}</option>)}
        </select></label>
        <label>Reasoning effort<select aria-label="Reasoning effort" value={effort} onChange={event => setEffort(event.target.value)}>
          <option value="">All effort levels</option>
          {Object.keys(metrics.reasoning_effort_distribution).map(value => <option key={value}>{value}</option>)}
        </select></label>
      </div>
      <p role="status">{total} matching records</p>
      {counts.length > 0 && <dl className="facts">
        {counts.map(([key, count]) => <div key={key}><dt>{key.replaceAll("_", " ")}</dt><dd>{count}</dd></div>)}
      </dl>}
    </details>}
  </section>;
}
