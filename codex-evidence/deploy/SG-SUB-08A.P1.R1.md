# Phase 07 | DEPLOY | SG-SUB-08A.P1.R1 | Final Independent Packaging Review

**CONDITIONALLY APPROVED.** The exact Windows candidate passes the packaging, notice, runtime carry-forward and remote tag checks. Publication remains conditional on a written owner confirmation that the owner owns or has permission to publicly distribute the shipped SpecGuard code and packaging, Order fixture and Loan API bundle and specification. The previous authorization was limited to material for which the owner holds rights. The source revision contains no project-wide license grant. No material technical defect was observed. [Original qualification](SG-SUB-08A.md) · [Runtime review](SG-SUB-08A.R1.md) · [Owner acceptance](SG-SUB-08A-publication.md) · [Notice remediation](SG-SUB-08A.P1.md)

## Archive and notice review

Independently read both ZIPs and checksum sidecars without invoking the build script or its verifier. The corrected `dist/sg-sub-08a-p1/SpecGuard-0.1.0-windows-x64.zip` has **5,376,973 bytes** and SHA-256 `26c74265c543d4f5add3182cc04b9ef40cace85bcc3aecddf9f253c55d228d3a`. The sidecar matches exactly. All 454 manifest paths, sizes and SHA-256 digests and ZIP CRCs passed. The old sidecar and its 450 manifest entries passed. There were 449 unchanged payload entries, one updated `THIRD-PARTY-NOTICES.md` and the four added licenses. There were no removals. The manifest changed only in `files` and `packaging_task`. Compared 54 shipped files to pinned Git objects, including the app sources, sample inputs, favicon and frozen analytics.

Fetched the four exact npm release tarballs and checked each against its registry SHA-512 integrity value. The ZIP licenses matched those tarballs byte for byte. For the three MIT packages, the package licenses also matched the upstream Git tags. Checked the named copyright attribution and permission terms. The SWC package contained the full Apache-2.0 text and SWC contributors' copyright, with no separate NOTICE file in that npm release.

| Shipped license | Bytes | SHA-256 |
| --- | ---: | --- |
| core-js 3.38.1, MIT | 1,064 | `51aff0fa92ac49e01ce6ba0fed992b0a34f8afe15203dd5f38c43f9e88b0167b` |
| whatwg-fetch 3.0.0, MIT | 1,061 | `05a4adff1d99954f18ed2ef89d47b4567cdba599635ddbe9393a95b9d48b2643` |
| object-assign 4.1.1, MIT | 1,119 | `6fb9754611c20f6649f68805e8c990e83261f29316e29de9e6cedae607b8634c` |
| @swc/helpers 0.5.23, Apache-2.0 | 10,836 | `d96eba1f1881334d50ffc144276dfa98e147a415e7c591ecdfcb81680361dc91` |

The exact Next.js source release identifies the three polyfill versions. The prior P1 browser module inventory identifies SWC helpers in the unchanged client chunks. [Next.js polyfill manifest](https://raw.githubusercontent.com/vercel/next.js/v16.4.6/packages/next-polyfill-nomodule/package.json) · [core-js license](https://github.com/zloirock/core-js/blob/v3.38.1/LICENSE) · [whatwg-fetch license](https://github.com/github/fetch/blob/v3.0.0/LICENSE) · [object-assign license](https://github.com/sindresorhus/object-assign/blob/v4.1.1/license) · [SWC npm version](https://www.npmjs.com/package/@swc/helpers/v/0.5.23)

## Project provenance and authority

- **SpecGuard.** The release uses source from `020595845de1eedf382e44678ba479716a1fe119`. The project and Codex-assisted implementation records support project origin. Project authorship and public hosting do not establish a public redistribution grant. Confirm the owner's authority for the shipped project code and packaging. [GitHub licensing guidance](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository)
- **Favicon.** The original SG-SUB-07 session `01a28409-4745-7763-b266-97847902e462` records drawing the letters `SG` in Windows Consolas via System.Drawing, then wrapping the 32 × 32 raster PNG in an ICO. Reproduced it in memory from those recorded parameters. Both the Git asset and the shipped ICO matched SHA-256 `46266953d54fe836b4ed796693c87867bd990041168b29e424bb6424cb61aaec`. This resolves the earlier uncertainty about its creation. The package distributes the raster wordmark without a font file. [Microsoft font redistribution guidance](https://learn.microsoft.com/en-us/typography/fonts/font-faq)
- **Order export.** `7463387` introduced the source, tests, specification and authored JUnit as inline synthetic fixtures in the project. The shipped code recreates pin `40ba8c18d9167b4b1bec4656aa80cc0afb20cbff`. No external fixture source was identified. The owner's confirmation should cover the full fixture.
- **Loan API.** The ZIP contains the exact project bundle and specification. The sample has a single synthetic-author root commit `3c04a45b9afe098b45c3ca04a758270be8013997`, tree `fc20624f3555aeccc17b4f3d395618b9ecf89709`, and no license file in the root tree. Its creation and handoff identify it as an owner-controlled standalone project sample. The owner's confirmation should cover the bundle and specification. [Loan creation evidence](../implement/SG-SUB-04C.md) · [Sample handoff](../implement/SG-SUB-04C/native-runner-handoff.md)

## Release readiness

The prepared notes identify the Windows x64 Local Engineering ZIP and sidecar, Windows 11 x64, PowerShell 7, CPython 3.12.7 x64, Node.js 26.3.0 x64, Git, uv, a current browser, PyPI access or a populated cache, the exact source commit and both sample pins. They accurately record the submission-specific same-host acceptance. A separate clean Windows machine, VM or user environment was not tested. One non-blocking maintainer-doc issue remains. The rebuild command uses `dist/sg-sub-08a`, the baseline archive's folder. If publishing that command, change the destination to a fresh folder or omit the maintainer section from the public body.

Reused the prior exact-source empty-cache online setup, native suite, sample, persistence and reset evidence and the P1 corrected-ZIP sign-in and staging smoke. All runtime payload bytes are identical, so no additional launch or qualification was needed.

`git ls-remote --exit-code --tags` returned status 2 with no refs for `v0.1.0` or its peeled form. The anonymous GitHub tag endpoint returned 404 and the approved commit endpoint returned 200. The tag was unused when checked. Recheck its availability at publication. This review did not modify the ZIP or notes, create a tag, upload assets, publish or start SG-SUB-09. [Git ls-remote status](https://git-scm.com/docs/git-ls-remote#Documentation/git-ls-remote.txt---exit-code)

## Execution tracking

Task `SG-SUB-08A.P1.R1`, execution `SG-SUB-08A.P1.R1-20261217-01`, Desktop session `01a284a2-e526-7d41-91e6-430d399f1b64`, P07 `deploy`, activity `review`, execution mode `unavailable`, record origin `contemporaneous`. Starting commit `020595845de1eedf382e44678ba479716a1fe119`. Desktop reported `gpt-6.2-sol` at `medium`, appropriate for exact archive and provenance review. Duration, token use and cost are unavailable.

Working checks are in `build/sg-sub-08a-p1-r1`. This review used fresh checks and upstream sources in the same Desktop thread as remediation. A scoped escalation allowed read-only npm and GitHub requests. The deferred projection registers the review before adding its ledger row. Two runs of `python -B -m scripts.generate_model_report` produced identical outputs at 171 records. All 17 report-generator tests and `git apply --check` passed. The consolidated patch SHA-256 is `6e6ebea18700c829be81ff7f25156b802cea07605665380ca31beac49286bb7e`. Prior projections and the approved release analytics retain their bytes.
