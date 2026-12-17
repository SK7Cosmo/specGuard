import { prepareFile } from "./controlled-client.mjs";

const workflowPath = "/api/v1/workflow";

/** @param {"view" | "stage" | "report" | "apply" | "export" | "source" | "ai-dispatch" | "native-start" | "native-cancel" | "native-junit"} operation
 * @param {Record<string, unknown> & {form?: FormData}} payload
 */
export default async function localClient(operation, payload) {
  const { form, ...fields } = payload;
  const input = form && (operation === "stage" || operation === "report")
    ? { ...fields, ...await prepareFile(operation, form) } : fields;
  const body = JSON.stringify(input);
  const headers = new Headers({ "Content-Type": "application/json" });
  const recovery = operation === "report" && form?.get("recovery");
  if (typeof recovery === "string" && recovery && recovery !== "new") {
    headers.set("X-SpecGuard-Report-Recovery", recovery);
  }
  if (recovery === "new" || operation === "native-start" || (operation === "apply" && input.operation_name === "preview_ai")) {
    headers.set("Idempotency-Key", crypto.randomUUID());
  } else if (operation === "stage" || operation === "report" || operation === "apply" || operation === "ai-dispatch") {
    const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(body));
    headers.set("Idempotency-Key", Array.from(new Uint8Array(hash), (byte) => byte.toString(16).padStart(2, "0")).join(""));
  }
  let response;
  try {
    response = await fetch(`${workflowPath}/${operation}`, {
      method: "POST", headers, body, cache: "no-store", credentials: "same-origin",
    });
  } catch {
    throw new Error("The Local Engineering service is unreachable. Retry from the local session.");
  }
  if (!response.ok) {
    const error = await response.json().catch(() => null);
    const info = [error?.code, error?.rule, error?.line && `line ${error.line}`].filter(Boolean);
    const message = error?.message ?? "The local audit request was denied.";
    throw Object.assign(new Error(info.length ? `${message} (${info.join(", ")})` : message),
      { sessionDenied: response.status === 403 });
  }
  const result = await response.json();
  if (headers.has("X-SpecGuard-Report-Recovery") && !result.report_recovery?.some(
    (/** @type {{reference: string, status: string}} */ attempt) =>
      attempt.reference === recovery && attempt.status === "recorded")) {
    throw new Error("Refresh the audit to confirm the selected import.");
  }
  return result;
}

export async function hasLocalWorkflow() {
  const response = await fetch(workflowPath, { cache: "no-store", credentials: "same-origin" });
  if (!response.ok && response.status !== 403) throw new Error("Could not check local workflow availability.");
  return response.ok;
}
