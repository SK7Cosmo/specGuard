export const stages = [
  ["overview", "Overview"],
  ["requirements", "Requirements"],
  ["traceability", "Traceability"],
  ["cases", "Adversarial cases"],
  ["evidence", "Evidence Vault"],
  ["verdicts", "Verdicts"],
  ["history", "History & export"],
  ["capabilities", "Capabilities"],
];

/** @param {string} hash @param {boolean} [githubEnabled] */
export function activeStage(hash, githubEnabled = false) {
  const id = hash.slice(1).split(/[/?]/)[0];
  if (githubEnabled && id === "github-insights") return id;
  return stages.some(([stage]) => stage === id) ? id : "overview";
}

/**
 * @param {{verdict: string}[]} rows
 * @returns {Record<string, number>}
 */
export function verdictCounts(rows) {
  return Object.fromEntries(
    ["verified", "failed", "unresolved"].map((status) => [
      status, rows.filter((row) => row.verdict === status).length,
    ]),
  );
}

/** @param {{id: string, integrity: string, freshness: string}} report */
export function mayReviewReport(report) {
  return report.integrity === "intact" && report.freshness === "current";
}

/** @param {unknown} value */
export function label(value) {
  return typeof value === "string" && value ? value.replaceAll(/[-_]/g, " ") : "unavailable";
}

/** @param {string} value */
export function statusTone(value) {
  if (["verified", "confirmed", "approved", "current", "intact"].includes(value)) return "good";
  if (["failed", "error", "altered-artifact", "missing-artifact", "rejected", "test failed", "test error"].includes(value)) return "bad";
  if (["unresolved", "stale", "partial", "inferred", "candidate", "draft"].includes(value)) return "warn";
  return "neutral";
}

/**
 * @param {string} hash
 * @returns {string | undefined}
 */
export function activeDetail(hash) {
  const detail = hash.split("?")[0].split("/")[1];
  if (!detail) return undefined;
  try {
    return decodeURIComponent(detail);
  } catch {
    return undefined;
  }
}

/** @param {string} hash */
export function activeBaseline(hash) {
  const values = new URLSearchParams(baselineQuery(hash)).getAll("baseline");
  if (!values.length) return null;
  return values.length === 1 && /^[a-f0-9]{64}$/.test(values[0]) ? values[0] : undefined;
}

/** @param {string} hash */
export function baselineQuery(hash) {
  const start = hash.indexOf("?");
  return start < 0 ? "" : hash.slice(start);
}

/**
 * @param {string} stage
 * @param {string | undefined} detail
 * @param {string | null} baseline
 * @param {string} [invalidQuery]
 */
export function workspaceHref(stage, detail, baseline, invalidQuery = "") {
  return `#${stage}${detail ? `/${encodeURIComponent(detail)}` : ""}${baseline ? `?baseline=${baseline}` : invalidQuery}`;
}
