# Phase 07 | DEPLOY | SG-SUB-08A | Owner Acceptance and Publication

**Windows acceptance closed for this submission. Publication blocked by redistribution review.** The owner accepted the SG-SUB-08A.R1 findings on 2026-12-17 and authorized publication of the reviewed ZIP and checksum sidecar subject to satisfactory redistribution verification. The exact 5,369,819-byte ZIP and checksum sidecar still match SHA-256 `a4912f7a6165cedc2fff3c286c28b70b974820328dc43155be4ce0be1200fcf3`. Application source `020595845de1eedf382e44678ba479716a1fe119`. [Independent review](SG-SUB-08A.R1.md)

## Submission-specific amendment

For this challenge submission only, the owner replaced SG-SUB-08A acceptance item 2's separate Windows machine or clean Windows user requirement with validation of the exact ZIP through fresh isolated extractions, empty private dependency caches, first-time online setup, both sample workflows, persistence and non-destructive reset on the available Windows host. SG-SUB-08A.R1 supplies the observed passing results for those checks. **A separate clean Windows machine, VM or user environment was not tested.** The historical handoff retains its original wording. [Historical acceptance item 2](../test/SG-SUB-08/SG-SUB-08A-handoff.md#sg-sub-08a-acceptance) · [Independent runtime and setup receipt](SG-SUB-08A.R1/receipt.json)

## Redistribution review

| Content | Evidence and disposition |
| --- | --- |
| SpecGuard app and packaging | The shipped source is traceable to the owner's repository and the packaging files to the SG-SUB-08A templates. The pinned tree has no project-wide license grant. The owner's message grants conditional publication authority. Repository history and that conditional authority do not establish the complete rights-holder chain for redistribution. An express confirmation of ownership or permission covering the shipped app and packaging is still needed. |
| Order export | The shipped `specguard/sample_audit.py` contains project-authored synthetic source, tests, specification and JUnit. `scripts/prepare_sample_audit.py` generates the recorded pin. There is no separate license grant. Include this fixture in the owner's rights confirmation. |
| Loan API | The project records identify this as a standalone owner-controlled project sample with one synthetic-author root commit. The bundle contains code, tests, configuration, documentation and its dependency lock. The separate specification is project-authored. The root tree has no license file. Include the bundle and the specification in the owner's rights confirmation. [Sample provenance](../implement/SG-SUB-04C.md) · [Owner-controlled sample handoff](../implement/SG-SUB-04C/native-runner-handoff.md) |
| Shipped third-party files | The archive contains the upstream license texts for Next.js, React, React DOM, the five parser packages and the TypeScript third-party notices. Python dependencies and base tools are installed separately. The shipped Next.js polyfill has a missing required third-party notice, detailed below. |

The exact ZIP includes `frontend/out/_next/static/chunks/polyfills-42372ed130431b0a.js`, SHA-256 `0973c1d64c88adc8e3c950410cb58b288f72118d5965b78049438deb8f2f9683`. It matches byte for byte the retained Next.js `dist/build/polyfills/polyfill-nomodule.js`. The chunk identifies `core-js` 3.38.1 and includes a link to the license. A ZIP-wide file and byte scan found the copyright attribution only in that chunk, and the chunk lacks the MIT permission text. The upstream license requires inclusion of the copyright and permission notice in copies or substantial portions. The current ZIP's link and general Next.js attribution leave that condition unresolved. [core-js 3.38.1 license](https://github.com/zloirock/core-js/blob/v3.38.1/LICENSE) · [GitHub guidance on unlicensed repositories](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository)

Publication stopped at the rights gate. No draft, tag, upload or publication was performed. The local `v0.1.0` tag is absent. The remote tag query could not resolve `github.com` in the restricted shell. An authoritative remote tag check and signed-out asset verification remain for a release that clears the gate. The approved ZIP and checksum bytes were preserved.

The narrow corrective path is to obtain the owner's rights confirmation, include the complete applicable polyfill notices in a separately authorized packaging-only candidate, and verify the new manifest, ZIP checksum and notice inventory before publication. That path requires a new approved checksum. The current authorization covers only the original bytes.

## Execution tracking

P07 `deploy`, activity `review`, execution mode `unavailable`, record origin `contemporaneous`. Session `01a284a2-e526-7d41-91e6-430d399f1b64`, execution `SG-SUB-08A-20261217-02`, start `020595845de1eedf382e44678ba479716a1fe119`. Desktop reported `gpt-6.2-sol` at `medium`, appropriate to the bounded asset and provenance review. Duration, tokens and cost are unavailable.

Checked Git source and sample tree provenance, recomputed the candidate SHA-256 and size and scanned the ZIP with Python's `zipfile`. Compared the embedded polyfill to the staged Next.js file and checked upstream license terms. The owner intervention was the submission-specific acceptance amendment and conditional publication authorization. Deferred tracking adds this execution after the existing SG-SUB-08A.R1 projection. Regenerated and validated the model report and both metrics at 169 records, with 17 report-generator tests passing and the consolidated patch passing `git apply --check`.

The ledger and regenerated outputs are in `build/sg-sub-08a-publication/deferred tracking`. The consolidated patch SHA-256 is `0c066737fb4cfc1e478ce686e7fd7dbe228bc77cca8ae6023946f85ff0e409dd`. The previous deferred projection and tracked analytics bytes were preserved.
