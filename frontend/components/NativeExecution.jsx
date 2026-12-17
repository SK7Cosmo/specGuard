import { Badge, Field, StageLink } from "./Elements";
import { label } from "./workflow.mjs";

const availability = {
  ready: "Run the pinned Loan API pytest suite in a fresh local workspace. Review individual test assertions before they contribute to verdicts.",
  "profile-disabled": "Native execution requires an operator-configured Windows Loan API profile.",
  "different-revision": "Native execution is limited to the approved Loan API revision.",
  "historical-baseline": "Open the current baseline to start a new native run.",
};

const reasons = {
  cancelled: "The run was cancelled.",
  "timed-out": "The test process exceeded its time limit.",
  "worker-lease-expired": "The workstation stopped reporting progress before publishing evidence.",
  "worker-or-report-unavailable": "The test worker or its JUnit report could not be read.",
  "pytest-did-not-complete": "Pytest stopped before completing the reviewed suite.",
  "unexpected-test-inventory": "The report did not contain the complete reviewed test inventory.",
  "incomplete-test-outcomes": "The run contained skipped tests, execution errors, or an inconsistent exit status.",
  "evidence-publication-failed": "The native results could not be saved to the audit.",
  "baseline-changed": "The current baseline changed before evidence could be attached.",
  "log-limit": "The process exceeded the log size limit.",
};

export function nativeActive(runs) {
  return runs?.find((run) => run.status === "running" || run.status === "cancelling");
}

function downloadProcessLog(run) {
  const url = URL.createObjectURL(new Blob([run.log], { type: "text/plain;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = `${run.id}-process.log`;
  try {
    link.click();
  } finally {
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
}

export default function NativeExecution({ execution, busy, execute, download, feedback }) {
  const state = execution?.availability ?? "profile-disabled";
  const runs = execution?.runs ?? [];
  const active = nativeActive(runs);
  return <section className="panel" aria-labelledby="native-execution-title">
    <h2 id="native-execution-title">Native test execution</h2>
    <p>{availability[state]}</p>
    <div className="actions">
      {state === "ready" && <button type="button" disabled={busy || Boolean(active)}
        onClick={() => execute()}>Run Loan API tests</button>}
      {active && <button type="button" className="secondary" disabled={busy || active.status === "cancelling"}
        onClick={() => execute(active.id)}>Cancel native run</button>}
    </div>
    {feedback}
    {runs.length > 0 && <p role="status">
      {active?.status === "cancelling" ? "Stopping the test process."
        : active ? "Running the Loan API test suite and checking its JUnit output."
        : runs[0].status === "completed" ? "Native test execution completed."
        : `Native run ${label(runs[0].status)}.`}
    </p>}
    {runs.map((run) => <details className="record" key={run.id}>
      <summary><code>{run.id}</code> <Badge value={run.status} />
        {run.counts && ` · ${run.counts.passed} passed · ${run.counts.failed} failed`}
      </summary>
      {run.reason && <p>{reasons[run.reason] ?? label(run.reason)}</p>}
      <dl className="facts">
        <Field name="Provenance">Native Loan API pytest run</Field>
        <Field name="Repository revision"><code>{run.commit}</code></Field>
        <Field name="Started">{run.started_at}</Field>
        {run.duration_ms != null && <Field name="Duration">{(run.duration_ms / 1000).toFixed(2)} s</Field>}
        {run.exit_code != null && <Field name="Exit code">{run.exit_code}</Field>}
        {run.junit_digest && <Field name="JUnit SHA-256"><code>{run.junit_digest}</code></Field>}
      </dl>
      {(run.report_id || run.log) && <div className="actions">
        {run.report_id && <>
          <StageLink stage="evidence" detail={run.report_id}>Review native report</StageLink>
          <button type="button" className="secondary" disabled={busy} onClick={() => download(run.id)}>Download JUnit</button>
        </>}
        {run.log && <button type="button" className="secondary" onClick={() => downloadProcessLog(run)}>Download Process Log</button>}
      </div>}
      {run.log && <details className="subrecord"><summary>Process log</summary>
        <pre className="source-text">{run.log}</pre>
      </details>}
      {!run.log && run !== active && <p className="muted">No process log was retained for this run.</p>}
    </details>)}
  </section>;
}
