# SpecGuard 0.1.0 submission links

SpecGuard is a research-grade, evidence-driven specification verification workbench. It brings requirements, pinned source, test evidence and human review into a reproducible audit record.

## Suggested submission responses

**Project title** — SpecGuard: Evidence-driven specification verification

**Problem** — A passing test suite can leave requirements unchecked. Reviewers need to see exactly which requirement, source revision, test assertion and review decision justify a conclusion.

**Solution** — SpecGuard stages specifications against pinned Git commits, indexes source spans, supports reviewed trace links and case generation, imports or executes scoped test evidence, and records criterion verdicts with traceable provenance. Unsupported criteria remain unresolved. Audits can be reopened and exported.

**Differentiators** — Deterministic, assertion-level verdicts; reviewable AI suggestions with explicit consent; reproducible pinned source and report provenance; a restricted Local Engineering runner; a static Hosted Demo; and transparent development analytics.

**Technology stack** — Python 3.12, FastAPI, SQLite, Git, Node.js, Next.js, React, Playwright, pytest/unittest and GitHub Actions. Vercel serves the static public showcase and saved demo.

**How Codex was used** — Codex supported the eight-phase engineering lifecycle, including requirements review, architecture, implementation, deterministic testing, independent review sessions, remediation, deployment preparation and automation. The repository preserves the task-to-phase registry, execution ledger, validation receipts and model usage analytics. Development usage is accounted for independently of runtime AI assistance.

**Engineering methodology** — Pinned source, scoped test fixtures, reviewed assertions, deterministic acceptance checks, explicit activation boundaries, independently reviewed milestones and reproducible release artifacts underpin the demonstration. The Loan API example produced 31 passes and three expected sample failures, with one verified, three failed and nine unresolved criteria after review. The repository's GitHub Insights are supplementary project activity context. The Loan API itself is a local Git bundle without a public remote.

## Reviewer links

| Reviewer access | URL / status |
| --- | --- |
| Public product showcase | [https://spec-guard-audit.vercel.app/](https://spec-guard-audit.vercel.app/) — existing production URL, showcase replacement pending approval and deployment. |
| Runnable Windows release | [Download Windows x64 ZIP](https://github.com/SK7Cosmo/specGuard/releases/download/v0.1.0/SpecGuard-0.1.0-windows-x64.zip) · [release notes and checksum](https://github.com/SK7Cosmo/specGuard/releases/tag/v0.1.0). |
| Source and engineering evidence | [SpecGuard on GitHub](https://github.com/SK7Cosmo/SpecGuard). |
| Interactive Codex development analytics | [Development analytics](https://spec-guard-audit.vercel.app/development-analytics). |
| Saved Hosted Demo | [Hosted Demo](https://spec-guard-audit.vercel.app/hosted-demo) — intended route after showcase deployment. |
| Final narrated showcase | The revised 4:05 master is validated locally. Intended [MP4 release asset](https://github.com/SK7Cosmo/specGuard/releases/download/v0.1.0/SpecGuard-0.1.0-showcase-narrated.mp4) with matching [English SRT](https://github.com/SK7Cosmo/specGuard/releases/download/v0.1.0/SpecGuard-0.1.0-showcase-narration.srt), embedded on the showroom after approval and publication. The asset URLs are pending. |

The Windows ZIP was verified during SG-SUB-08A. The static Hosted Demo contains synthetic saved records and illustrative GitHub Insights. The full Local Engineering application has local authorization and capability restrictions. A separate clean Windows machine was not tested during release qualification. SpecGuard is research-grade and does not claim enterprise security certification.

## Selected product screenshots

- [Loan API audit overview](../frontend/showcase-assets/01-audit-workspace.png)
- [Indexed source spans](../frontend/showcase-assets/04-indexed-source-spans.png)
- [Native test evidence](../frontend/showcase-assets/08-native-execution-results.png)
- [Reviewed assertion](../frontend/showcase-assets/11-reviewed-assertion.png)
- [Public SpecGuard repository insights](../codex-evidence/deploy/SG-SUB-09B/github-refreshed.png)

## Final submission checklist

- [x] Windows release and original checksum verified in SG-SUB-08A.
- [x] Local showroom implementation and baseline validation accepted in SG-SUB-09B.10A.
- [x] Genuine public SpecGuard repository metadata validated in an authorized disposable session.
- [x] Final revised media and analytics integrated and qualified locally.
- [ ] Owner reviews final video, captions, and submission responses, then authorizes publication.
- [ ] Publish reviewed media and source, verify exact-commit CI and Vercel deployment, and test anonymously.
- [ ] Owner authorizes and submits competition form.

[Windows release receipt](../codex-evidence/deploy/SG-SUB-08A-release.md) · [Public deployment preparation and verification](../codex-evidence/deploy/SG-SUB-09B.10A.md)

The recorded analytics footage preserves its historical 172-execution, 90-session snapshot. The current interactive dashboard uses the synchronized repository ledger. [Final SG-SUB-09B media and publication handoff](../codex-evidence/deploy/SG-SUB-09B.md)
