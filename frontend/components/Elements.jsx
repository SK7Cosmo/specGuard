import { createContext, useContext, useId } from "react";
import { label, statusTone, workspaceHref } from "./workflow.mjs";

export const SelectedBaseline = createContext({ baseline: null });

export function StageLink({ stage, detail, ...props }) {
  const { baseline, invalidQuery, openRecord } = useContext(SelectedBaseline);
  const href = workspaceHref(stage, detail, baseline, invalidQuery);
  return <a {...props} href={href} onClick={detail && openRecord ? (event) => {
    if (event.button !== 0 || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    event.preventDefault();
    openRecord(href);
  } : undefined} />;
}

export function Badge({ value }) {
  return <span className={`badge ${statusTone(value)}`}>{label(value)}</span>;
}

export function Empty({ children }) {
  return <p className="empty">{children}</p>;
}

export function Field({ name, children }) {
  return <div className="field"><dt>{name}</dt><dd>{children ?? "Unavailable"}</dd></div>;
}

export function Location({ span }) {
  return span?.source?.path
    ? <code>{span.source.path}:{span.line}:{span.column}</code>
    : <span>Source location unavailable</span>;
}

export function Select({ name, title, options, optional = false, defaultValue = "", onChange }) {
  const labelId = useId();
  return <label><span id={labelId}>{title}</span><select name={name} aria-labelledby={labelId} required={!optional} defaultValue={defaultValue} onChange={onChange}>
    <option value="" disabled={!optional}>{optional ? "None" : "Select…"}</option>
    {options.map(([value, caption]) => <option value={value} key={value}>{caption}</option>)}
  </select></label>;
}

export function ReviewerFields({ rationale } = {}) {
  const { localWorkflow } = useContext(SelectedBaseline);
  return <div className="form-grid">
    {!localWorkflow && <label>Reviewer<input name="reviewer" required maxLength={120} autoComplete="off" /></label>}
    <label>Rationale<input name="rationale" defaultValue={rationale} required maxLength={400} autoComplete="off" /></label>
  </div>;
}

export function ActionForm({ onSubmit, busy, children }) {
  return <form method="post" onSubmit={(event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const submitter = event.nativeEvent.submitter;
    onSubmit(new FormData(form, submitter ?? undefined));
  }}>
    <fieldset disabled={busy}>{children}</fieldset>
  </form>;
}

export function Ref({ id, stage = "requirements" }) {
  return <StageLink className="reference" stage={stage} detail={id}>{id}</StageLink>;
}
