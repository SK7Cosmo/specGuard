import { useCallback, useRef, useState } from "react";
import { hasLocalWorkflow } from "./local-client.mjs";

const sessionPath = "/api/v1/session";

export default function LocalSession({ children }) {
  const [active, setActive] = useState(false);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(true);
  const [grant, setGrant] = useState(0);
  const input = useRef(null);
  const generation = useRef(0);
  const submitting = useRef(false);

  const isCurrent = useCallback((ticket) => ticket !== 0 && ticket === generation.current, []);
  const deny = useCallback(() => {
    generation.current += 1;
    setGrant(0);
    setActive(false);
    setMessage("Session request denied.");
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
      const workflow = response.ok && await hasLocalWorkflow();
      if (!isCurrent(ticket)) return;
      setActive(response.ok);
      setGrant(workflow ? ticket : 0);
      setMessage(response.ok ? "Session active." : "");
    } catch {
      if (!isCurrent(ticket)) return;
      setActive(false);
      setMessage("Local service unavailable.");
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
      const authorized = response.ok && !active;
      const workflow = authorized && await hasLocalWorkflow();
      setActive(authorized);
      setGrant(workflow ? ticket : 0);
      setMessage(!response.ok ? "Session request denied." : active ? "Session ended." : "Session active.");
    } catch {
      setActive(false);
      setMessage("Local service unavailable.");
    } finally {
      submitting.current = false;
      setBusy(false);
    }
  }

  const panel = (
      <section className="panel">
        <h2>Local session</h2>
        <p>Start a session with the terminal code. Audit operations require the operator’s synthetic workflow profile.</p>
        <form method="post" onSubmit={submit}>
          {!active && <label>Terminal code
            <input type="password" ref={input} autoComplete="off" spellCheck={false} required />
          </label>}
          <button disabled={busy}>{active ? "End session" : "Start session"}</button>
        </form>
        <p role="status">{message}</p>
      </section>
  );
  return children({ grant, busy, message, isCurrent, check, deny, panel });
}
