export function filterActivity(timeline, { model = "", reasoning_effort = "" } = {}) {
  const matching = timeline.filter(entry => (!model || entry.model === model)
    && (!reasoning_effort || entry.reasoning_effort === reasoning_effort));
  const counts = new Map();
  for (const { activity_type } of matching) {
    counts.set(activity_type, (counts.get(activity_type) ?? 0) + 1);
  }
  return { total: matching.length, counts: [...counts].sort(([a], [b]) => a.localeCompare(b)) };
}
