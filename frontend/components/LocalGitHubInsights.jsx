import { useCallback, useEffect, useRef, useState } from "react";
import { Empty, StageLink } from "./Elements";
import { requestGitHubInsights } from "./github-client.mjs";
import { GitHubSnapshot, GitHubStatus } from "./GitHubInsights";

function ProtectedInsights({ grant, isCurrent, deny }) {
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(true);
  const pending = useRef(null);
  const load = useCallback(async (refresh) => {
    if (!isCurrent(grant) || pending.current) return;
    const request = new AbortController();
    const current = () => !request.signal.aborted && isCurrent(grant);
    pending.current = request;
    setBusy(true);
    try {
      const response = await requestGitHubInsights(refresh, request.signal);
      if (!current()) return;
      if (response.denied) deny();
      else setResult(response.result);
    } catch {
      if (current()) setResult({ state: "error", reason: "local-error" });
    } finally {
      if (pending.current === request) pending.current = null;
      if (current()) setBusy(false);
    }
  }, [grant, isCurrent, deny]);

  useEffect(() => {
    load(false);
    return () => {
      pending.current?.abort();
      pending.current = null;
    };
  }, [load]);

  return <>
    <GitHubStatus result={result} busy={busy} refresh={() => load(true)} />
    {result?.snapshot && <GitHubSnapshot snapshot={result.snapshot} />}
  </>;
}

export default function LocalGitHubInsights({ session }) {
  if (!session.grant) return <Empty>{session.busy ? "Checking the local session…" : <>
    Open <StageLink stage="overview">Overview</StageLink> to start a session with the operator’s synthetic workflow.
  </>}</Empty>;
  return <ProtectedInsights key={session.grant} grant={session.grant} isCurrent={session.isCurrent} deny={session.deny} />;
}
