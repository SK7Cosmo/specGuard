import Head from "next/head";
import Workspace from "../components/Workspace";
import LocalSession from "../components/LocalSession";
import HostedAnalytics from "../components/HostedAnalytics";
import HostedGitHubInsights from "../components/HostedGitHubInsights";
import LocalGitHubInsights from "../components/LocalGitHubInsights";
import controlledClient from "../components/controlled-client.mjs";
import localClient from "../components/local-client.mjs";
import Showcase from "../components/Showcase";

const HostedSample = process.env.NEXT_PUBLIC_SPECGUARD_PROFILE === "hosted"
  ? require("../components/HostedSample").default : null;
const LocalAI = process.env.NEXT_PUBLIC_SPECGUARD_PROFILE === "hosted"
  ? undefined : require("../components/LocalAI").default;

export function AuditWorkspace() {
  const hosted = process.env.NEXT_PUBLIC_SPECGUARD_PROFILE === "hosted";
  const controlled = process.env.NEXT_PUBLIC_SPECGUARD_PROFILE === "controlled";
  const GitHubPanel = hosted ? HostedGitHubInsights : controlled ? undefined : LocalGitHubInsights;
  const profile = hosted ? "Hosted Demo" : controlled ? "Controlled synthetic workspace" : "Local Engineering";
  function workspace(session) {
    return <Workspace profile={profile} hosted={hosted}
      client={controlled ? controlledClient : hosted ? undefined : localClient}
      LocalAIPanel={session ? LocalAI : undefined} GitHubPanel={GitHubPanel} session={session}
      extras={hosted ? <><HostedSample /><HostedAnalytics /></> : null} />;
  }
  return <>
    <Head>
      <title>SpecGuard · Audit workspace</title>
      <meta name="description" content="Review requirements, pinned source and evidence with SpecGuard." />
    </Head>
    {hosted || controlled ? workspace() : <LocalSession>{workspace}</LocalSession>}
  </>;
}

export default function Index() {
  return process.env.NEXT_PUBLIC_SPECGUARD_SHOWCASE === "1" ? <Showcase /> : <AuditWorkspace />;
}
