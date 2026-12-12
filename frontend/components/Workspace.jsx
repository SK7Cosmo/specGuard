import { useEffect, useMemo, useRef, useState } from "react";
import { ActionForm, Badge, Empty, Field, Location, Ref, ReviewerFields, Select, SelectedBaseline, StageLink } from "./Elements";
import { activeBaseline, activeDetail, activeStage, baselineQuery, label, mayReviewReport, stages, verdictCounts, workspaceHref } from "./workflow.mjs";

const stageDescriptions = {
  overview: "Follow one pinned baseline from specification intake to reviewed evidence.",
  requirements: "Inspect the specification and its acceptance criteria against the pinned source.",
  traceability: "Inspect source mappings, coverage and static findings.",
  cases: "Review declared outcomes and deterministic boundary cases.",
  evidence: "Inspect imported test results, assertion reviews and artifact provenance.",
  verdicts: "Read criteria, verdict reasons and supporting observations.",
  history: "Reopen a baseline or export the backend audit record.",
  capabilities: "Inspect capability availability and the conditions that govern use.",
  "github-insights": "Explore public repository activity. GitHub metadata does not contribute to SpecGuard evidence or verdicts.",
};

const disabledCapabilities = [
  ["Protected audit operations", "D04, D08, D11, D12", "Audit records and mutations require reviewed authority, data handling and persistence controls."],
  ["Git and specification intake", "D01, D06, D11", "Repository selection is limited to pinned synthetic commits in the controlled verification workspace."],
  ["Live AI provider", "D01, D04, D08, D10, D11", "A dispatch requires consent to the exact sanitized bytes and endpoint for the current audit. Provider dispatch is disabled."],
];

function DisabledRunner({ runner }) {
  return <section className="panel" aria-labelledby="runner-title">
    <div className="row-title"><h2 id="runner-title">Isolated runner</h2><Badge value="unavailable" /></div>
    <p>Execution requires a single-use approval for the exact invocation, baseline, and isolation policy. Unverified cleanup blocks further attempts pending recovery.</p>
    <p id="runner-restrictions">Approvals, execution, and recovery are disabled pending review of {runner?.open_gates.join(", ") ?? "D03, D08, D09, D11"}.</p>
    {runner && <p>{runner.selection === "unstaged" ? "Stage a baseline to see its runner status."
      : runner.selection === "current" ? "Current audit baseline." : "Historical baseline."}</p>}
    {runner && <div className="actions">
      <button type="button" disabled aria-describedby="runner-restrictions">Approve invocation</button>
      <button type="button" disabled aria-describedby="runner-restrictions">Run tests</button>
      <button type="button" disabled aria-describedby="runner-restrictions">Cancel run</button>
      <button type="button" disabled aria-describedby="runner-restrictions">Recover runner</button>
    </div>}
  </section>;
}

function Capabilities({ data, model, busy, act, dispatch, readOnly, LocalAIPanel }) {
  const ai = data?.ai;
  const baseline = data?.audit?.baseline;
  const selection = baseline ? (data.current === baseline.id ? "current" : "historical") : "unstaged";
  const runner = data?.local_workflow && data.runner?.state === "unavailable"
    && data.runner.selection === selection && data.runner.baseline === (baseline?.id ?? null)
    && data.runner.commit === (baseline?.commit ?? null) ? data.runner : null;
  return <>
    <div className="feature-grid">{disabledCapabilities.slice(data?.local_workflow ? 2 : 0).map(([name, gates, message]) =>
      <section className="panel" key={name}><div className="row-title"><h2>{name}</h2><Badge value="unavailable" /></div>
        <p>{message}</p><p className="muted">Open conditions · {gates}</p></section>
    )}<DisabledRunner runner={runner} /></div>
    {LocalAIPanel && ai && <LocalAIPanel {...{ ai, model, busy, act, dispatch, readOnly }} />}
    {data?.local_workflow && !ai && <section className="panel"><h2>AI trace assistance</h2>
      <p>AI preview is disabled in this Local Engineering profile.</p>
    </section>}
    {!data?.local_workflow && ai && <section className="panel">
      <div className="row-title"><h2>Synthetic consent preview</h2><Badge value={ai.state} /></div>
      <p>Use fixture data to inspect consent binding. Transport stays disabled, so no provider proposals are available.</p>
      <ActionForm busy={busy} onSubmit={(form) => act("preview_ai", Object.fromEntries(form))}>
        <Select name="target_id" title="Criterion" options={model.criteriaOptions} />
        <Select name="artifact_id" title="Source excerpt" options={model.artifactOptions} />
        <button>Build preview</button>
      </ActionForm>
      {ai.preview && <div className="record">
        <dl className="facts">
          <Field name="Destination"><code>{ai.preview.endpoint}</code></Field>
          <Field name="Payload digest"><code>{ai.preview.digest}</code></Field>
          <Field name="Redacted classes">{ai.preview.redacted_classes.join(", ") || "None in this preview"}</Field>
        </dl>
        <pre>{ai.preview.payload}</pre>
        <div className="actions">
          {ai.state === "consent-approved" ?
            <button disabled={busy} onClick={() => act("consent_ai", { preview_id: ai.preview.id, action: "revoke" })}>Revoke consent</button>
            : ["approve", "decline"].map((action) => <button className={action === "decline" ? "secondary" : undefined}
              disabled={busy} key={action} onClick={() => act("consent_ai", { preview_id: ai.preview.id, action })}>{action === "approve" ? "Approve exact preview" : "Decline"}</button>)}
        </div>
      </div>}
    </section>}
    <section className="panel"><h2>Runner attempt history</h2>
      {data?.runner_history == null ? <Empty>Runner attempts and recovery status are unavailable in this profile.</Empty>
        : !data.runner_history.length ? <Empty>No runner events are recorded for this baseline.</Empty>
          : data.runner_history.map((event, index) => <dl className="record facts" key={index}>
            <Field name="Event"><Badge value={event.kind} /></Field>
            <Field name="Attempt"><code>{event.attempt_id}</code></Field>
            <Field name="Approval"><code>{event.approval_id}</code></Field>
            <Field name="Invocation binding"><code>{event.manifest_digest}</code></Field>
            <Field name="Actor">{event.principal}</Field>
            <Field name="Reason">{event.reason}</Field>
          </dl>)}
    </section>
  </>;
}

function Overview({ data }) {
  const audit = data?.audit;
  const counts = verdictCounts(audit?.criteria ?? []);
  return <>
    {audit ? <>
      <div className="metric-grid">
        <div><strong>{audit.requirements.length}</strong><span>Requirements</span></div>
        <div><strong>{audit.criteria.length}</strong><span>Criteria</span></div>
        <div><strong>{audit.reports.length}</strong><span>Imported reports</span></div>
      </div>
      <section className="panel">
        <div className="row-title"><h2>Baseline and coverage</h2><Badge value={audit.coverage.status} /></div>
        <dl className="facts">
          <Field name="Git tree"><code>{audit.baseline.tree}</code></Field>
          <Field name="Specification revision"><code>{data.specification.id}</code></Field>
          <Field name="Specification digest"><code>{audit.baseline.specification_digest}</code></Field>
        </dl>
        <p>{data.current === audit.baseline.id ? "Current synthetic workspace baseline." : "Historical synthetic baseline. Review controls are read-only."}</p>
        <div className="actions">{Object.entries(counts).map(([status, count]) =>
          <StageLink className="summary-link" stage="verdicts" key={status}><Badge value={status} /> <strong>{count}</strong></StageLink>
        )}</div>
      </section>
    </> : <section className="panel"><h2>Audit workspace</h2><Empty>{data
      ? "No pinned baseline yet. Open Requirements to stage a specification against a fixture commit."
      : "Audit data is unavailable in this profile. Browse the stages and capability conditions."}</Empty>
      <StageLink stage={data ? "requirements" : "capabilities"}>{data ? "Open specification intake" : "View capability conditions"}</StageLink>
    </section>}
  </>;
}

function SourceSpan({ item, title, readSource, busy }) {
  const [selected, setSelected] = useState({ page: item, offset: 0 });
  const { page, offset } = selected;
  if (page.source_status === "withheld") return <p className="muted">{title} withheld by source inspection.</p>;
  const start = item.location.start_byte + offset;
  const end = page.source_next === null ? item.location.end_byte : item.location.start_byte + page.source_next;
  function load(next) {
    readSource(item.id, next, (data) => setSelected({ page: data, offset: next }));
  }
  return <details><summary>{title}</summary>
    <p className="muted">Bytes {start}–{end} of {item.location.start_byte}–{item.location.end_byte}</p>
    <pre>{page.source}</pre>
    <div className="actions">
      {offset > 0 && <button className="secondary" disabled={busy} onClick={() => load(0)}>First page</button>}
      {page.source_next !== null && <button className="secondary" disabled={busy} onClick={() => load(page.source_next)}>Next page</button>}
    </div>
  </details>;
}

function structured(text) {
  try { return JSON.parse(text); }
  catch { return text; }
}

function RevisionProposals({ proposals, busy, act }) {
  return <section className="panel"><h2>Revision proposals</h2>
    {!proposals.length && <Empty>No revision proposals are recorded.</Empty>}
    {proposals.map((item) => <article key={item.id} className="record">
      <div className="row-title"><code>{item.commit}</code><Badge value={item.state} /></div>
      <dl className="facts">
        <Field name="Parent baseline"><code>{item.parent}</code></Field>
        <Field name="Proposed specification digest"><code>{item.digest}</code></Field>
        <Field name="Git pin">{label(item.availability)}</Field>
        {item.reviewer && <Field name="Decision">{item.classification ?? item.state} · {item.reviewer} · {item.rationale}</Field>}
      </dl>
      {item.state === "pending" && <ActionForm busy={busy} onSubmit={(form) => {
        const { lineage, ...fields } = Object.fromEntries(form);
        act("decide_revision", { ...fields, lineage: structured(lineage), proposal: item.id });
      }}>
        <Select name="classification" title="Change classification" optional
          options={["wording", "semantic", "replacement", "split", "retirement"].map((kind) => [kind, label(kind)])} />
        <label>Predecessor IDs and successor lists (JSON)<textarea name="lineage" defaultValue="{}" maxLength={4096} /></label>
        <ReviewerFields />
        <div className="actions">
          <button name="decision" value="approve" disabled={item.availability === "unavailable"}>Approve revision</button>
          <button name="decision" value="decline" className="secondary">Decline revision</button>
        </div>
      </ActionForm>}
    </article>)}
  </section>;
}

function Requirements({ data, detail, busy, stage, model, act, readOnly, readSource }) {
  return <>
    {data && <section className="panel"><h2>Specification intake</h2>
      <p>Select a pinned fixture revision and a Markdown or YAML v1 specification. A rejected submission preserves the current baseline.</p>
      <ActionForm busy={busy || readOnly} onSubmit={stage}>
        <div className="form-grid">
          <Select name="revision" title="Pinned Git commit" options={data.snapshots.map((commit) => [commit, commit])} />
          <Select name="format" title="Specification format" options={[["markdown", "Markdown"], ["yaml-v1", "YAML v1"]]} />
        </div>
        <label>Specification file<input name="content" type="file" required accept=".md,.markdown,.yaml,.yml" /></label>
        <button>{data.local_workflow && data.current ? "Propose revision" : "Stage baseline"}</button>
      </ActionForm>
    </section>}
    {data?.local_workflow && <RevisionProposals proposals={data.revision_proposals} busy={busy || readOnly} act={act} />}
    {data?.requirements?.length ? <section className="panel">
      <h2>Requirement DNA</h2>
      {data.requirements.map((requirement) => <details className="record" key={requirement.id}
        open={detail === requirement.id || requirement.criteria.some((item) => item.id === detail) || undefined}>
        <summary data-record-target={requirement.id}><code>{requirement.id}</code> <span>{requirement.feature || `${requirement.criteria.length} acceptance criteria`}</span></summary>
        <p className="source-text">{requirement.description ?? (requirement.source ? "Read the description in the source span." : "Description withheld")}</p>
        <p className="muted">Specification line {requirement.location.line} · bytes {requirement.location.start_byte}–{requirement.location.end_byte}</p>
        <SourceSpan item={requirement} title="Accepted requirement source" {...{ readSource, busy }} />
        {requirement.criteria.map((criterion) => <article className="subrecord" key={criterion.id}>
          <div className="row-title"><h3 data-record-target={criterion.id} tabIndex={-1}><code>{criterion.id}</code></h3><Badge value={model.verdicts.get(criterion.id)?.verdict} /></div>
          <p className="source-text">{criterion.expected ?? (criterion.source ? "Read the full expectation in the source span." : "Expectation withheld")}</p>
          <p className="muted">Revision {model.verdicts.get(criterion.id)?.criterion.revision} · line {criterion.location.line} · bytes {criterion.location.start_byte}–{criterion.location.end_byte}</p>
          <SourceSpan item={criterion} title="Accepted source span" {...{ readSource, busy }} />
          {model.verdicts.get(criterion.id)?.clarification && <p>
            Clarification required · {model.verdicts.get(criterion.id).clarification.reason} · {model.verdicts.get(criterion.id).clarification.reviewer} · {model.verdicts.get(criterion.id).clarification.rationale}
          </p>}
          {criterion.clarification_binding && !model.verdicts.get(criterion.id)?.clarification && <details key={criterion.clarification_binding}><summary>Record a clarification</summary>
            <ActionForm busy={busy} onSubmit={(form) => act("clarify_criterion", {
              ...Object.fromEntries(form), criterion_id: criterion.id, binding: criterion.clarification_binding,
            })}>
              <Select name="reason" title="Clarification reason" options={[["vague", "Vague"], ["compound", "Compound"]]} />
              <ReviewerFields /><button>Save clarification</button>
            </ActionForm>
          </details>}
          <Ref id={criterion.id} stage="verdicts" />
        </article>)}
      </details>)}
    </section> : <Empty>{data ? "No accepted specification is available." : "Specification intake and Git access are unavailable in this profile."}</Empty>}
  </>;
}

function Traceability({ data, model, busy, act }) {
  const { audit } = data;
  return <>
    <section className="panel"><div className="row-title"><h2>Static scope</h2><Badge value={audit.coverage.status} /></div>
      <p>Syntax-only observations and candidate links describe source structure. Runtime correctness requires admissible evidence.</p>
      {audit.coverage.notices.map((notice) => <p key={notice.id}><code>{notice.path ?? "Scope"}</code> · {label(notice.reason)}</p>)}
      {data.local_workflow && !!audit.coverage.notices.length && <ActionForm busy={busy} onSubmit={(form) => act("review_scope", Object.fromEntries(form))}>
        <Select name="criterion" title="Criterion affected by scope" options={model.criteriaOptions} />
        <Select name="notice" title="Scope notice" options={audit.coverage.notices.map((item) => [item.id, `${item.path ?? "Scope"} · ${label(item.reason)}`])} />
        <ReviewerFields /><button>Record scope dependency</button>
      </ActionForm>}
      {data.gaps.map((gap) => <p key={gap.requirement.object_id}><Ref id={gap.requirement.object_id} /> <Badge value={gap.state} /></p>)}
      <details><summary>Unmatched references ({data.unmatched_references.length})</summary>
        {!data.unmatched_references.length && <Empty>No indexed references fall outside the specification.</Empty>}
        <ul className="plain-list">{data.unmatched_references.map((item) => <li key={item.id}>
          <code>{item.reference}</code> · <Location span={item.span} />
        </li>)}</ul>
      </details>
      <details><summary>Indexed artifacts ({data.artifacts.length})</summary><ul className="plain-list">
        {data.artifacts.map((artifact) => <li key={artifact.id}><strong>{artifact.name ?? "Withheld"}</strong> · {label(artifact.kind)} · <Location span={artifact.span} /></li>)}
      </ul></details>
    </section>
    <section className="panel"><h2>Trace links</h2>
      {!audit.links.length && <Empty>No trace candidates or reviewed links.</Empty>}
      {audit.links.map((link) => <details className="record" key={link.id}>
        <summary><code>{link.target.object_id}</code> · {link.artifact.name ?? "Withheld"} <Badge value={link.state} /></summary>
        <p><Ref id={link.target.object_id} /> · <Location span={link.artifact.span} /></p>
        <p>{label(link.origin)} · {label(link.provenance)} · {label(link.artifact.kind)}</p>
        {link.signal_span && <p>Reference at <Location span={link.signal_span} /></p>}
        {link.reviewer && <p>Reviewed by {link.reviewer} · {link.rationale}</p>}
        {link.state === "candidate" && <ActionForm busy={busy} onSubmit={(form) => act("review_trace", {
          ...Object.fromEntries(form), link_id: link.id,
        })}><ReviewerFields /><div className="actions">
          <button name="decision" value="confirmed">Confirm link</button>
          <button className="secondary" name="decision" value="rejected">Reject link</button>
        </div></ActionForm>}
      </details>)}
      <details><summary>Add a manual link</summary>
        <ActionForm busy={busy} onSubmit={(form) => act("manual_trace", Object.fromEntries(form))}>
          <Select name="target" title="Requirement or criterion" options={model.targetOptions} />
          <Select name="artifact_id" title="Indexed artifact" options={model.artifactOptions} />
          <ReviewerFields /><button>Save confirmed link</button>
        </ActionForm>
      </details>
    </section>
    <section className="panel"><h2>Ghost findings</h2>
      {!audit.findings.length && <Empty>No recognized ghost patterns were found in the indexed scope.</Empty>}
      {audit.findings.map((finding) => <details className="record" key={finding.id}>
        <summary>{label(finding.rule)} <Badge value={finding.state} /></summary>
        <p><Location span={finding.span} /> · Deterministic rule candidate</p>
        {finding.reviewer && <p>Reviewed by {finding.reviewer} · {finding.rationale}</p>}
        {finding.state === "candidate" && <ActionForm busy={busy} onSubmit={(form) => act("dismiss_finding", {
          ...Object.fromEntries(form), finding_id: finding.id,
        })}><ReviewerFields /><button>Dismiss finding</button></ActionForm>}
      </details>)}
    </section>
  </>;
}

function Cases({ data, model, busy, act }) {
  return <>
    <section className="panel"><h2>Confirmed typed rules</h2>
      {data.local_workflow && <ActionForm busy={busy} onSubmit={(form) => {
        const { scoped, definition, ...fields } = Object.fromEntries(form);
        const [criterion, revision] = scoped.split(":");
        act("confirm_rule", { ...fields, criterion, criterion_revision: Number(revision), definition: structured(definition) });
      }}>
        <Select name="scoped" title="Criterion revision" options={data.audit.criteria.map(({ criterion }) =>
          [`${criterion.object_id}:${criterion.revision}`, `${criterion.object_id} · revision ${criterion.revision}`])} />
        <Select name="kind" title="Rule type" options={["numeric", "field", "combined-field", "workflow", "failure"].map((kind) => [kind, label(kind)])} />
        <label>Structured rule definition (JSON)<textarea name="definition" required maxLength={4096} /></label>
        <ReviewerFields /><button>Confirm rule and generate drafts</button>
      </ActionForm>}
      {!data.rules.length && <Empty>No confirmed rule is available for this specification.</Empty>}
      {data.rules.map((rule) => <details className="record" key={rule.revision.object_id}>
        <summary>{rule.kind} · <code>{rule.criterion.object_id}</code></summary>
        <p><Ref id={rule.criterion.object_id} /> · Reviewed by {rule.reviewer}</p>
        <p>{rule.rationale}</p><pre>{JSON.stringify(rule.definition, null, 2)}</pre>
      </details>)}
      {data.diagnostics.map((issue, index) => <p key={index}><Badge value={issue.code} /> {issue.condition}</p>)}
    </section>
    <section className="panel"><h2>Case review</h2>
      {!data.drafts.length && !data.audit.cases.length && <Empty>No applicable case with a declared expected outcome.</Empty>}
      {data.drafts.map((draft) => <details className="record" key={draft.revision.object_id}>
        <summary><code>{draft.criterion.object_id}</code> · {label(draft.condition)} <Badge value="draft" /></summary>
        <p><Ref id={draft.criterion.object_id} /> · Revision {draft.revision.revision}</p>
        <pre>{JSON.stringify(draft.inputs, null, 2)}</pre>
        <p>Declared outcome · {draft.expected}</p>
        <ActionForm busy={busy} onSubmit={(form) => {
          const { action, expected, ...review } = Object.fromEntries(form);
          act("case_decision", { ...review, action, case_id: draft.revision.object_id, ...(action === "edit" ? { expected } : {}) });
        }}>
          <ReviewerFields />
          <label>Edited expected outcome<input name="expected" defaultValue={draft.expected ?? ""} maxLength={4096} /></label>
          <div className="actions"><button name="action" value="edit" className="secondary">Save edit</button>
            <button name="action" value="approve">Approve saved draft</button></div>
        </ActionForm>
      </details>)}
      {data.audit.cases.map((item) => <details className="record" key={item.case.object_id}>
        <summary><code>{item.criterion.object_id}</code> · {item.expected} <Badge value="approved" /></summary>
        <p><Ref id={item.criterion.object_id} /> · Reviewed by {item.reviewer} · {item.rationale}</p>
        <p>Evidence status <Badge value={item.status} /></p>
        {item.test_links.map((link) => <p key={link.test.id}><Location span={link.test.span} /> · {link.test.name}</p>)}
        <ActionForm busy={busy} onSubmit={(form) => act("case_test", {
          ...Object.fromEntries(form), case_id: item.case.object_id,
        })}>
          <Select name="test_id" title="Indexed test" options={model.testOptions} />
          <ReviewerFields /><button>Link approved case to test</button>
        </ActionForm>
      </details>)}
    </section>
  </>;
}

function AssertionForm({ result, report, model, busy, act }) {
  const [testId, setTestId] = useState("");
  const test = model.tests.find((item) => item.id === testId);
  const assertions = test?.assertions ?? [];
  return <ActionForm busy={busy} onSubmit={(form) => {
    const { line, case_id, observed, ...values } = Object.fromEntries(form);
    act("review_assertion", { ...values, test_id: testId, line: Number(line),
      observed: observed || null, case_id: case_id || null, report_id: report.id, result_id: result.id });
  }}>
    <label>Indexed test<select value={testId} required onChange={(event) => setTestId(event.target.value)}>
      <option value="" disabled>Select…</option>
      {model.testOptions.map(([id, name]) => <option key={id} value={id}>{name}</option>)}
    </select></label>
    {test && <><p><Location span={test.span} /></p>
      {assertions.map((site, index) => <pre key={index}>Line {site.line} · {site.statement ?? "Assertion withheld"}</pre>)}
      <label>Assertion line<input type="number" name="line" min="1" required /></label></>}
    <Select name="criterion_id" title="Criterion" options={model.criteriaOptions} />
    <Select name="case_id" title="Approved case" optional options={model.approvedOptions} />
    <div className="form-grid">
      <Select name="relevance" title="Assertion relevance" options={["relevant", "irrelevant", "unverified"].map((item) => [item, label(item)])} />
      <Select name="observed" title="Observed assertion outcome" optional options={[["passed", "Passed"], ["failed", "Failed"]]} />
    </div>
    <label>Observation<input name="observation" required maxLength={400} /></label>
    <ReviewerFields /><button>Record assertion review</button>
  </ActionForm>;
}

function ReportResults({ report, reviews, detail, model, busy, act }) {
  const size = 20;
  const activeIndex = detail ? report.results.findIndex((result) => (reviews.get(result.id) ?? []).some((review) => review.id === detail)) : -1;
  const [page, setPage] = useState(Math.max(0, Math.floor(activeIndex / size)));
  const pages = Math.ceil(report.results.length / size);
  return <>
    {report.results.slice(page * size, (page + 1) * size).map((result) => <details className="subrecord" key={result.id}
      open={(reviews.get(result.id) ?? []).some((review) => review.id === detail) || undefined}>
      <summary>{result.identity_withheld ? "Test identity withheld" : `${result.classname} · ${result.name}`}
        <Badge value={`test ${result.outcome}`} /></summary>
      {(reviews.get(result.id) ?? []).map((review) => <article className="subrecord" key={review.id}>
        <p data-record-target={review.id} tabIndex={-1}><Ref id={review.review.criterion.object_id} /> · <Badge value={review.current_exclusion ?? "admissible observation"} /></p>
        <p>{review.review.reviewer} · {review.review.rationale}</p>
        <p>{review.review.observation} · {label(review.review.relevance)} · {label(review.review.observed)}</p>
        <Location span={review.assertion_span} />
      </article>)}
      {mayReviewReport(report) && !result.identity_withheld && <AssertionForm {...{ result, report, model, busy, act }} />}
    </details>)}
    {pages > 1 && <div className="actions">
      <button className="secondary" disabled={!page} onClick={() => setPage(page - 1)}>Previous results</button>
      <span>Result page {page + 1} of {pages}</span>
      <button className="secondary" disabled={page + 1 === pages} onClick={() => setPage(page + 1)}>Next results</button>
    </div>}
  </>;
}

function Evidence({ data, detail, model, busy, act, importReport }) {
  const reviews = new Map();
  const retryable = process.env.NEXT_PUBLIC_SPECGUARD_PROFILE === "local"
    ? (data.report_recovery ?? []).filter((attempt) => attempt.retry_available) : [];
  for (const review of data.audit.assessments) {
    const id = review.review.result_id;
    if (!reviews.has(id)) reviews.set(id, []);
    reviews.get(id).push(review);
  }
  return <>
    <section className="panel"><h2>Import JUnit XML</h2>
      <p>Reports up to 16 MiB are checked by the Evidence Vault. A passing test result requires assertion review before it can support a verdict.</p>
      <ActionForm busy={busy} onSubmit={importReport}>
        {process.env.NEXT_PUBLIC_SPECGUARD_PROFILE === "local" && retryable.length > 0 && <label>Report operation
          <select name="recovery" key={retryable.map((attempt) => attempt.reference).join(",")}
            defaultValue={retryable.length === 1 ? retryable[0].reference : ""} required>
            {retryable.length > 1 && <option value="" disabled>Choose an import</option>}
            {retryable.map((attempt) => <option value={attempt.reference} key={attempt.reference}>
              Retry {attempt.source} ({attempt.reference})</option>)}
            <option value="new">Start a new import</option>
          </select></label>}
        <label>JUnit report<input name="content" type="file" accept=".xml" required /></label>
        <button>Import report</button>
      </ActionForm>
    </section>
    {process.env.NEXT_PUBLIC_SPECGUARD_PROFILE === "local" && data.report_recovery?.length > 0 &&
      <section className="panel" aria-labelledby="report-recovery-title">
      <h2 id="report-recovery-title">Report import recovery</h2>
      {data.report_recovery.map((attempt) => <div className="record" key={attempt.reference}>
        <strong>{attempt.source}</strong> <Badge value={attempt.status === "recorded" ? "Result recorded" : "Incomplete"} />
        <p>{attempt.reason} {attempt.status === "incomplete" && (attempt.retry_available
          ? "Select the same JUnit file to retry this import." : "The original audit version is no longer available for retry.")}</p>
        <p className="muted">Import reference <code>{attempt.reference}</code></p>
      </div>)}
    </section>}
    <section className="panel"><h2>Reports and reviews</h2>
      {!data.audit.reports.length && <Empty>No JUnit reports have been imported.</Empty>}
      {data.audit.reports.map((report) => <details className="record" key={report.id}
        open={detail === report.id || data.audit.assessments.some((review) => review.id === detail && review.review.report_id === report.id) || undefined}>
        <summary>{report.source ?? "Import source withheld"} <Badge value={report.integrity} /> <Badge value={report.freshness} /></summary>
        <dl className="facts">
          <Field name="Report"><code>{report.id}</code></Field>
          <Field name="Provenance">{report.provenance} · {report.parser_version}</Field>
          <Field name={data.local_workflow ? "Receiving baseline commit" : "Pinned commit"}>
            <code>{(report.receiving_baseline ?? report.baseline).commit}</code>
          </Field>
          {data.local_workflow && <>
            <Field name="Origin status">{label(report.origin_status)}</Field>
            <Field name="Origin commit">{report.origin?.commit && <code>{report.origin.commit}</code>}</Field>
            <Field name="Origin acquisition">{report.origin?.acquisition_reference}</Field>
          </>}
          <Field name="Artifact digest"><code>{report.artifact_digest}</code></Field>
          <Field name="Imported at">{report.acquired_at}</Field>
        </dl>
        <ReportResults key={detail ?? "list"} {...{ report, reviews, detail, model, busy, act }} />
      </details>)}
    </section>
    <section className="panel"><h2>Import attempts</h2>
      {!data.audit.operations.length && <Empty>No import attempts recorded.</Empty>}
      {data.audit.operations.map((op, index) => <p className="record" key={index}>
        Attempt {op.attempt} · <Badge value={op.reason ?? "imported"} /> {op.line && `· Line ${op.line}`}
      </p>)}
    </section>
  </>;
}

function Verdicts({ data, detail, model }) {
  return <section className="panel"><h2>Criterion verdicts</h2>
    <p>Verdicts and requirement verification are calculated by the Evidence Vault.</p>
    {data.audit.requirements.map((item) => <article className="record" key={item.requirement.object_id}>
      <div className="row-title"><h3><Ref id={item.requirement.object_id} /></h3>
        <Badge value={item.verified ? "verified" : "not fully verified"} /></div>
      {item.criterion_ids.map((id) => {
        const verdict = model.verdicts.get(id);
        return <details className="subrecord" key={id} open={id === detail || undefined}>
          <summary data-record-target={id}><code>{id}</code> <Badge value={verdict.verdict} /></summary>
          <p className="source-text">{verdict.expected}</p>
          <ul>{verdict.reason_codes.map((reason) => <li key={reason}>{label(reason)}</li>)}</ul>
          {verdict.scope_notice_ids.map((notice) => {
            const scope = data.audit.coverage.notices.find((item) => item.id === notice);
            return <p key={notice}>{scope?.path} · {label(scope?.reason)}</p>;
          })}
          <p><Ref id={id} /> · Revision {verdict.criterion.revision}</p>
          <ul>{verdict.review_ids.map((id) => <li key={id}>
            <StageLink stage="evidence" detail={id}>{verdict.evidence_ids.includes(id) ? "Supporting observation" : "Excluded observation"} · <code>{id}</code></StageLink>
          </li>)}</ul>
        </details>;
      })}
    </article>)}
  </section>;
}

function History({ data, busy, reopen, exportAudit, act }) {
  return <>
    <section className="panel"><h2>Audit revisions</h2>
      <p>Reopening rechecks current artifact integrity and the evidence applicable to the selected baseline.{!data.local_workflow && " This workspace ends when the fixture process exits."}</p>
      {data.revisions.map((revision) => <article className="record" key={revision.id}>
        <div className="row-title"><code>{revision.commit}</code><Badge value={data.current === revision.id ? "current" : "historical"} /></div>
        <dl className="facts"><Field name="Baseline"><code>{revision.id}</code></Field>
          <Field name="Specification digest"><code>{revision.digest}</code></Field>
          {revision.availability && <Field name="Git pin">{label(revision.availability)}</Field>}</dl>
        <button className="secondary" disabled={busy || revision.availability === "unavailable"} onClick={() => reopen(revision.id)}>Reopen baseline</button>
      </article>)}
      <div className="actions"><button onClick={exportAudit} disabled={busy}>Download audit JSON</button>
        {!data.local_workflow && <button className="secondary" onClick={() => act("capture", {})} disabled={busy || data.audit.baseline.id !== data.current}>Capture current verdicts</button>}</div>
    </section>
    <section className="panel"><h2>Captured verdict history</h2>
      {!data.audit.verdict_history.length && <Empty>No snapshots of earlier verdicts.</Empty>}
      {data.audit.verdict_history.map((entry) => <details className="record" key={entry.id}>
        <summary><code>{entry.baseline.commit}</code> · Historical capture</summary>
        <p>Baseline <code>{entry.baseline.id}</code></p>
        {(entry.as_recorded?.criteria ?? entry.criteria).map((item) => <p key={item.criterion.object_id}>
          <code>{item.criterion.object_id}</code> · captured as {label(item.verdict)}
        </p>)}
        {entry.evaluation === "snapshot-unavailable" && <p>Current evaluation unavailable. Restore the recorded Git pin.</p>}
        {entry.evaluation === "revalidated" && entry.criteria.map((item) => <p key={item.criterion.object_id}>
          <code>{item.criterion.object_id}</code> · current evaluation for this baseline: {label(item.verdict)}
        </p>)}
      </details>)}
    </section>
  </>;
}

function deriveModel(data) {
  const requirements = data?.requirements ?? [];
  const options = (items) => items.map((item) => [item.id, item.id]);
  const criteriaOptions = options(requirements.flatMap((item) => item.criteria));
  const artifacts = data?.artifacts ?? [];
  const artifactOptions = (items) => items.map((item) => [item.id, `${item.name ?? "Withheld"} · ${item.span.source.path ?? "withheld"}:${item.span.line}`]);
  const tests = artifacts.filter((item) => ["python-test", "js-test"].includes(item.kind));
  return {
    criteriaOptions,
    targetOptions: [...options(requirements), ...criteriaOptions],
    artifactOptions: artifactOptions(artifacts),
    testOptions: artifactOptions(tests),
    approvedOptions: (data?.audit?.cases ?? []).map((item) => [item.case.object_id, `${item.criterion.object_id} · ${item.expected}`]),
    tests,
    verdicts: new Map((data?.audit?.criteria ?? []).map((item) => [item.criterion.object_id, item])),
  };
}

export default function Workspace({ profile, client: configuredClient, extras, session, LocalAIPanel, GitHubPanel }) {
  const [hash, setHash] = useState("");
  const [recordIntent, setRecordIntent] = useState(null);
  const [snapshot, setSnapshot] = useState(null);
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");
  const [failure, setFailure] = useState(null);
  const main = useRef(null);
  const pending = useRef(null);
  const sequence = useRef(0);
  const published = useRef(null);
  const grant = session?.grant ?? 0;
  const checkSession = session?.check;
  const localWorkflow = Boolean(grant);
  const client = !session || localWorkflow ? configuredClient : undefined;
  const requested = configuredClient ? activeBaseline(hash) : null;
  const invalidSelection = requested === undefined;
  const data = client && !invalidSelection && snapshot?.grant === grant && snapshot.selection === requested
    ? snapshot.view : null;
  const error = invalidSelection ? "Invalid baseline selection. Open the current baseline or use a valid baseline link."
    : failure?.selection === requested ? failure.message : "";
  const model = useMemo(() => deriveModel(data), [data]);
  const githubEnabled = Boolean(GitHubPanel);
  const stageId = activeStage(hash, githubEnabled);
  const insights = stageId === "github-insights";
  const detail = activeDetail(hash);
  const audit = data?.audit;
  const baseline = audit?.baseline.id ?? null;
  const historical = audit && baseline !== data.current;
  let viewState = "ready";
  if (invalidSelection) viewState = "invalid";
  else if (session?.busy || (client && !data && !error)) viewState = "loading";
  else if (!client) viewState = !session || session.state === "active" ? "profile-disabled" : session.state;
  else if (!data) viewState = "failed";
  const loading = viewState === "loading" || (client && busy && !invalidSelection);
  const badge = audit ? historical ? "historical baseline" : "staged baseline" : data ? "awaiting intake"
    : viewState === "profile-disabled" ? "audit unavailable" : null;

  function openRecord(href) {
    setRecordIntent({ href });
    if (window.location.hash !== href) window.location.hash = href;
  }

  function selectInLocation(selection, keepPrevious = false) {
    const current = window.location.hash;
    const next = workspaceHref(activeStage(current, githubEnabled), activeDetail(current), selection);
    if (keepPrevious) window.history.pushState(window.history.state, "", next);
    else window.history.replaceState(window.history.state, "", next);
    setHash(next);
  }

  function publish(view, selection, canChangeSelection = false) {
    const actual = view.audit?.baseline.id ?? null;
    if (selection && selection !== actual && !canChangeSelection) {
      throw new Error("The workspace returned a different baseline. Refresh and retry.");
    }
    if (actual !== selection) selectInLocation(actual);
    const next = { selection: actual, view, grant };
    published.current = next;
    setSnapshot(next);
  }

  async function run(operation, payload, done, receive) {
    const permitted = () => !session || session.isCurrent(grant);
    if (!client || !permitted()) return;
    const selection = activeBaseline(window.location.hash);
    if (selection === undefined || (operation === "view" && payload.baseline !== selection)) return;
    if (pending.current?.selection === selection && pending.current.grant === grant) return;
    const ticket = ++sequence.current;
    pending.current = { selection, grant };
    const isCurrent = () => permitted() && ticket === sequence.current && selection === activeBaseline(window.location.hash);
    setBusy(true);
    setFailure(null);
    setStatus("");
    try {
      const result = await client(operation, payload);
      if (!isCurrent()) return;
      if (receive) receive(result, selection);
      else publish(result, selection, operation === "stage" ||
        (operation === "apply" && payload.operation_name === "decide_revision"));
      if (done) setStatus(done);
      if (operation === "apply" && result.version === payload.version &&
          !["preview_ai", "consent_ai"].includes(payload.operation_name)) setStatus("Existing decision retained.");
      if (operation === "report" && result.version === payload.version) setStatus("Report already imported.");
    } catch (failure) {
      // A denial applies to the current grant even if the selection was superseded.
      if (failure.sessionDenied && session && permitted()) {
        session.deny();
        return;
      }
      if (isCurrent()) {
        if (failure.view?.audit?.baseline.id === selection) publish(failure.view, selection);
        const message = operation === "view" && selection
          ? `Could not open baseline ${selection}. ${failure.message}`
          : failure.message;
        setFailure({ selection, message });
      }
    } finally {
      if (ticket === sequence.current) {
        pending.current = null;
        setBusy(false);
      }
    }
  }

  function refresh(selection = requested) {
    return run("view", { baseline: selection }, "Workspace refreshed.");
  }

  function reopen(selection) {
    if (requested !== selection) selectInLocation(selection);
    else refresh(selection);
  }

  useEffect(() => {
    let previous;
    function changed() {
      const next = window.location.hash;
      const nextStage = activeStage(next, githubEnabled);
      if (previous === undefined || nextStage !== activeStage(previous, githubEnabled) ||
          (nextStage === "capabilities" && activeBaseline(next) !== activeBaseline(previous))) {
        checkSession?.();
      }
      if (previous !== next) setRecordIntent((intent) => intent?.href === next ? intent : null);
      previous = next;
      setHash(next);
    }
    function visible() {
      if (document.visibilityState === "visible") checkSession();
    }
    function restored(event) {
      if (event.persisted) checkSession();
    }
    changed();
    window.addEventListener("hashchange", changed);
    window.addEventListener("popstate", changed);
    if (checkSession) {
      document.addEventListener("visibilitychange", visible);
      window.addEventListener("pageshow", restored);
    }
    return () => {
      window.removeEventListener("hashchange", changed);
      window.removeEventListener("popstate", changed);
      document.removeEventListener("visibilitychange", visible);
      window.removeEventListener("pageshow", restored);
    };
  }, [checkSession, githubEnabled]);

  useEffect(() => {
    if (!client) {
      sequence.current += 1;
      pending.current = null;
      published.current = null;
      setSnapshot(null);
      setFailure(null);
      setStatus("");
      setBusy(false);
      return;
    }
    if (!invalidSelection && requested === activeBaseline(window.location.hash) &&
        (published.current?.selection !== requested || published.current?.grant !== grant)) {
      refresh(requested);
    }
  }, [client, requested, grant]);

  useEffect(() => {
    if (!recordIntent || recordIntent.href !== hash || hash !== window.location.hash) return;
    if (!data || (session && !session.isCurrent(grant))) {
      if (viewState !== "loading") setRecordIntent(null);
      return;
    }
    setRecordIntent(null);
    const target = main.current.querySelector(`[data-record-target="${CSS.escape(detail)}"]`);
    if (!target) return;
    // Reopen the resolved record if it was manually collapsed at the same URL.
    for (let parent = target.parentElement; parent !== main.current; parent = parent.parentElement) {
      if (parent instanceof HTMLDetailsElement) parent.open = true;
    }
    target.focus({ preventScroll: true });
    const { top, bottom } = target.getBoundingClientRect();
    if (top < 8 || bottom > window.innerHeight - 8) {
      target.scrollIntoView({ block: "center", inline: "nearest", behavior: "instant" });
    }
  }, [recordIntent, hash, data, detail, grant, session, viewState]);

  function act(operation, arguments_) {
    if (!historical && baseline === activeBaseline(window.location.hash)) {
      return run("apply", {
        operation_name: operation, arguments: arguments_, version: data.version, baseline,
      }, "Workspace updated.");
    }
  }

  const props = { data, model, detail, act, busy: busy || historical };
  let content;
  if (insights) content = <GitHubPanel session={session} />;
  else if (stageId === "overview") content = (data || viewState === "profile-disabled") && <Overview data={data} />;
  else if (stageId === "capabilities") content = viewState !== "loading" && <Capabilities {...props} LocalAIPanel={LocalAIPanel} readOnly={historical}
    dispatch={(previewId) => {
      if (!historical && baseline === activeBaseline(window.location.hash)) {
        run("ai-dispatch", { baseline, version: data.version, preview_id: previewId }, "AI result recorded.");
      }
    }} />;
  else if (stageId === "requirements") content = (data || viewState === "profile-disabled") && <Requirements key={baseline ?? "intake"} {...props} busy={busy}
    readOnly={historical} stage={(form) => {
      if (!historical && baseline === activeBaseline(window.location.hash)) {
        run("stage", { form, version: data.version, baseline }, data.local_workflow && baseline ? "Revision proposal submitted." : "Baseline staged.");
      }
    }}
    readSource={(object, offset, received) => run("source", { baseline, object, offset }, "", received)} />;
  else if (!audit) {
    if (data) content = <Empty>Stage a synthetic baseline in Requirements to open this view.</Empty>;
    else if (viewState === "profile-disabled") content = <Empty>Audit records are unavailable in this profile.</Empty>;
  }
  else if (stageId === "traceability") content = <Traceability {...props} />;
  else if (stageId === "cases") content = <Cases {...props} />;
  else if (stageId === "evidence") content = <Evidence key={baseline} {...props} importReport={(form) => {
    if (!historical && baseline === activeBaseline(window.location.hash)) {
      run("report", { form, version: data.version, baseline }, "JUnit report imported.");
    }
  }} />;
  else if (stageId === "verdicts") content = <Verdicts {...props} />;
  else content = <History {...props} busy={busy} reopen={reopen} exportAudit={() => run("export", { baseline },
    "Audit export downloaded. The workspace shows the exported snapshot.", (result, selection) => {
    publish(result.view, selection);
    const href = URL.createObjectURL(new Blob([result.export], { type: "application/json" }));
    try {
      const download = document.createElement("a");
      download.href = href;
      download.download = "specguard-audit.json";
      download.click();
    } finally {
      setTimeout(() => URL.revokeObjectURL(href), 1000);
    }
  })} />;

  return <SelectedBaseline.Provider value={{
    baseline: baseline ?? requested ?? null,
    localWorkflow,
    invalidQuery: invalidSelection ? baselineQuery(hash) : "",
    openRecord,
  }}><div className="workspace" onFocusCapture={() => setRecordIntent(null)}>
    <a className="skip" href="#workspace-content" onClick={(event) => {
      event.preventDefault();
      document.getElementById("workspace-content").focus();
    }}>Skip to workspace content</a>
    <aside className="sidebar">
      <div className="identity"><div className="brand-mark" aria-hidden="true">SG</div><div><strong>SpecGuard</strong><span>Audit workspace</span></div></div>
      <nav aria-label="Workspace views">{stages.map(([key, value]) =>
        <StageLink key={key} stage={key} aria-current={stageId === key ? "page" : undefined}>{value}</StageLink>
      )}{githubEnabled && <StageLink stage="github-insights" aria-current={insights ? "page" : undefined}>GitHub Insights</StageLink>}</nav>
      <p className="profile"><span className="profile-dot" aria-hidden="true" />{profile}</p>
    </aside>
    <main ref={main} id="workspace-content" tabIndex={-1}>
      <header className="page-header">
        <div className="row-title"><p className="eyebrow">{!insights && audit ? data.audit_id : profile}</p>
          {!insights && badge && <Badge value={badge} />}</div>
        <h1>{insights ? "GitHub Insights" : stages.find(([key]) => key === stageId)[1]}</h1>
        <p>{stageDescriptions[stageId]}</p>
        {!insights && audit && <dl className="baseline facts">
          <Field name="Pinned commit"><code>{audit.baseline.commit}</code></Field>
          <Field name="Baseline"><code>{audit.baseline.id}</code></Field>
          <Field name="Specification digest"><code>{audit.baseline.specification_digest}</code></Field>
        </dl>}
      </header>
      {!insights && (client || session) && <div className="workspace-status">
        <p role="status">{loading ? "Loading workspace…" : client ? status : stageId !== "overview" && session.message}</p>
        {error && <p role="alert">{error}</p>}
        <button className="secondary" disabled={loading || invalidSelection}
          onClick={checkSession ?? (() => refresh())}>Refresh workspace</button>
        {session && stageId !== "overview" && ["signed-out", "ended", "denied"].includes(viewState) &&
          <StageLink stage="overview">Start a local session</StageLink>}
        {error && requested !== null && !data && <button className="secondary" onClick={() => selectInLocation(null, true)}>Open current baseline</button>}
      </div>}
      {!insights && historical && <Empty>This baseline is open for inspection and export. Open the current baseline to record changes.</Empty>}
      {content}
      {stageId === "overview" && (session?.panel ?? extras)}
    </main>
  </div></SelectedBaseline.Provider>;
}
