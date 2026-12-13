import { useCallback, useRef, useState } from "react";
import { hasLocalWorkflow } from "./local-client.mjs";
import { workspaceHref } from "./workflow.mjs";

const sessionPath = "/api/v1/session";
const messages = {
  active: "Session active.",
  workflow: "Session active.",
  denied: "Session request denied.",
  ended: "Session ended.",
  unavailable: "Local service unavailable.",
};

async function resolveAccess(response) {
  if (!response.ok) return response.status === 403 ? "denied" : "unavailable";
  if (await hasLocalWorkflow()) return "workflow";
  // A workflow-discovery 403 also covers a session-only profile.
  const session = await fetch(sessionPath, { cache: "no-store" });
  return session.ok ? "active" : session.status === 403 ? "denied" : "unavailable";
}

export default function LocalSession({ children }) {
  const [state, setState] = useState("signed-out");
  const [busy, setBusy] = useState(true);
  const [grant, setGrant] = useState(0);
  const input = useRef(null);
  const generation = useRef(0);
  const submitting = useRef(false);
  const active = state === "active" || state === "workflow";
  const message = messages[state] ?? "";

  const isCurrent = useCallback((ticket) => ticket !== 0 && ticket === generation.current, []);
  const deny = useCallback(() => {
    generation.current += 1;
    setGrant(0);
    setState("denied");
    setBusy(false);
  }, []);

  const check = useCallback(async () => {
    if (submitting.current) return;
    const ticket = ++generation.current;
    setGrant(0);
    setBusy(true);
    try {
      const response = await fetch(sessionPath, { cache: "no-store" });
      if (!isCurrent(ticket)) return;
      const access = await resolveAccess(response);
      if (!isCurrent(ticket)) return;
      setState((previous) => access === "denied" && ["signed-out", "ended"].includes(previous) ? previous : access);
      setGrant(access === "workflow" ? ticket : 0);
    } catch {
      if (!isCurrent(ticket)) return;
      setState("unavailable");
    } finally {
      if (isCurrent(ticket)) setBusy(false);
    }
  }, [isCurrent]);

  async function submit(event) {
    event.preventDefault();
    if (busy || submitting.current) return;
    submitting.current = true;
    const ticket = ++generation.current;
    setGrant(0);
    setBusy(true);
    const headers = active ? {} : { "X-SpecGuard-Bootstrap": input.current.value };
    if (input.current) input.current.value = "";
    try {
      const response = await fetch(sessionPath, { method: active ? "DELETE" : "POST", headers });
      const access = response.ok && active ? "ended" : await resolveAccess(response);
      if (!isCurrent(ticket)) return;
      setState(access);
      setGrant(access === "workflow" ? ticket : 0);
      if (access === "ended") {
        window.location.replace(workspaceHref("overview"));
        document.getElementById("workspace-content")?.focus();
      }
    } catch {
      if (isCurrent(ticket)) setState("unavailable");
    } finally {
      submitting.current = false;
      if (isCurrent(ticket)) setBusy(false);
    }
  }

  const panel = (
      <section className="panel">
        <h2>Local session</h2>
        {active ? <p>Use Sign out in the sidebar to return to onboarding.</p> : <>
          <p>Enter the one-time code printed by the Local Engineering process.</p>
          <form method="post" onSubmit={submit}>
            <label>Terminal code
            <input type="password" ref={input} autoComplete="off" spellCheck={false} required />
            </label>
            <button disabled={busy}>Start session</button>
          </form>
        </>}
        <p role="status">{message}</p>
      </section>
  );
  return children({ state, grant, busy, message, isCurrent, check, deny, panel,
    signOut: active ? submit : undefined });
}
