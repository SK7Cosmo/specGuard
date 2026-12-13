import { StageLink } from "./Elements";

const markdown = `## SG-R001
Account display name.
### SG-R001-AC01
Show the saved display name on the account page.`;

const yaml = `schema_version: 1
requirements:
  - id: SG-R001
    feature: Account
    type: functional
    description: Account display name.
    priority: P0
    acceptance_criteria:
      - id: SG-R001-AC01
        expected: Show the saved display name on the account page.
    verification_method: automated_test
    sources: []
    depends_on: []`;

export function SpecificationGuide() {
  return <section className="panel" aria-labelledby="prepare-specification">
    <h2 id="prepare-specification">Prepare a specification</h2>
    <p>Use a UTF-8 Markdown or YAML v1 file. Give each requirement a unique ID and each criterion a unique ID with the same requirement prefix. Write one observable expectation per criterion.</p>
    <div className="form-grid">
      <details><summary>Markdown example</summary>
        <p>Use level 2 headings for requirements and level 3 headings for their criteria. Put the description and expected behavior under their own headings.</p>
        <pre>{markdown}</pre>
      </details>
      <details><summary>YAML v1 example</summary>
        <p>Use the fields below with <code>schema_version: 1</code>. List any declared source references and dependencies, or use empty lists.</p>
        <pre>{yaml}</pre>
      </details>
    </div>
    <p>Intake checks syntax, IDs and required structure and reports the reason and line when available. Review wording and business coverage against the original specification. Use criterion clarification for vague or compound expectations. Business completeness requires your review.</p>
    <details><summary>Repository and analyzer scope</summary>
      <p>The operator profile supplies a local synthetic Git repository and a list of full pinned commits. Select one of those commits at intake.</p>
      <p>The analyzer indexes supported Python and FastAPI patterns, and JavaScript, TypeScript, JSX and TSX patterns for React and Next.js. It reads pinned source syntax for artifacts, trace candidates and possible stubs. Dynamic behavior, unsupported syntax and unindexed files can leave gaps. The Traceability view reports scope and notices.</p>
    </details>
  </section>;
}

export function PreparedSample({ sample, staged, busy, stageSample }) {
  return <section className="panel" aria-labelledby="prepared-sample">
    <h2 id="prepared-sample" tabIndex={-1}>{sample.title}</h2>
    <p>Explore a pinned synthetic FastAPI fixture. Review an omitted field, an observed status and a discount boundary with no report result.</p>
    {!staged && <div className="actions">
      <button type="button" onClick={stageSample} disabled={busy}>Stage sample audit</button>
    </div>}
    <details><summary>Inspect sample Markdown and pinned source</summary>
      <p>Git commit <code>{sample.revision}</code></p>
      <h3>Specification</h3><pre>{sample.specification}</pre>
      <h3>service.py</h3><pre>{sample.implementation}</pre>
      <h3>test_review.py</h3><pre>{sample.tests}</pre>
    </details>
    {staged && <ol className="plain-list">
      <li>Inspect the <StageLink stage="requirements">accepted requirements</StageLink> and <StageLink stage="traceability">source mappings</StageLink>.</li>
      <li>Open <StageLink stage="cases">Adversarial cases</StageLink> to confirm the sample rule and approve the discount boundary case.</li>
      <li><StageLink stage="evidence">Open the sample report workflow</StageLink> to import the authored JUnit XML and review its two assertions. The discount case stays unresolved without a result.</li>
      <li>Open <StageLink stage="verdicts">Verdicts</StageLink> to inspect the outcome and each supporting observation.</li>
    </ol>}
    <p className="muted">The sample report contains authored fixture outcomes. Native test execution is disabled.</p>
  </section>;
}

export function VerdictGuide() {
  return <p><strong>Verified</strong> means admissible evidence supports the criterion. <strong>Failed</strong> means admissible evidence shows a mismatch. <strong>Unresolved</strong> means the available evidence cannot establish either outcome. Review the listed reasons and any supporting or excluded observations.</p>;
}
