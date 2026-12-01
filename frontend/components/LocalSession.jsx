import { useEffect, useRef, useState } from "react";
import { hasLocalWorkflow } from "./local-client.mjs";

const sessionPath = "/api/v1/session";

export default function LocalSession({ onWorkflow }) {
  const [active, setActive] = useState(false);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(true);
  const input = useRef(null);

  useEffect(() => {
    let mounted = true;
    fetch(sessionPath, { cache: "no-store" })
      .then(async (response) => {
        if (mounted && response.ok) {
          setActive(true);
          setMessage("Session active.");
          const workflow = await hasLocalWorkflow();
          if (mounted) onWorkflow?.(workflow);
        }
      })
      .catch(() => mounted && setMessage("Local service unavailable."))
      .finally(() => mounted && setBusy(false));
    return () => { mounted = false; };
  }, [onWorkflow]);

  async function submit(event) {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    const headers = active ? {} : { "X-SpecGuard-Bootstrap": input.current.value };
    if (input.current) input.current.value = "";
    try {
      const response = await fetch(sessionPath, { method: active ? "DELETE" : "POST", headers });
      if (response.ok) {
        setActive(!active);
        setMessage(active ? "Session ended." : "Session active.");
        onWorkflow?.(!active && await hasLocalWorkflow());
      } else {
        setActive(false);
        onWorkflow?.(false);
        setMessage("Session request denied.");
      }
    } catch {
      setMessage("Local service unavailable.");
    } finally {
      setBusy(false);
    }
  }

  return (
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
}
