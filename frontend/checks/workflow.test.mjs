import assert from "node:assert/strict";
import { test } from "node:test";
import { activeBaseline, activeDetail, activeStage, baselineQuery, label, mayReviewReport, statusTone, verdictCounts, workspaceHref } from "../components/workflow.mjs";

test("navigation handles direct links and malformed hashes", () => {
  assert.equal(activeStage("#evidence/review123"), "evidence");
  assert.equal(activeDetail("#requirements/SG-R024-AC01"), "SG-R024-AC01");
  assert.equal(activeStage("#unavailable"), "overview");
  assert.equal(activeDetail("#requirements/%"), undefined);
});

test("GitHub Insights navigation is enabled only in profiles with a view", () => {
  const baseline = "a".repeat(64);
  const href = workspaceHref("github-insights", undefined, baseline);
  assert.equal(activeStage(href), "overview");
  assert.equal(activeStage(href, true), "github-insights");
  assert.equal(activeBaseline(href), baseline);
});

test("navigation round-trips a baseline together with stage and criterion", () => {
  const baseline = "a".repeat(64);
  const href = workspaceHref("requirements", "SG-R024-AC01", baseline);
  assert.equal(activeStage(href), "requirements");
  assert.equal(activeDetail(href), "SG-R024-AC01");
  assert.equal(activeBaseline(href), baseline);
  assert.equal(activeBaseline("#history?other=value"), null);
  for (const query of ["baseline=missing", "baseline", "baseline=", `baseline=${baseline}&baseline=other`]) {
    assert.equal(activeBaseline(`#history?${query}`), undefined);
    assert.equal(workspaceHref("requirements", undefined, null, baselineQuery(`#history?${query}`)), `#requirements?${query}`);
  }
});

test("summary counts only backend verdicts", () => {
  assert.deepEqual(verdictCounts([
    { verdict: "failed" }, { verdict: "unresolved" }, { verdict: "verified" },
    { verdict: "passed" }, { verdict: "inferred" },
  ]), { verified: 1, failed: 1, unresolved: 1 });
});

test("review controls require current, intact reports", () => {
  assert.equal(mayReviewReport({ id: "a", integrity: "intact", freshness: "current" }), true);
  for (const integrity of ["altered-artifact", "missing-artifact", "unavailable"]) {
    assert.equal(mayReviewReport({ id: "a", integrity, freshness: "current" }), false);
  }
  assert.equal(mayReviewReport({ id: "a", integrity: "intact", freshness: "stale" }), false);
  assert.equal(label("altered-artifact"), "altered artifact");
});

test("badge presentation distinguishes a raw pass and inferred state from verified", () => {
  assert.equal(statusTone("verified"), "good");
  assert.equal(statusTone("test passed"), "neutral");
  assert.equal(statusTone("inferred"), "warn");
  assert.equal(statusTone("altered-artifact"), "bad");
  assert.equal(statusTone("stale"), "warn");
});
