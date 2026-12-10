import { Badge, Empty, Field } from "./Elements";

const dateFormat = new Intl.DateTimeFormat("en", {
  year: "numeric", month: "short", day: "numeric", timeZone: "UTC",
});
const numberFormat = new Intl.NumberFormat("en");
const shareFormat = new Intl.NumberFormat("en", { style: "percent", maximumFractionDigits: 1 });

const reasons = {
  "live-disabled": "Live GitHub access is disabled in this profile.",
  "repository-unavailable": "The configured public repository is unavailable.",
  "upstream-unavailable": "GitHub is currently unreachable or unavailable.",
  "rate-limited": "GitHub limited requests. Try again later.",
  "timeout": "GitHub did not respond in time.",
  "redirect": "GitHub returned a redirect. Check the configured repository name.",
  "invalid-response": "GitHub returned metadata that could not be displayed safely.",
  "busy": "A refresh is already in progress.",
  "cooldown": "Wait a few seconds before refreshing again.",
  "local-error": "Could not load metadata from the Local Engineering service.",
};

function GitHubLink({ url, children }) {
  return url ? <a href={url} rel="noreferrer" target="_blank">{children}</a> : children;
}

function DateLabel({ value }) {
  return value ? <time dateTime={value}>{dateFormat.format(new Date(value))} UTC</time> : <span>Date unavailable</span>;
}

function ListPanel({ title, items, empty, render }) {
  return <section className="panel">
    <h2>{title}</h2>
    {items.length ? <ul className="insights-list">{items.map(render)}</ul> : <Empty>{empty}</Empty>}
  </section>;
}

export function GitHubSnapshot({ snapshot }) {
  const { repository, commits, pulls, runs, languages } = snapshot;
  const total = languages.reduce((sum, row) => sum + row.bytes, 0);
  return <>
    <section className="panel insights-repository">
      <h2><GitHubLink url={repository.url}>{repository.name}</GitHubLink></h2>
      <p>{repository.description || "No repository description."}</p>
      <dl className="facts">
        <Field name="Default branch">{repository.default_branch ? <code>{repository.default_branch}</code> : null}</Field>
        <Field name="Stars">{numberFormat.format(repository.stars)}</Field>
        <Field name="Forks">{numberFormat.format(repository.forks)}</Field>
      </dl>
    </section>
    <div className="feature-grid">
      <ListPanel title="Recent commits" items={commits} empty="No commits are available." render={(row) =>
        <li key={row.url ?? row.sha}>
          <GitHubLink url={row.url}><code>{row.sha}</code></GitHubLink>
          <span className="muted"><DateLabel value={row.date} /></span>
        </li>
      } />
      <ListPanel title="Recent pull requests" items={pulls} empty="No recent pull requests." render={(row) =>
        <li key={row.number}>
          <GitHubLink url={row.url}>#{row.number} {row.title}</GitHubLink>
          <Badge value={row.status} />
        </li>
      } />
      <ListPanel title="Recent workflow runs" items={runs} empty="No recent GitHub Actions runs." render={(row) =>
        <li key={row.id}>
          <div>
            <GitHubLink url={row.url}>{row.name || "Workflow run"} #{row.id}</GitHubLink>
            <div className="muted"><DateLabel value={row.date} /></div>
          </div>
          <Badge value={row.conclusion ?? row.status} />
        </li>
      } />
      <ListPanel title="Languages by bytes" items={languages} empty="No language data is available." render={(row, index) => {
        const share = total ? row.bytes / total : 0;
        return <li className="insights-language" key={index}>
          <div><span>{row.name}</span><span>{shareFormat.format(share)}</span></div>
          <meter min={0} max={1} value={share} aria-label={row.name} />
        </li>;
      }} />
    </div>
  </>;
}

export function GitHubStatus({ result, busy, refresh }) {
  const reason = reasons[result?.reason];
  const status = busy ? "Loading GitHub metadata…" : reason ?? (result?.snapshot ? "GitHub metadata loaded." : "");
  return <section className="panel" aria-label="GitHub metadata status">
    <div className="row-title">
      <div>
        {result?.state === "stale" && <Badge value="stale" />}
        {result?.state === "error" && <Badge value="error" />}
        {result?.state === "unavailable" && <Badge value="unavailable" />}
        <p role="status">{status}</p>
        {result?.fetched_at && <p className="muted">Last successful load <time dateTime={result.fetched_at}>{result.fetched_at.replace("T", " ").replace("Z", " UTC")}</time></p>}
        {!result?.snapshot && result?.repository && <p>{result.repository}</p>}
      </div>
      <button type="button" className="secondary" disabled={busy} onClick={refresh}>Refresh GitHub metadata</button>
    </div>
  </section>;
}
