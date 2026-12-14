import { ActionForm, Badge, Field, Ref, Select } from "./Elements";
import { label } from "./workflow.mjs";

const transportLabels = {
  gated: "Gated",
  "httpx-mock": "In-process fixture",
  "groq-https": "Pinned Groq HTTPS",
  "groq-https-standard": "Groq HTTPS",
};
const modeDescriptions = {
  disabled: "AI preview and dispatch are unavailable in this view.",
  gated: "You can preview and approve the exact request. Live provider dispatch is gated.",
  "httpx-mock": "Suggestions come from an in-process fixture. No request leaves SpecGuard.",
  "groq-https-standard": "Only the approved synthetic qualification preview can be sent to Groq.",
};
const dispatchLabels = {
  "httpx-mock": "Get fixture suggestions",
  "groq-https-standard": "Send approved request to Groq",
};

export default function LocalAI({ ai, model, busy, act, dispatch, readOnly }) {
  const preview = ai.preview;
  const dispatchLabel = dispatchLabels[ai.mode];
  const consent = (action) => act("consent_ai", { preview_id: preview.id, action });
  return <section className="panel">
    <div className="row-title"><h2>AI trace assistance</h2><Badge value={ai.state} /></div>
    <p>{modeDescriptions[ai.mode]}</p>
    {ai.enabled && <ActionForm busy={busy} onSubmit={(form) => act("preview_ai", Object.fromEntries(form))}>
      <Select name="target_id" title="Trace target" options={model.targetOptions} />
      <Select name="artifact_id" title="Source excerpt" options={model.artifactOptions} />
      <button>Build Groq preview</button>
    </ActionForm>}
    {preview && <div className="record">
      <dl className="facts">
        <Field name="Destination"><code>{preview.endpoint}</code></Field>
        <Field name="Model"><code>{preview.model}</code></Field>
        <Field name="Audit scope">{ai.source_scope || "Unclassified"}</Field>
        <Field name="Payload digest"><code>{preview.digest}</code></Field>
        <Field name="Redacted classes">{preview.redacted_classes.join(", ") || "None"}</Field>
      </dl>
      <h3>Exact request body</h3>
      <pre>{preview.payload}</pre>
      <div className="actions">
        {ai.state === "preview-built" && <>
          <button disabled={busy} onClick={() => consent("approve")}>Approve exact preview</button>
          <button disabled={busy} className="secondary" onClick={() => consent("decline")}>Decline</button>
        </>}
        {ai.state === "consent-approved" && <button disabled={busy} onClick={() => consent("revoke")}>Revoke consent</button>}
        {dispatchLabel && ai.dispatch_available && ai.state === "consent-approved" &&
          <button disabled={busy} onClick={() => dispatch(preview.id)}>{dispatchLabel}</button>}
      </div>
    </div>}
    {ai.attempts.map((attempt) => <article key={attempt.id} className="record">
      <div className="row-title"><h3>Consent and request record</h3><Badge value={attempt.status} /></div>
      <dl className="facts">
        <Field name="Payload digest"><code>{attempt.payload_digest}</code></Field>
        <Field name="Transport">{transportLabels[attempt.transport]}</Field>
        <Field name="Submission outcome">{label(attempt.send_outcome)}</Field>
        {!!attempt.rejections?.length && <Field name="Withheld rows">{attempt.rejections.map(label).join(", ")}</Field>}
      </dl>
      {attempt.suggestions.map((suggestion) => <div key={suggestion.id} className="subrecord">
        <p><Ref id={suggestion.target.object_id} /> · <code>{suggestion.path}</code> · bytes {suggestion.start_byte}–{suggestion.end_byte}</p>
        <p><Badge value={suggestion.provenance} /> <Badge value={suggestion.state} /> · {suggestion.uncertainty} uncertainty</p>
        <p>{suggestion.rationale}</p>
        {suggestion.review && <dl className="facts">
          <Field name="Reviewer">{suggestion.review.reviewer}</Field>
          <Field name="Review rationale">{suggestion.review.rationale}</Field>
        </dl>}
        {suggestion.state === "awaiting-review" && !readOnly &&
          <ActionForm busy={busy} onSubmit={(form) => act("review_ai", {
            suggestion_id: suggestion.id, ...Object.fromEntries(form),
          })}>
            <label>Review rationale<textarea name="rationale" maxLength={1000} required /></label>
            <div className="actions">
              <button name="decision" value="confirm">Confirm trace link</button>
              <button name="decision" value="reject" className="secondary">Reject suggestion</button>
            </div>
          </ActionForm>}
      </div>)}
    </article>)}
  </section>;
}
