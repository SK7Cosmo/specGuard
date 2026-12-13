import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { filterActivity } from "../components/analytics.mjs";

const metrics = JSON.parse(readFileSync(new URL("../public/analytics/model-metrics.json", import.meta.url), "utf8"));

test("dashboard filter counts reconcile with canonical model and effort distributions", () => {
  assert.deepEqual(filterActivity(metrics.timeline).counts, Object.entries(metrics.activity_type_distribution));
  for (const [field, distribution] of [
    ["model", metrics.model_distribution],
    ["reasoning_effort", metrics.reasoning_effort_distribution],
  ]) {
    const labels = Object.keys(distribution);
    assert.ok(labels.every(label => label === label.trim().toLowerCase()));
    assert.equal(labels.reduce((sum, label) => sum + distribution[label], 0), metrics.recorded_execution_count);
    for (const label of labels) {
      assert.equal(filterActivity(metrics.timeline, { [field]: label }).total, distribution[label]);
    }
  }
  for (const alias of ["gpt-6 luna", "gpt-6.2 astra", "gpt-6.2 sol"]) {
    assert.ok(!Object.hasOwn(metrics.model_distribution, alias));
  }
});

test("model and reasoning effort filters intersect and handle empty results", () => {
  const timeline = [
    { model: "gpt-6.2-sol", reasoning_effort: "high", activity_type: "review" },
    { model: "gpt-6.2-sol", reasoning_effort: "medium", activity_type: "specification" },
    { model: "sol", reasoning_effort: "high", activity_type: "review" },
  ];
  assert.deepEqual(filterActivity(timeline, { model: "gpt-6.2-sol", reasoning_effort: "high" }), {
    total: 1, counts: [["review", 1]],
  });
  assert.deepEqual(filterActivity(timeline, { model: "sol", reasoning_effort: "medium" }), {
    total: 0, counts: [],
  });
});
