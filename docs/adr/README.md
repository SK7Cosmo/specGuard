# Architecture decision records

Store one decision per file. Suggested naming: `NNNN-short-title.md`.

- [0001 — Local audit operating boundary](0001-audit-operating-boundary.md): approved SG-02 product boundary.
- [0002 — Milestone-driven development baseline](0002-milestone-driven-development-baseline.md): product-owner-authorized SG-03A revision to development constraints and SG-03 finding disposition.
- [SG-03B Design decision register](SG-03B-design-decision-register.md) lists open M3 decisions and required evidence.
- [SG-03D secret-handling decision](SG-03D-secret-handling-decision.md) records the product-owner rejection and resubmission policy.
- [SG-03D mandatory M3 conditions](SG-03D-m3-mandatory-conditions.md) lists Design deliverables, designated validation evidence, preserved historical progression wording, and SG-04R's prospective activation restrictions.
- [SG-04A proposed architecture boundaries and evidence authority](SG-04A-architecture-boundaries.md) is a proposed ADR for product-owner review; it does not close M3 conditions or select deferred technical dependencies.
- The SG-04D addendum to [SG-04A architecture boundaries](SG-04A-architecture-boundaries.md) records the normative verdict-policy correction and design-contract clarifications; it remains proposed and leaves D01–D12 open.
- [SG-04R component-level implementation progression](SG-04R-lifecycle-restructuring.md) records the authorized lifecycle policy; the conditions remain open and gate activation rather than unrelated implementation.
- [SG-04R preferred implementation decisions](SG-04R-implementation-decisions.md) records technology choices and proposed, unverified numeric defaults for product-owner review.

- [SG-05A controlled local foundation](SG-05A-local-foundation.md) records the owner-approved session policy, migration scope and testing restrictions.
- [SG-05A-META Vercel deployment readiness](SG-05A-vercel-readiness.md) records separate local and hosted-demo profiles, a compatibility register, the sanitized static analytics contract, platform constraints, and approvals still required. It does not authorize hosted protected access or deployment.
- [SG-05H runner provisioning and verification](SG-05H-runner-provisioning.md) specifies offline image acquisition, identity and isolation proof for the disabled runner candidate.
- [SG-P06-R04A proposed production runner and guest-agent contract](SG-P06-R04A-runner-contract.md) consolidates the five implementation decisions pending owner and independent platform/security review.
- [SG-P06-R04C proposed runner contract](SG-P06-R04C-runner-contract.md) revises the historical R04A proposal for focused independent review. Its [frozen digest and decision package](../../codex-evidence/debug-improve/SG-P06-R04C.md) records the seven proposed decisions and the separate implementation and physical-qualification approval boundaries.
- [SG-P06-R04E proposed runner contract](SG-P06-R04E-runner-contract.md) is the frozen R04E.1 successor for focused independent review. Its [digest and decision package](../../codex-evidence/debug-improve/SG-P06-R04E.md) records the synthetic counterexamples and the fixture-only, native and physical approval scopes.
- [SG-P06-R04G proposed runner contract](SG-P06-R04G-runner-contract.md) freezes R04G.1 for independent review of the shared-session admission correction. Its [digest and approval package](../../codex-evidence/debug-improve/SG-P06-R04G.md) records the proposed rule, focused checks and pending dispositions.
- The R04G.1 fixture approval checkpoint is complete with fixture-only implementation authorized against the verified digest. It records the owner decision, both favorable technical receipts and the bounded SG-05H BUILD conditions. [Approval checkpoint](../../codex-evidence/debug-improve/SG-P06-R04I.md) · [Platform receipt](../../codex-evidence/debug-improve/SG-P06-R04J.md) · [Security receipt](../../codex-evidence/debug-improve/SG-P06-R04K.md)
- [SG-05I-G5 Local Engineering consent and transport](SG-05I-G5-ai-consent.md) records the session-bound single-use approval and the disabled HTTPS candidate.
- [SG-GH-01 GitHub Insights integration boundary](SG-GH-01-github-insights.md) records the protected metadata component, disabled live transport and static Hosted Demo fixture.
