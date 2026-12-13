import { useId, useState } from "react";
import sample from "./hosted-sample.json";
import { VerdictGuide } from "./AuditGuidance";
import { Badge, Empty, Field } from "./Elements";
import { label, verdictCounts } from "./workflow.mjs";

export default function HostedSample() {
  const heading = useId();
  const [selection, setSelection] = useState(sample.snapshots.length - 1);
  const snapshot = sample.snapshots[selection];
  const criteria = snapshot.criteria.map(([id, verdict, reason]) => ({ id, verdict, reason }));
  const counts = verdictCounts(criteria);
  const reviewed = snapshot.supporting_observations > 0;

  return <section className="panel" id="saved-sample" tabIndex={-1} aria-labelledby={heading}>
    <div className="row-title"><h2 id={heading}>{sample.title}</h2><Badge value="Static snapshots" /></div>
    <p>{sample.provenance} Hosted Demo displays saved records. Test execution, report import and live verification are unavailable here.</p>
    <label>Recorded audit state<select value={selection} onChange={(event) => setSelection(Number(event.target.value))}>
      {sample.snapshots.map((state, index) => <option key={state.label} value={index}>{state.label}</option>)}
    </select></label>

    <h3 className="sample-heading">Snapshot summary</h3>
    <div className="metric-grid">
      <div><strong>{sample.requirements.length}</strong><span>Total requirements</span></div>
      <div><strong>{snapshot.verified_requirements} of {sample.requirements.length}</strong><span>Requirements verified</span></div>
      <div><strong>{snapshot.reports}</strong><span>Imported reports</span></div>
      <div><strong>{snapshot.supporting_observations}</strong><span>Criteria with supporting observations</span></div>
    </div>
    <p className="actions">{Object.entries(counts).map(([verdict, count]) =>
      <span key={verdict}><Badge value={verdict} /> <strong>{count}</strong></span>
    )}</p>
    <VerdictGuide />
    <div className="actions">
      <a href="#sample-specification">Specification and traceability</a>
      <a href="#sample-case">Adversarial case</a>
      <a href="#sample-evidence">Report and observations</a>
      <a href="#sample-verdicts">Criterion verdicts</a>
    </div>

    <div className="record" id="sample-specification">
      <h3>Specification and traceability</h3>
      <dl className="facts">
        <Field name="Pinned commit"><code>{sample.commit}</code></Field>
        <Field name="Specification digest"><code>{sample.specification_digest}</code></Field>
        <Field name="Static analysis scope"><Badge value={sample.static_scope} /></Field>
      </dl>
      {sample.requirements.map((item) => <article className="subrecord" key={item.id} id={`sample-${item.id}`}>
        <h4><code>{item.id}</code> · {item.description}</h4>
        <p><a href={`#sample-verdict-${item.criterion}`}>{item.criterion}</a> · {item.expected}</p>
        <p className="muted">Pinned source <code>{item.source}</code></p>
      </article>)}
      <details><summary>Pinned implementation excerpts</summary>
        {sample.excerpts.map((excerpt) => <div key={excerpt.source}>
          <p><code>{excerpt.source}</code></p><pre>{excerpt.text}</pre>
        </div>)}
      </details>
    </div>

    <div className="record" id="sample-case">
      <h3>Adversarial case</h3>
      <p><a href={`#sample-verdict-${sample.case.criterion}`}>{sample.case.criterion}</a> checks the inclusive discount boundary.</p>
      <dl className="facts">
        <Field name="Input"><code>{JSON.stringify(sample.case.input)}</code></Field>
        <Field name="Expected outcome">{sample.case.expected}</Field>
        <Field name="Linked test"><code>{sample.case.test}</code> · <code>{sample.case.source}</code></Field>
        <Field name="Evidence status"><Badge value={sample.case.status} /></Field>
      </dl>
    </div>

    <div className="record" id="sample-evidence">
      <h3>Report and observations</h3>
      {snapshot.reports ? <>
        <p><code>{sample.report.filename}</code> · Origin <Badge value={sample.report.origin_status} /></p>
        {sample.report.results.map((result) => <article className="subrecord" key={result.test} id={`sample-review-${result.criterion}`}>
          <h4><code>{result.test}</code> · <Badge value={`test ${result.outcome}`} /></h4>
          <p><a href={`#sample-verdict-${result.criterion}`}>{result.criterion}</a> · <code>{result.source}</code></p>
          <pre>{result.assertion}</pre>
          <p>{reviewed ? result.observation : "Awaiting assertion review in this snapshot."}</p>
        </article>)}
      </> : <Empty>No reports had been imported in this snapshot.</Empty>}
    </div>

    <div className="record" id="sample-verdicts">
      <h3>Criterion verdicts</h3>
      <ul className="plain-list">
        {criteria.map(({ id, verdict, reason }) => {
          const requirement = sample.requirements.find((item) => item.criterion === id);
          return <li key={id} id={`sample-verdict-${id}`}>
            <a href={`#sample-${requirement.id}`}>{id}</a> <Badge value={verdict} /> · {label(reason)}
            {reviewed && sample.report.results.some((result) => result.criterion === id) &&
              <> · <a href={`#sample-review-${id}`}>Supporting observation</a></>}
          </li>;
        })}
      </ul>
    </div>
  </section>;
}
