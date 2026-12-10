const insightsPath = "/api/v1/github-insights";

/** @param {boolean} refresh @param {AbortSignal} signal */
export async function requestGitHubInsights(refresh, signal) {
  const response = await fetch(insightsPath, {
    method: refresh ? "POST" : "GET",
    credentials: "same-origin",
    cache: "no-store",
    redirect: "error",
    signal,
  });
  if (response.status === 403) return { denied: true };
  if (!response.ok) throw new Error("GitHub metadata is unavailable.");
  return { result: await response.json() };
}
