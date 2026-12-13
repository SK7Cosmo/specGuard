import { useState } from "react";
import metrics from "../public/analytics/model-metrics.json";
import { filterActivity } from "./analytics.mjs";

export default function HostedAnalytics() {
  const [model, setModel] = useState("");
  const [effort, setEffort] = useState("");
  const supported = metrics.schema_name === "specguard-model-metrics" && metrics.schema_version === 2;
  const { counts, total } = filterActivity(metrics.timeline ?? [], { model, reasoning_effort: effort });
  return <section className="panel">
    <h2>Codex development activity</h2>
    <p>Counts come from the validated SpecGuard development ledger. SpecGuard runtime model activity is outside this report.</p>
    {supported ? <div className="metric-grid">
      <div><strong>{metrics.distinct_task_count}</strong><span>Distinct tasks</span></div>
      <div><strong>{metrics.contemporaneous_record_count}</strong><span>Contemporaneous records</span></div>
      <div><strong>{metrics.known_platform_session_count}</strong><span>Known sessions</span></div>
    </div> : <p>Development metrics are unavailable for this schema version.</p>}
    {supported && <details>
      <summary>Records by activity</summary>
      <div className="form-grid">
        <label>Model<select value={model} onChange={event => setModel(event.target.value)}>
          <option value="">All models</option>
          {Object.keys(metrics.model_distribution).map(value => <option key={value}>{value}</option>)}
        </select></label>
        <label>Reasoning effort<select value={effort} onChange={event => setEffort(event.target.value)}>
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
