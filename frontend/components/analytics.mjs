export const dimensions = {
  phase_id: "Lifecycle phase",
  model: "Recorded model",
  reasoning_effort: "Reasoning effort",
  execution_mode: "Execution mode",
  activity_type: "Activity type",
  completion_status: "Recorded outcome",
};

export const families = ["sol", "astra", "luna", "unavailable"];
export const efforts = ["medium", "high", "xhigh", "unavailable"];
export const outcomes = ["complete", "partial", "blocked"];

export function modelFamily(model) {
  return /^(?:gpt-\d+(?:\.\d+)?[- ])?(sol|astra|luna)$/.exec(model)?.[1] ?? "unavailable";
}

export function distribution(rows, field, preferred = []) {
  const counts = new Map(preferred.map(value => [value, 0]));
  for (const row of rows) {
    const value = field === "family" ? modelFamily(row.model) : row[field];
    counts.set(value, (counts.get(value) ?? 0) + 1);
  }
  return [...counts];
}

export function filterRecords(rows, filters = {}) {
  const task = filters.task?.trim().toLowerCase();
  return rows.filter(row => (!task || row.task_id.toLowerCase().includes(task))
    && (!filters.from || row.date >= filters.from)
    && (!filters.to || row.date <= filters.to)
    && (!filters.family || modelFamily(row.model) === filters.family)
    && Object.keys(dimensions).every(key => !filters[key] || row[key] === filters[key]));
}

export function filterActivity(timeline, filters) {
  const matching = filterRecords(timeline, filters);
  const counts = new Map();
  for (const { activity_type } of matching) {
    counts.set(activity_type, (counts.get(activity_type) ?? 0) + 1);
  }
  return { total: matching.length, counts: [...counts].sort(([a], [b]) => a.localeCompare(b)) };
}

const dayMs = 86_400_000;
const coverageFields = [
  ...Object.keys(dimensions), "record_origin", "session_id",
  "duration_seconds", "input_tokens", "output_tokens", "resource_usage",
];

function isDate(value) {
  if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const date = new Date(value);
  return Number.isFinite(+date) && date.toISOString().slice(0, 10) === value;
}

function isCount(value) {
  return Number.isSafeInteger(value) && value >= 0;
}

export function supportedMetrics(data) {
  if (data?.schema_name !== "specguard-model-metrics" || data.schema_version !== 2) return false;
  const { phases, timeline, metadata_completeness: coverage } = data;
  if (!Array.isArray(phases) || phases.length === 0 || !Array.isArray(timeline)
    || !coverage || !coverageFields.every(key => Object.hasOwn(coverage, key))) return false;

  const validPhases = phases.every(phase => typeof phase?.phase_id === "string"
    && typeof phase.display_name === "string" && typeof phase.lifecycle_phase === "string"
    && isCount(phase.recorded_execution_count));
  if (!validPhases) return false;
  const phaseNames = new Map(phases.map(phase => [phase.phase_id, phase.lifecycle_phase]));
  const validRows = timeline.every((row, index) => row && isDate(row.date)
    && row.sequence === index + 1 && (!index || timeline[index - 1].date <= row.date)
    && phaseNames.get(row.phase_id) === row.lifecycle_phase
    && ["task_id", "lifecycle_phase", ...Object.keys(dimensions)].every(key => typeof row[key] === "string" && row[key]));
  if (!validRows) return false;

  const total = timeline.length;
  const phaseCounts = new Map(distribution(timeline, "phase_id"));
  return phaseNames.size === phases.length
    && phases.every(phase => phase.recorded_execution_count === (phaseCounts.get(phase.phase_id) ?? 0))
    && data.recorded_execution_count === total
    && data.distinct_task_count === new Set(timeline.map(row => row.task_id)).size
    && ["known_platform_session_count", "records_with_session_id_count", "missing_session_id_count",
      "contemporaneous_record_count", "retrospective_record_count"].every(key => isCount(data[key]))
    && data.known_platform_session_count <= data.records_with_session_id_count
    && data.records_with_session_id_count + data.missing_session_id_count === total
    && data.contemporaneous_record_count + data.retrospective_record_count === total
    && Object.values(coverage).every(item => isCount(item?.available_count) && isCount(item.missing_count)
      && item.available_count + item.missing_count === total);
}

export function dailyActivity(rows, from, to) {
  if (!from || !to || from > to) return [];
  const byDate = new Map(distribution(rows, "date"));
  const result = [];
  let cumulative = 0;
  for (let day = Date.parse(from); day <= Date.parse(to); day += dayMs) {
    const date = new Date(day).toISOString().slice(0, 10);
    const count = byDate.get(date) ?? 0;
    cumulative += count;
    result.push({ date, count, cumulative });
  }
  return result;
}
