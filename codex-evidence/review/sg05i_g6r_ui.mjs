// Offline component checks for the reviewed G6 candidate. No browser, network, or app imports.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";

function reviewedSource(name, digest) {
  const file = new URL("../../frontend/components/" + name, import.meta.url);
  const source = readFileSync(file, "utf8").replaceAll("\r\n", "\n");
  assert.equal(createHash("sha256").update(source).digest("hex"), digest);
  return source;
}

function between(source, start, end) {
  const first = source.indexOf(start);
  assert.notEqual(first, -1);
  const last = source.indexOf(end, first + start.length);
  assert.notEqual(last, -1);
  return source.slice(first + start.length, last);
}

const session = reviewedSource("LocalSession.jsx", "5e99c641aaa837151c3b22bd909562f695551f269e00f3636a26d7f98db6269a");
const workspace = reviewedSource("Workspace.jsx", "49cbfc556e720d804c45b2cccde4123a5370aa26df0b9c2847072976635a4a53");
const discover = new Function("fetch", "sessionPath", "hasLocalWorkflow", "onWorkflow", "setActive", "setMessage", "setBusy",
  between(session, "useEffect(() => {", "}, [onWorkflow, visible]);"));
const ok = async () => ({ ok: true });
const denied = async () => ({ ok: false });
const offline = async () => { throw new Error("offline fixture"); };

for (const [name, initial, status, workflow, expected] of [
  ["cold valid discovery", false, ok, async () => true, true],
  ["cold expired discovery", false, denied, offline, false],
  ["explicit denial clears previous access", true, denied, offline, false],
  ["session transport failure clears previous access", true, offline, offline, false],
  ["workflow transport failure clears previous access", true, ok, offline, false],
]) {
  test(name, async () => {
    let enabled = initial;
    let finished;
    const done = new Promise(resolve => { finished = resolve; });
    discover(status, "/fixture", workflow, value => { enabled = value; }, () => {}, () => {},
      busy => { if (!busy) finished(); });
    await done;
    assert.equal(enabled, expected);
  });
}

test("leaving discovery ignores a delayed reply", async () => {
  let finish;
  let calls = 0;
  const response = new Promise(resolve => { finish = resolve; });
  const cleanup = discover(() => response, "/fixture", offline, () => { calls++; }, () => {}, () => {}, () => {});
  cleanup();
  finish({ ok: true });
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(calls, 0);
});

const project = new Function("data", "return " + between(workspace, "  const runner = ", ";"));
const refreshEffect = new Function("client", "requested", "invalidSelection", "activeBaseline", "window", "published", "refresh",
  "if (!client)" + between(workspace, "useEffect(() => {\n    if (!client)", "  }, [client, requested]);"));
const A = "a".repeat(64), B = "b".repeat(64), commit = "1".repeat(40);
const view = { local_workflow: true, current: A, audit: { baseline: { id: A, commit } },
  runner: { state: "unavailable", selection: "current", baseline: A, commit } };

test("capabilities checks profile, state, baseline and commit", () => {
  assert.equal(project({ ...view, local_workflow: false }), null);
  for (const change of [{ state: "available" }, { baseline: B }, { commit: "2".repeat(40) }]) {
    assert.equal(project({ ...view, runner: { ...view.runner, ...change } }), null);
  }
});

test("returning to a pinned view reflects an updated current revision", () => {
  // Model an ordinary authorized update in another view. Both revisions have the same commit.
  const latest = { ...view, current: B, runner: { ...view.runner, selection: "historical" } };
  let shown = view;
  refreshEffect(true, A, false, () => A, { location: { hash: "#capabilities?baseline=" + A } },
    { current: { selection: A } }, () => { shown = latest; });
  assert.equal(project(shown).selection, "historical");
});
