import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { dailyActivity, distribution, families, filterActivity, filterRecords, modelFamily, supportedMetrics } from "../components/analytics.mjs";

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

test("dashboard projections reproduce every published distribution and phase comparison", () => {
  assert.equal(supportedMetrics(metrics), true);
  for (const field of ["model", "reasoning_effort", "activity_type", "completion_status", "execution_mode"]) {
    const canonical = metrics[field + "_distribution"];
    assert.deepEqual(Object.fromEntries(distribution(metrics.timeline, field)), canonical);
    if (metrics["phase_by_" + field]) {
      for (const phase of metrics.phases) {
        const rows = filterRecords(metrics.timeline, { phase_id: phase.phase_id });
        assert.deepEqual(Object.fromEntries(distribution(rows, field, Object.keys(canonical))),
          metrics["phase_by_" + field][phase.lifecycle_phase]);
      }
    }
  }
  for (const field of ["duration_seconds", "input_tokens", "output_tokens", "resource_usage"]) {
    assert.equal(metrics.resources[field].total, null);
    assert.equal(metrics.metadata_completeness[field].missing_count, metrics.recorded_execution_count);
  }
});

test("family grouping uses explicit labels and keeps generic and versioned records intact", () => {
  assert.equal(modelFamily("sol"), "sol");
  assert.equal(modelFamily("gpt-6.1 sol"), "sol");
  assert.equal(modelFamily("gpt-6.2-astra"), "astra");
  assert.equal(modelFamily("astra"), "astra");
  assert.equal(modelFamily("gpt-6-luna"), "luna");
  assert.equal(modelFamily("vendor-sol-preview"), "unavailable");
  assert.equal(modelFamily("unavailable"), "unavailable");
  const grouped = distribution(metrics.timeline, "family", families);
  for (const [family, count] of grouped) {
    assert.equal(filterRecords(metrics.timeline, { family }).length, count);
  }
  assert.equal(filterRecords(metrics.timeline, { model: "sol" }).length, metrics.model_distribution.sol);
});

test("explorer intersects every filter and keeps the input sequence", () => {
  const row = metrics.timeline[0];
  const filters = {
    phase_id: row.phase_id, model: row.model, reasoning_effort: row.reasoning_effort,
    activity_type: row.activity_type, execution_mode: row.execution_mode,
    completion_status: row.completion_status, task: " " + row.task_id.toLowerCase() + " ",
    from: row.date, to: row.date,
  };
  assert.deepEqual(filterRecords(metrics.timeline, filters), metrics.timeline.filter(entry =>
    entry.task_id.includes(row.task_id) && entry.date === row.date
    && Object.entries(filters).filter(([key]) => key in entry).every(([key, value]) => entry[key] === value)));
  assert.deepEqual(filterRecords(metrics.timeline, { ...filters, task: "unknown task" }), []);
});

test("timeline preserves UTC calendar dates, gaps and cumulative counts", () => {
  assert.deepEqual(dailyActivity([{ date: "2024-02-28" }, { date: "2024-03-01" }, { date: "2024-03-01" }],
    "2024-02-28", "2024-03-01"), [
    { date: "2024-02-28", count: 1, cumulative: 1 },
    { date: "2024-02-29", count: 0, cumulative: 1 },
    { date: "2024-03-01", count: 2, cumulative: 3 },
  ]);
  assert.deepEqual(dailyActivity([], "2024-03-01", "2024-02-29"), []);
});

test("invalid, stale and structurally incomplete snapshots are rejected", () => {
  assert.equal(supportedMetrics(null), false);
  assert.equal(supportedMetrics({ ...metrics, schema_version: 1 }), false);
  assert.equal(supportedMetrics({ ...metrics, timeline: [] }), false);
  assert.equal(supportedMetrics({ ...metrics, timeline: [{ ...metrics.timeline[0], date: "2026-11-31" }] }), false);
  assert.equal(supportedMetrics({ ...metrics, metadata_completeness: { bogus: null } }), false);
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
