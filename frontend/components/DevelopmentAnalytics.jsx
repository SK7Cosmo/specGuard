import { useMemo, useState } from "react";
import {
  dailyActivity, dimensions, distribution, efforts, families, filterRecords, modelFamily, outcomes,
} from "./analytics.mjs";

const phaseEvidence = {
  understand: ["SG-01", "Established the problem, initial user and first audit target through discovery."],
  plan: ["SG-02", "Recorded the approved requirements baseline and acceptance verification plan."],
  design: ["SG-04R", "Established the lifecycle structure and component-level activation roadmap."],
  build: ["SG-SUB-04C", "Built a pinned synthetic Loan API package for a repeatable audit walkthrough."],
  test: ["SG-SUB-04D.R", "Independently reviewed and replayed the frozen end-to-end Loan API audit."],
  debug_improve: ["SG-P06-R01F2", "Independently closed workspace action-feedback and recovery findings."],
  deploy: ["SG-SUB-07", "The submission plan tracks Vercel deployment under SG-SUB-07."],
  automate: ["SG-SUB-05", "Added deterministic GitHub Actions checks, profile builds and evidence artifacts."],
};

const colors = {
  sol: "#27735a", astra: "#425d9a", luna: "#8b4979", unavailable: "#66726e",
  medium: "#367a68", high: "#385d91", xhigh: "#985830",
  complete: "#27735a", partial: "#985830", blocked: "#a04752",
  review: "#27735a", remediation: "#425d9a", implementation: "#68823d", testing: "#8b4979",
};
const phaseColors = ["#657d38", "#2b7967", "#367294", "#385d91", "#67529a", "#8b4979", "#68726e", "#955728"];
const coverageLabels = {
  session_id: "Platform session ID", phase_id: "Lifecycle phase", record_origin: "Record origin",
  duration_seconds: "Duration", input_tokens: "Input tokens", output_tokens: "Output tokens",
  resource_usage: "Resource consumption", ...dimensions, model: "Model label",
};
const pageSize = 12;

function label(value) {
  if (value === "xhigh") return "Extra high";
  if (value.startsWith("gpt-")) return value;
  const words = value.replaceAll("_", " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

function percent(count, total) {
  return total ? new Intl.NumberFormat("en", { style: "percent", maximumFractionDigits: 1 }).format(count / total) : "—";
}

function color(value) {
  return colors[value] ?? colors[modelFamily(value)];
}

function Bars({ items, total, onPick, active }) {
  if (!total) return <p className="empty">No executions match the current filters.</p>;
  return <ul className="analytics-bars">
    {items.map(([value, count]) => <li key={value}>
      <button type="button" className="analytics-bar" onClick={() => onPick(value)}
        disabled={count === 0 && active !== value} aria-pressed={active === value}>
        <span>{label(value)}</span>
        <span className="bar-amount">{count} <small>{percent(count, total)}</small></span>
        <span className="bar-track" aria-hidden="true">
          <span style={{ width: (count / total) * 100 + "%", background: color(value) }} />
        </span>
      </button>
    </li>)}
  </ul>;
}

function Matrix({ phases, grouped, view, values, counts, filters, setFilters }) {
  const peak = Math.max(1, ...counts.flatMap(row => row.map(([, count]) => count)));
  return <div className="analytics-scroll" tabIndex={0} role="region" aria-label="Scrollable phase comparison">
    <table className="analytics-matrix">
      <caption>Full ledger · select a count to filter the dashboard</caption>
      <thead><tr><th scope="col">Phase</th>{values.map(value => <th key={value} scope="col">{label(value)}</th>)}</tr></thead>
      <tbody>{phases.map((phase, index) => <tr key={phase.phase_id}>
        <th scope="row" style={{ "--phase-color": phaseColors[index] }}>{phase.display_name}</th>
        {counts[index].map(([value, count]) => {
          const active = filters.phase_id === phase.phase_id && filters[view] === value;
          return <td key={value}>
            {count ? <button type="button" aria-pressed={active}
              aria-label={phase.display_name + ", " + label(value) + ", " + count + " executions"}
              style={{ "--cell-color": color(value), "--strength": (10 + count / peak * 28) + "%" }}
              onClick={() => setFilters(active ? { ...filters, phase_id: "", [view]: "" } : {
                ...filters, phase_id: phase.phase_id, ...(grouped ? { family: "", model: "" } : {}), [view]: value,
              })}>{count}</button> : <span>0</span>}
          </td>;
        })}
      </tr>)}</tbody>
    </table>
  </div>;
}

function Timeline({ daily, selected, setSelected, onFilter, phase, annotationDate, annotationTask }) {
  const day = daily.find(entry => entry.date === selected) ?? daily.at(-1);
  if (!day) return <p className="empty">Choose a valid date range to see daily activity.</p>;
  const max = daily.reduce((peak, entry) => Math.max(peak, entry.count), 1);
  const cumulativeMax = daily.at(-1).cumulative || 1;
  return <>
    <div className="timeline-key"><span>Daily executions</span><span>Cumulative in date range</span></div>
    <div className="analytics-scroll timeline-scroll" aria-label="Scrollable timeline chart" role="region" tabIndex={0}>
      <div className="timeline-chart">
        {daily.map(entry => <div className="timeline-day" key={entry.date}>
          <button type="button" tabIndex={-1} title={entry.date + " · " + entry.count + " daily · " + entry.cumulative + " cumulative"}
            onClick={() => setSelected(entry.date)} data-active={day.date === entry.date}>
            <span style={{ height: (entry.count / max) * 100 + "%" }} />
            <i style={{ bottom: (entry.cumulative / cumulativeMax) * 100 + "%" }} />
          </button>
        </div>)}
      </div>
    </div>
    <div className="timeline-axis" aria-hidden="true"><span>{daily[0].date}</span><span>{daily.at(-1).date}</span></div>
    <div className="timeline-detail">
      <label>Inspect a day<select value={day.date} onChange={event => setSelected(event.target.value)}>
        {daily.map(entry => <option key={entry.date} value={entry.date}>{entry.date}</option>)}
      </select></label>
      <p role="status"><strong>{day.count}</strong> daily · <strong>{day.cumulative}</strong> cumulative</p>
      <button className="secondary" type="button" onClick={() => onFilter(day.date)}>Filter to this day</button>
    </div>
    {annotationDate && <p className="timeline-annotation">
      <strong>{annotationDate}</strong> · {annotationTask} · {phase} checkpoint appears in the ledger.
    </p>}
  </>;
}

export default function DevelopmentAnalytics({ metrics }) {
  const [filters, updateFilters] = useState({});
  const [modelView, setModelView] = useState("family");
  const [comparison, setComparison] = useState("model");
  const [selectedDate, setSelectedDate] = useState("");
  const [page, setPage] = useState(0);
  const { phases, timeline } = metrics;
  const first = timeline[0]?.date;
  const last = timeline.at(-1)?.date;
  const filtered = useMemo(() => filterRecords(timeline, filters), [timeline, filters]);
  const from = filters.from || first;
  const to = filters.to || last;
  const chartFrom = first && from > first ? from : first;
  const chartTo = last && to < last ? to : last;
  const daily = useMemo(() => dailyActivity(filtered, chartFrom, chartTo), [filtered, chartFrom, chartTo]);
  const phase = phases.find(item => item.phase_id === filters.phase_id);
  const phaseNames = Object.fromEntries(phases.map(item => [item.phase_id, item.display_name]));
  const modelLabels = [...new Set(timeline.map(row => row.model))].sort();
  const modelValues = modelView === "family" ? families : modelLabels;
  const matrixField = comparison === "model" ? modelView : "reasoning_effort";
  const matrixValues = comparison === "model" ? modelValues : [...new Set([...efforts, ...timeline.map(row => row.reasoning_effort)])];
  const matrixCounts = phases.map(item =>
    distribution(timeline.filter(row => row.phase_id === item.phase_id), matrixField, matrixValues));
  const review = filtered.filter(row => row.activity_type === "review" || row.activity_type === "remediation").length;
  const checkpointPhase = phase ?? phases.find(item => item.lifecycle_phase === "automate");
  const checkpointTask = phaseEvidence[checkpointPhase?.lifecycle_phase]?.[0];
  const checkpoint = filtered.find(row => row.task_id === checkpointTask);
  const pageCount = Math.ceil(filtered.length / pageSize);

  function setFilters(values) {
    updateFilters(values);
    setPage(0);
  }

  function pick(name, value) {
    setFilters({
      ...filters, ...(name === "model" || name === "family" ? { family: "", model: "" } : {}),
      [name]: filters[name] === value ? "" : value,
    });
  }

  return <>
    <nav className="analytics-nav" aria-label="Dashboard sections">
      <a href="#lifecycle">Lifecycle</a><a href="#analysis">Models &amp; effort</a>
      <a href="#timeline">Timeline</a><a href="#execution-explorer">Execution explorer</a>
      <a href="#methodology">Methodology</a>
    </nav>
    <section className="analytics-overview" aria-labelledby="snapshot">
      <h2 id="snapshot" className="analytics-sr">Ledger snapshot</h2>
      <dl className="analytics-kpis">
        <div><dt>Recorded executions</dt><dd>{metrics.recorded_execution_count}</dd></div>
        <div><dt>Distinct tasks</dt><dd>{metrics.distinct_task_count}</dd></div>
        <div><dt>Known platform sessions</dt><dd>{metrics.known_platform_session_count}</dd></div>
        <div><dt>Phases with records</dt><dd>{phases.filter(item => item.recorded_execution_count > 0).length}<small> / {phases.length} defined</small></dd></div>
        <div className="kpi-date"><dt>Recorded date range</dt><dd>{first ? <><time dateTime={first}>{first}</time><span> to </span><time dateTime={last}>{last}</time></> : "Unavailable"}</dd></div>
      </dl>
      <p className="muted">An execution is one ledger entry. A task can have several executions, and a platform session can span multiple executions or tasks. The session count deduplicates known IDs.</p>
    </section>

    <section id="lifecycle" className="panel analytics-panel">
      <h2>Development lifecycle</h2>
      <p className="muted">All phases are shown in canonical order. Select a phase to filter the charts, timeline and explorer.</p>
      <div className="phase-grid" role="group" aria-label="Filter to a lifecycle phase">
        {phases.map((item, index) => <button key={item.phase_id} type="button" className="phase-button"
          style={{ "--phase-color": phaseColors[index] }} aria-pressed={phase?.phase_id === item.phase_id}
          onClick={() => pick("phase_id", item.phase_id)}>
          <span>{item.display_name}</span><strong>{item.recorded_execution_count}</strong>
        </button>)}
      </div>
      {phase && <p className="phase-detail"><strong>{phase.display_name} · {phaseEvidence[phase.lifecycle_phase]?.[0]}</strong>
        <span>{phaseEvidence[phase.lifecycle_phase]?.[1] ?? "Checkpoint description unavailable."}</span></p>}
      <p className="muted">Milestone progression is unavailable in the execution ledger. Phases can overlap, including automation before deployment.</p>
    </section>

    <form className="panel analytics-panel analytics-filters" aria-labelledby="filter-title" onSubmit={event => event.preventDefault()}>
      <div className="row-title"><h2 id="filter-title">Dashboard filters</h2>
        <button type="button" className="secondary" onClick={() => { setFilters({}); setSelectedDate(""); }}>Reset filters</button>
      </div>
      <p className="muted">Filters apply to distributions, the timeline and execution explorer. The snapshot, lifecycle counts, comparison and metadata cover the full ledger.</p>
      <div className="analytics-filter-grid">
        <label>Task ID search<input type="search" value={filters.task ?? ""} onChange={event => setFilters({ ...filters, task: event.target.value })} placeholder="e.g. SG-SUB" /></label>
        {Object.entries(dimensions).map(([name, title]) => {
          const values = name === "phase_id" ? phases.map(item => item.phase_id)
            : [...new Set(timeline.map(row => row[name]))].sort();
          return <label key={name}>{title}<select value={filters[name] ?? ""}
            onChange={event => setFilters({ ...filters, ...(name === "model" ? { family: "" } : {}), [name]: event.target.value })}>
            <option value="">All</option>
            {values.map(value => <option value={value} key={value}>{phaseNames[value] ?? label(value)}</option>)}
          </select></label>;
        })}
        <label>Model family<select value={filters.family ?? ""} onChange={event => setFilters({ ...filters, model: "", family: event.target.value })}>
          <option value="">All</option>{families.map(value => <option key={value} value={value}>{label(value)}</option>)}
        </select></label>
        {["from", "to"].map(name => <label key={name}>{name === "from" ? "From date" : "Through date"}
          <input type="date" min={first} max={last} value={filters[name] ?? ""}
            onChange={event => setFilters({ ...filters, [name]: event.target.value })} />
        </label>)}
      </div>
      {from > to && <p role="alert">Choose a start date on or before the end date.</p>}
      <p className="filter-count" role="status"><strong>{filtered.length}</strong> of {metrics.recorded_execution_count} matching records</p>
    </form>

    <div className="analytics-two" id="analysis">
      <section className="panel analytics-panel">
        <div className="row-title"><h2>Model selection</h2>
          <label className="analytics-inline">Model view<select value={modelView} onChange={event => setModelView(event.target.value)}>
            <option value="family">Model family</option><option value="model">Recorded model labels</option>
          </select></label>
        </div>
        <Bars total={filtered.length} items={distribution(filtered, modelView, modelValues)}
          active={filters[modelView]} onPick={value => pick(modelView, value)} />
        <p className="muted">Shares count recorded executions. Token use, computational effort and cost are outside this calculation. Generic model labels retain their version uncertainty.</p>
      </section>
      <section className="panel analytics-panel">
        <h2>Reasoning effort</h2>
        <Bars total={filtered.length} items={distribution(filtered, "reasoning_effort", matrixField === "reasoning_effort" ? matrixValues : efforts)}
          active={filters.reasoning_effort} onPick={value => pick("reasoning_effort", value)} />
        <p className="muted">Effort is the recorded setting. Reasoning quality, performance and resource consumption are unmeasured.</p>
      </section>
    </div>

    <section className="panel analytics-panel">
      <div className="row-title"><h2>Phase comparison</h2>
        <label className="analytics-inline">Compare by<select value={comparison} onChange={event => setComparison(event.target.value)}>
          <option value="model">Model selection</option><option value="effort">Reasoning effort</option>
        </select></label>
      </div>
      <Matrix phases={phases} grouped={comparison === "model"} view={matrixField} values={matrixValues}
        counts={matrixCounts} filters={filters} setFilters={setFilters} />
    </section>

    <div className="analytics-two">
      <section className="panel analytics-panel">
        <h2>Engineering activity</h2>
        <p className="muted"><strong>{review} of {filtered.length}</strong> matching executions were review or remediation. The ledger counts recorded activity. Time spent, defect counts and software quality are unmeasured.</p>
        <Bars items={distribution(filtered, "activity_type", [...new Set(timeline.map(row => row.activity_type))].sort())
          .sort(([a, x], [b, y]) => y - x || a.localeCompare(b))} total={filtered.length}
          active={filters.activity_type} onPick={value => pick("activity_type", value)} />
      </section>
      <section className="panel analytics-panel">
        <h2>Recorded execution outcomes</h2>
        <p className="muted">Outcomes describe individual historical executions. Project completion, task success and acceptance coverage are outside this measure.</p>
        <Bars items={distribution(filtered, "completion_status", outcomes)} total={filtered.length}
          active={filters.completion_status} onPick={value => pick("completion_status", value)} />
      </section>
    </div>

    <section id="timeline" className="panel analytics-panel">
      <h2>Development timeline</h2>
      <p className="muted">Recorded executions per calendar date, including days with zero activity. Daily and cumulative series use separate scales. Choose a day to see exact counts.</p>
      <Timeline daily={daily} selected={selectedDate} setSelected={setSelectedDate}
        onFilter={date => setFilters({ ...filters, from: date, to: date })}
        phase={checkpointPhase?.display_name} annotationDate={checkpoint?.date} annotationTask={checkpointTask} />
    </section>

    <section id="execution-explorer" className="panel analytics-panel">
      <div className="row-title"><h2>Execution explorer</h2><a href="#filter-title">Edit dashboard filters</a></div>
      <p className="muted">Same-day rows follow the ledger’s deterministic sequence. Exact within-day chronology is unavailable.</p>
      {pageCount ? <>
        <div className="analytics-scroll" role="region" aria-label="Scrollable execution records" tabIndex={0}>
          <table className="analytics-table">
            <caption>{filtered.length} matching records</caption>
            <thead><tr><th scope="col">Task ID</th><th scope="col">Date</th>
              {Object.values(dimensions).map(title => <th scope="col" key={title}>{title}</th>)}</tr></thead>
            <tbody>{filtered.slice(page * pageSize, (page + 1) * pageSize).map(entry => <tr key={entry.sequence}>
              <th scope="row">{entry.task_id}</th><td><time dateTime={entry.date}>{entry.date}</time></td>
              {Object.keys(dimensions).map(key => <td key={key}>{phaseNames[entry[key]] ?? label(entry[key])}</td>)}
            </tr>)}</tbody>
          </table>
        </div>
        <div className="analytics-pagination">
          <button className="secondary" type="button" disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</button>
          <p role="status">Page {page + 1} of {pageCount}</p>
          <button className="secondary" type="button" disabled={page + 1 === pageCount} onClick={() => setPage(page + 1)}>Next</button>
        </div>
      </> : <p className="empty">No execution records match these filters. Adjust the filters or reset them.</p>}
    </section>

    <section id="methodology" className="panel analytics-panel">
      <h2>Metadata &amp; methodology</h2>
      <div className="analytics-two">
        <div>
          <p>The validated development ledger generates a sanitized schema v2 snapshot at build time. The published timeline omits identifiers for sessions and executions, request content and raw notes.</p>
          <p>Contemporaneous entries were recorded during the work. Retrospective entries were reconstructed later. This snapshot contains {metrics.contemporaneous_record_count} contemporaneous and {metrics.retrospective_record_count} retrospective entries.</p>
          <p>Model labels are trimmed, case-normalized and mapped only through verified aliases. Family grouping uses explicit Sol, Astra or Luna labels and marks ambiguous identities unavailable.</p>
          <p>{metrics.records_with_session_id_count} records carry a session ID and {metrics.missing_session_id_count} lack one. The sanitized timeline cannot provide a filtered distinct session count.</p>
          <p>Duration, input tokens, output tokens and resource consumption are unavailable when the ledger has no measurements. Monetary cost is unavailable. Historical partial and blocked outcomes remain in the ledger after later remediation.</p>
        </div>
        <table className="analytics-table analytics-coverage">
          <caption>Whole-ledger metadata coverage</caption>
          <thead><tr><th scope="col">Field</th><th scope="col">Available</th><th scope="col">Missing</th></tr></thead>
          <tbody>{Object.entries(metrics.metadata_completeness).map(([field, item]) => <tr key={field}>
            <th scope="row">{coverageLabels[field] ?? label(field)}</th>
            <td>{item.available_count ? percent(item.available_count, metrics.recorded_execution_count) : "Unavailable"}</td>
            <td>{item.missing_count}</td>
          </tr>)}
          <tr><th scope="row">Monetary cost</th><td>Unavailable</td><td>—</td></tr></tbody>
        </table>
      </div>
    </section>
  </>;
}
