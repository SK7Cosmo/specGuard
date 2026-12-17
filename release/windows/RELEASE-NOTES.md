# SpecGuard 0.1.0 for Windows

Recommended GitHub tag `v0.1.0`, matching the application version. This is the Local Engineering Windows x64 ZIP for the Codex challenge. It includes the prebuilt interface, locked syntax tooling, the Order export fixture and the pinned Loan API sample. No build step or API key is required on the judge's machine.

## Install

On Windows 11 x64 use PowerShell 7, CPython 3.12.7 x64, Node.js 26.3.0 x64, Git for Windows, uv and a current desktop browser. Compare the ZIP's SHA-256 with the attached checksum, then extract the full archive. From PowerShell run `.\Setup.ps1` and `.\Launch.ps1 -Sample Loan` or `.\Launch.ps1 -Sample Order`. Setup needs PyPI access or a populated uv cache. Open the printed loopback URL and enter the one-time code. See QUICKSTART.md inside the ZIP for the sample sequences, custom public repository profiles, reopening and non-destructive reset.

## Scope and identity

- Runnable asset `SpecGuard-0.1.0-windows-x64.zip`, 5,376,973 bytes, SHA-256 `26c74265c543d4f5add3182cc04b9ef40cace85bcc3aecddf9f253c55d228d3a`. Verify the hash against `SpecGuard-0.1.0-windows-x64.zip.sha256`. The automatically generated source archives are separate downloads.
- Application and frontend source commit `020595845de1eedf382e44678ba479716a1fe119`. The ZIP adds SG-SUB-08A packaging files around that source. SG-SUB-08A.P1 updates only the packaged third-party notices and manifest. The application, frontend build and shipped sample inputs retain their qualified bytes.
- Order export commit `40ba8c18d9167b4b1bec4656aa80cc0afb20cbff`. Its JUnit is an authored example.
- Loan API commit `3c04a45b9afe098b45c3ca04a758270be8013997`, tree `fc20624f3555aeccc17b4f3d395618b9ecf89709`. The Windows native runner generates JUnit for the fixed approved suite. The expected findings are 31 passes and three failures. The sample specification and bundle digests are in the ZIP's manifest.
- Public pinned repository auditing supports synthetic specification intake, static indexing, JUnit import, assertion review, verdicts, persistence and JSON export. Live provider dispatch and GitHub API transport stay gated. The packaged Loan AI preview is keyless. The native worker runs only the fixed Loan suite.
- The Vercel Hosted Demo is a separate static preview with recorded outcomes.

## Validation status

The qualified Windows x64 release installed successfully from empty private uv caches using fresh application and Loan environments. Online setup needs HTTPS access to PyPI and its wheel host `files.pythonhosted.org`. Interactive browser checks on the available Windows development host covered terminal sign-in, both sample workflows, the pinned Loan suite, audit reopen and non-destructive reset. The owner accepted this isolated same-host validation for this challenge submission. A separate clean Windows machine, VM or user environment was not tested. The corrected ZIP passed a focused terminal sign-in and Loan staging smoke test. Its 454 manifest entries and bundled notice corrections passed the final packaging review.

## Maintainer build and publication

Run from the maintainer checkout that contains the SG-SUB-08A.P1 packaging script and notices. Build from a clean archive of the application commit. Use a new isolated local directory with enough path headroom and no exclamation marks in the build path. Preserve the approved frontend analytics file in that archive. Write the build output to the new staging directory.

```powershell
$sha = '020595845de1eedf382e44678ba479716a1fe119'
$stage = '<absolute isolated build directory>'
New-Item -ItemType Directory -Path $stage | Out-Null
$tar = Join-Path $stage 'source.tar'
git archive --format=tar --output=$tar $sha frontend specguard
tar.exe -xf $tar -C $stage
npm.cmd ci --prefix "$stage/frontend" --ignore-scripts --no-audit --no-fund
npm.cmd ci --prefix "$stage/specguard/_static" --ignore-scripts --no-audit --no-fund
npm.cmd run build --prefix "$stage/frontend"
python -B -m scripts.build_windows_release $stage (Join-Path $stage 'release-output')
```

Check each exit status. Inspect the ZIP and its manifest and qualify the exact built bytes in a new Windows extraction. Review the bundled notices and confirm the owner's distribution rights for the app and sample assets. The source revision has no project-wide license grant. Verify the asset names, checksums, same-host validation limitation and independent review disposition in the release notes before publishing.

After separate owner authorization, create a draft GitHub Release titled **SpecGuard 0.1.0 for Windows** with tag `v0.1.0` targeting the full approved application SHA above. Confirm that the tag is unused and that the published release target matches the manifest. Add the installation and scope sections, with the observed validation status. Attach `SpecGuard-0.1.0-windows-x64.zip` and `SpecGuard-0.1.0-windows-x64.zip.sha256`. GitHub's automatically generated source archives are separate downloads. Confirm the runnable asset can be downloaded by a signed-out judge and that the downloaded bytes match the approved checksum. Use the runnable release URL for the primary submission. Obtain approval before including optional preview or video links.
