import Head from "next/head";
import Workspace from "../components/Workspace";
import LocalSession from "../components/LocalSession";
import LocalAI from "../components/LocalAI";
import HostedAnalytics from "../components/HostedAnalytics";
import controlledClient from "../components/controlled-client.mjs";
import localClient from "../components/local-client.mjs";

export default function Index() {
  const hosted = process.env.NEXT_PUBLIC_SPECGUARD_PROFILE === "hosted";
  const controlled = process.env.NEXT_PUBLIC_SPECGUARD_PROFILE === "controlled";
  const profile = hosted ? "Hosted Demo" : controlled ? "Controlled synthetic workspace" : "Local Engineering";
  function workspace(session) {
    return <Workspace profile={profile}
      client={controlled ? controlledClient : hosted ? undefined : localClient}
      LocalAIPanel={session ? LocalAI : undefined} session={session}
      extras={hosted ? <HostedAnalytics /> : null} />;
  }
  return <>
    <Head>
      <title>SpecGuard · Audit workspace</title>
      <meta name="description" content="Review requirements, pinned source and evidence with SpecGuard." />
    </Head>
    {hosted || controlled ? workspace() : <LocalSession>{workspace}</LocalSession>}
  </>;
}
