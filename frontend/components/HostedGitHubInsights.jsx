import { GitHubSnapshot } from "./GitHubInsights";

const sampleDate = "2026-01-15T08:23:00Z";
const sample = {
  repository: {
    name: "SK7Cosmo/SpecGuard",
    description: "Example repository metadata for the GitHub Insights demo.",
    default_branch: "main",
    stars: 24,
    forks: 6,
  },
  commits: [{ sha: "f17c001", date: sampleDate }, { sha: "f17c002", date: sampleDate }],
  pulls: [
    { number: 8, title: "Add a sample documentation page", status: "open" },
    { number: 5, title: "Update the sample configuration", status: "closed" },
  ],
  runs: [
    { id: 3, name: "Example CI", status: "completed", conclusion: "success", date: sampleDate },
    { id: 2, name: "Example CI", status: "completed", conclusion: "failure", date: sampleDate },
  ],
  languages: [{ name: "Python", bytes: 65 }, { name: "JavaScript", bytes: 28 }, { name: "CSS", bytes: 7 }],
};

export default function HostedGitHubInsights() {
  return <>
    <p className="empty">Synthetic GitHub fixture. All activity and counts are illustrative.</p>
    <GitHubSnapshot snapshot={sample} />
  </>;
}
