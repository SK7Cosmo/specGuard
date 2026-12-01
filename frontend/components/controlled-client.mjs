const limits = { stage: 8 * 1024 ** 2, report: 16 * 1024 ** 2 };

/** @param {"stage" | "report"} operation @param {FormData} form */
export async function prepareFile(operation, form) {
  const file = form.get("content");
  if (!(file instanceof File) || !file.size || file.size > limits[operation]) {
    throw new Error(operation === "stage" ? "Choose a nonempty specification up to 8 MiB." : "Choose a nonempty XML report up to 16 MiB.");
  }
  const bytes = new Uint8Array(await file.arrayBuffer());
  const encoded = [];
  for (let offset = 0; offset < bytes.length; offset += 32768) {
    encoded.push(String.fromCharCode(...bytes.subarray(offset, offset + 32768)));
  }
  const content = btoa(encoded.join(""));
  if (operation === "stage") return { content, revision: form.get("revision"), format: form.get("format") };
  return { content, source: file.name };
}

// The real HTTP app denies this path. Only the Playwright fixture handles it.
/**
 * @param {"view" | "stage" | "report" | "apply" | "export" | "source"} operation
 * @param {Record<string, unknown> & {form?: FormData}} payload
 */
export default async function controlledClient(operation, payload) {
  const { form, ...fields } = payload;
  const body = form && (operation === "stage" || operation === "report")
    ? { ...fields, ...await prepareFile(operation, form) } : fields;
  let response;
  try {
    response = await fetch("/__sg_test__/operation", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      cache: "no-store",
      body: JSON.stringify({ operation, ...body }),
    });
  } catch {
    throw new Error("The controlled workspace is unreachable. Refresh to reconnect.");
  }
  if (!response.ok) {
    const error = await response.json().catch(() => null);
    const message = error?.message ?? "The controlled workspace is unavailable. Refresh and retry.";
    const diagnostics = [error?.code, error?.rule, error?.line && `line ${error.line}`].filter(Boolean);
    throw Object.assign(
      new Error(diagnostics.length ? `${message} (${diagnostics.join(", ")})` : message),
      { view: error?.view },
    );
  }
  return response.json();
}
