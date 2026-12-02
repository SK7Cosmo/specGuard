import Head from "next/head";
import { useState } from "react";
import Workspace from "../components/Workspace";
import LocalSession from "../components/LocalSession";
import LocalAI from "../components/LocalAI";
import HostedAnalytics from "../components/HostedAnalytics";
import controlledClient from "../components/controlled-client.mjs";
import localClient from "../components/local-client.mjs";

export default function Index() {
  const [localWorkflow, setLocalWorkflow] = useState(false);
  const hosted = process.env.NEXT_PUBLIC_SPECGUARD_PROFILE === "hosted";
  const controlled = process.env.NEXT_PUBLIC_SPECGUARD_PROFILE === "controlled";
  const profile = hosted ? "Hosted Demo" : controlled ? "Controlled synthetic workspace" : "Local Engineering";
  return <>
    <Head>
      <title>SpecGuard · Audit workspace</title>
      <meta name="description" content="Review requirements, pinned source and evidence with SpecGuard." />
    </Head>
    <Workspace profile={profile} client={controlled ? controlledClient : !hosted && localWorkflow ? localClient : undefined}
      LocalAIPanel={!hosted && !controlled ? LocalAI : undefined}
      localWorkflow={!hosted && !controlled && localWorkflow} onSessionDenied={setLocalWorkflow}
      extras={hosted ? <HostedAnalytics /> : controlled ? null : <LocalSession onWorkflow={setLocalWorkflow} />} />
  </>;
}
