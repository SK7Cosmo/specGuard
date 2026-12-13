# Controlled SG-05H disabled fixture component PR handoff

**Prepared for owner authorization to publish.** The independent fixture approval is bound to `a56d26db3f806a5f451b2d6a7663ecba2bb2c628`. The metadata/reporting commit `4058c06ba666d917ac85fb68e841fbb7ef29982c` has that fixture commit as its sole parent. The shared branch and index retain their opening state. [Independent closure receipt](SG-05H-B02F2-R.md) · [Metadata evidence](SG-05H-B02F2-META.md)

## Exact PR inputs

| Input | Binding |
| --- | --- |
| Local base for the fixture chain | `d34217c99489d3de6606865f98b79b8385c21107` |
| Approved fixture | `a56d26db3f806a5f451b2d6a7663ecba2bb2c628`, tree `76cedc65f83e24cc5d15944f828588f2008ea5ef`, direct parent `da556bb0a5369b3e2e3a9dd64b52109488bd69a4` |
| Separate metadata/reporting commit | `4058c06ba666d917ac85fb68e841fbb7ef29982c`, tree `13929fc1bec3fc24651a75e731e65530609cc4b3`, ref `refs/heads/codex/sg-05h-fixture-metadata` |
| Incremental metadata bundle | SHA-256 `9e5ff0a35544a047435d45c777fb909268ba25dbbf686fc6c1c6aa8fdd9af8b1`, requires the approved fixture commit |
| Canonical JSON and Hosted Demo mirror | SHA-256 `e7f186f5f783033280c8e81992c9e451a936b53b3dd482d80a89692201f7373a` for each |

The fixture chain is available in the BUILD, B02F and B02F2 bundles in that order. The incremental metadata bundle was verified and imported into a second disposable Git database. Reproduce byte comparisons from Git blobs or an archive with `core.autocrlf=false`, since Windows archive settings can substitute CRLF for published LF text. [BUILD bundle](SG-05H-B01-build/candidate.bundle) · [B02F bundle](SG-05H-B02F/candidate.bundle) · [B02F2 bundle](SG-05H-B02F2/candidate.bundle) · [Metadata commit on GitHub](https://github.com/SK7Cosmo/SpecGuard/commit/4058c06ba666d917ac85fb68e841fbb7ef29982c)

The metadata commit touches only the generator and its tests, static analytics and its tests, recording instructions, ledger and lifecycle registry, generated reports and metrics, and this task's evidence and index entry. It carries six already-recorded executions from the shared ledger beyond the fixture tree's 121 rows plus one new execution. The working evidence index also retains the later fixture closure entries. Carry the BUILD, B02, B02F, B02F-R, B02F2 and B02F2-R records and their packet inventories as bound evidence in the publication handoff. Preserve their bytes and paths. [B02 review](SG-05H-B02.md) · [B02F-R receipt](SG-05H-B02F-R.md) · [Consolidated attachment inventory](SG-05H-B02F2-R/SHA256SUMS)

## Proposed PR description

**Title** Add the disabled Runner V2 fixture component

The fixture implements the approved inert D-RUN-01–06 behaviors for the V2 codec, synthetic confinement and authority, exact source and READY, custody, and recovery in test-owned SQLite. Independent review closed B02-01 through B02-04 on the pinned fixture. The last fixture commit changes only the two collection harness cases so each denial runs after READY, accepted START and modeled execution. Both cases withheld collection, added zero durable evidence and preserved all SQL rows on reopen. Both predicate omissions triggered the intended assertion failures.

The separate metadata commit canonicalizes Codex development model and reasoning-effort labels in reports and Hosted Demo filters. It retains historical ledger rows and leaves version-ambiguous model family labels distinct. The exact fixture commit passed 17 fixture methods and 41 runner regressions, reproduced all 412 frozen observations, preserved the other 222 transition rows and passed both collection negative controls. The metadata bundle replay passed 17 report-generator and eight frontend tests. Local Hosted Demo static export passed and emitted the canonical filter options and 128 matching records.

Full product regression, Local Engineering and Hosted Demo browser verification, and Vercel deployment verification remain open. Local Engineering and native execution stay disabled. Hosted Demo stays static and synthetic. D01–D12 remain OPEN. [Product verification record](SG-05H-B02.md#product-regression-and-browser-result) · [Native readiness boundary](SG-05H-B02F2-R/NATIVE_READINESS.md)
