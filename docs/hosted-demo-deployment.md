# Deploy the SpecGuard Hosted Demo

SG-SUB-09B.10A prepares the public showcase replacement on this same project. The [showcase delivery decision and production handoff](adr/SG-SUB-09B.10A-showcase-delivery.md) describes the candidate configuration and pending approval. The historical Hosted Demo settings and evidence below describe the existing deployment profile.

The [public Hosted Demo](https://spec-guard-audit.vercel.app/) serves the owner-published release from `e101e414fe39e4d6c45166f20725ede47718f09f`. Vercel identifies it as `dpl_JCVtjRHqo4wUNrrCypwEyDm5Vkzx`, Ready and Current in Production. The uncached deployment built successfully with 15 static assets and zero deployed Functions. The public analytics asset matches that revision byte for byte. [Vercel deployment](https://vercel.com/skailash71998-1531s-projects/spec-guard/JCVtjRHqo4wUNrrCypwEyDm5Vkzx) · [Approved source](https://github.com/SK7Cosmo/SpecGuard/commit/e101e414fe39e4d6c45166f20725ede47718f09f)

The uncommitted GitHub Insights disclosure, repository link and favicon passed independent review. Final qualification awaits owner approval, exact-commit CI and verification of the replacement deployment. The [SG-SUB-07 checkpoint](../codex-evidence/deploy/SG-SUB-07.md) records the release checks. For the protected loopback workflow, see the [Local Engineering launch instructions](../README.md#exercise-the-protected-local-engineering-workflow).

## Vercel project settings

| Setting | Value |
| --- | --- |
| Git repository | `SK7Cosmo/SpecGuard` |
| Production branch | `main` |
| Root Directory | `frontend` |
| Framework Preset | Other (`framework: null`) |
| Node.js Version | `26.x` |
| Install Command | `npm ci` |
| Build Command | `npm run build:hosted` |
| Output Directory | `out-hosted` |
| Clean URLs | Enabled. Vercel redirects `/development-analytics.html` to `/development-analytics`. |
| Files outside the root directory | Disabled. The hosted build uses the approved JSON already checked into `frontend/public`. |
| Application environment variables | None required |

The [versioned settings](../frontend/vercel.json) set the static framework, commands, output and routing. Set the remaining fields in the project dashboard. Node.js 26 matches the major version of the existing Windows engineering checks. [Vercel build settings](https://vercel.com/docs/builds/configure-a-build) · [Vercel Node.js 26](https://vercel.com/changelog/node-js-26-lts-is-now-generally-available-on-vercel) · [Clean URLs](https://vercel.com/docs/project-configuration/vercel-json#cleanurls)

## Qualify and publish

1. In the intended Vercel team, look for an existing project connected to `SK7Cosmo/SpecGuard`. Reuse it if its scope is the Hosted Demo. For a new project, review the fields in **Add New → Project** and import the repository only when authorized. Initial import can trigger a deployment. Use the approved free plan and keep the preview protected where available. For an existing project, check **Settings → Build and Deployment**, **Git**, and **Environments → Production** before triggering a build. [Git integration](https://vercel.com/docs/git) · [Staged production deployments](https://vercel.com/docs/deployments/promoting-a-deployment)
2. After independent review, approved merge and matching CI, verify the hosted build's full Git SHA, Node major, output and absence of Functions. Qualify that exact deployment before promotion. If a final tracking update changes the approved analytics snapshot, verify the merged commit and the assets of its replacement deployment before promoting it.
3. After owner publication approval, open the production URL in a clean signed-out browser. Walk through the three Order export snapshots. Check requirements, acceptance criteria, the case, report observations and verdicts. Follow the analytics link, apply and reset filters, then open and refresh `/development-analytics` directly on desktop and mobile. Compare the bytes served at `/analytics/model-metrics.json` with the canonical JSON at the deployed commit. Check that public navigation loads without console errors, missing assets or protected API requests. Record the production URL, deployment ID, full Git SHA and analytics SHA-256 in the checkpoint. For an existing release, record the previous deployment before promotion so Vercel can restore it if needed. [Deployment management](https://vercel.com/docs/deployments/managing-deployments)

The public export contains the sanitized Order export walkthrough and Codex development analytics. The saved verdicts and observations describe recorded snapshots. Audit JSON download and recorded AI-assisted observations are outside the approved public sample. Live verification, credentialed calls, private evidence, SQLite, protected API routes, uploads and execution stay within their approved Local Engineering boundaries. [Public sample approval](../codex-evidence/debug-improve/SG-SUB-01.md)
