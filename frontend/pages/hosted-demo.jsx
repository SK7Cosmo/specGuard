import { AuditWorkspace } from "./index";

export async function getStaticProps() {
  return process.env.NEXT_PUBLIC_SPECGUARD_SHOWCASE === "1" ? { props: {} } : { notFound: true };
}

export default function HostedDemo() {
  return <AuditWorkspace />;
}
