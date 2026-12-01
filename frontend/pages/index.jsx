import Head from "next/head";
import Workspace from "../components/Workspace";
import LocalSession from "../components/LocalSession";
import HostedAnalytics from "../components/HostedAnalytics";
import controlledClient from "../components/controlled-client.mjs";

export default function Index() {
  const hosted = process.env.NEXT_PUBLIC_SPECGUARD_PROFILE === "hosted";
  const controlled = process.env.NEXT_PUBLIC_SPECGUARD_PROFILE === "controlled";
  const profile = hosted ? "Hosted Demo" : controlled ? "Controlled synthetic workspace" : "Local Engineering";
  return <>
    <Head>
      <title>SpecGuard · Audit workspace</title>
      <meta name="description" content="Review requirements, pinned source and evidence with SpecGuard." />
    </Head>
    <Workspace profile={profile} client={controlled ? controlledClient : undefined}
      extras={hosted ? <HostedAnalytics /> : controlled ? null : <LocalSession />} />
  </>;
}
