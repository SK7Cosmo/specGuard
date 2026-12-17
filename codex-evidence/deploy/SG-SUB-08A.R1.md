# Phase 07 | DEPLOY | SG-SUB-08A.R1 | Focused Independent Release Review

**Conditionally approved for owner-authorized publication.** The exact candidate passed identity, first-time online setup, and the focused Windows runtime checks. No material package defect was found. The historical clean-Windows acceptance item needs explicit owner disposition, and the owner needs to confirm distribution rights and authorize publication. [Original qualification](SG-SUB-08A.md) · [Independent receipt](SG-SUB-08A.R1/receipt.json)

## Candidate and provenance

`SpecGuard-0.1.0-windows-x64.zip` is 5,369,819 bytes. Its SHA-256 is `a4912f7a6165cedc2fff3c286c28b70b974820328dc43155be4ce0be1200fcf3`, matching the checksum sidecar and owner-provided identity. All 450 manifest-listed files matched size and SHA-256. The only unlisted entry is the manifest itself. The ZIP's source and pinned inputs matched 52 files read independently from Git archive. Six packaging files matched the release templates. Reassembly from the retained Local export and parser staging directory produced the identical ZIP. The frontend was not rebuilt independently.

The proposed `v0.1.0` tag targets application and frontend source `020595845de1eedf382e44678ba479716a1fe119`. The release notes correctly describe the ZIP as adding SG-SUB-08A packaging files and built assets around that source. The tag's automatic source archives are separate from the runnable ZIP. GitHub returned a successful Engineering verification run for the exact source query. The packaged 164-execution analytics JSON matched the source and the approved hash. [Engineering verification](https://github.com/SK7Cosmo/SpecGuard/actions/runs/50060149882)

Verified the Loan Git pin `3c04a45b9afe098b45c3ca04a758270be8013997`, tree `fc20624f3555aeccc17b4f3d395618b9ecf89709`, pinned lock, bundle and specification digests. Verified the generated Order Git pin `40ba8c18d9167b4b1bec4656aa80cc0afb20cbff` and its authored fixture report. Both sample repositories had local Git objects without alternates.

## Windows setup and runtime

Windows x64 build 26300, PowerShell 7.7.0, CPython 3.12.7, uv 0.11.21, Git 2.53.0.windows.2, Node 26.3.0 and Chrome 158.0.8127.108. Package and private state paths both contained spaces. A process-local PATH selected installed prerequisites. Python, Git, uv, node, virtual-environment and provider overrides were cleared for setup. Setup used fresh app and Loan environments and a dedicated uv cache. Developer cache and environment files were left alone.

| Check | Independent observation |
| --- | --- |
| Online setup | The first network-restricted attempt stopped at DNS for a locked wheel on `files.pythonhosted.org`. Automatic approval review initially rejected a network-enabled retry due to its usage limit. The later network-enabled run succeeded from an empty cache and was repeated successfully from a second untouched extraction with a second empty cache. The shipped script installed 17 app and 22 Loan packages and passed both import checks. |
| Offline fallback | `Setup.ps1 -Offline` succeeded with a private copy of the prior wheel cache. The runtime checks used those new environments and the shipped launcher. |
| Authentication | In a Windows interactive pseudo console, the launcher printed the IPv4 loopback URL and one-time code. Chrome received the expected signed-out 403, then authenticated with the printed code. A plain pipe-based automation attempt showed the documented interactive terminal requirement. |
| Loan run | Staged six requirements and 13 criteria against the approved pin. Native execution completed with 31 passes, three expected failures, zero skips and zero errors. The generated JUnit hash and process log were checked, and the report matched the run's origin. |
| Reopen and reset | A second unpacked copy reopened the same audit with a new terminal sign-in and exported byte-identical JSON. SQLite integrity was OK. `-Fresh` opened a new workspace with no staged baseline and a separate database. The original database hash stayed identical. |
| Order | Authenticated, staged the exact fixture pin and imported the authored JUnit. The report had a matched origin. |
| Checkout independence | Python imported SpecGuard from the extracted package and dependencies from the new app environment. The launcher used the setup-created profile, parser, Git inputs and Loan environment. The development checkout remained present on the machine. |

The focused replay covers the requested release operations. The same ZIP's earlier qualification contains the five Loan assertion reviews, review verdicts and wider prerequisite checks. No separate Windows machine, VM or clean Windows user environment was available. [Earlier extracted-package receipt](SG-SUB-08A/receipt.json)

## Distribution, instructions and storyboard

The bundle contains the five locked parser packages with their upstream license files and 134 frontend license or notice files, including Next.js, React and React DOM licensing and Next.js bundled notices. Python wheels and external tools are installed separately. The application revision has no project-wide license grant. Confirm that the owner can distribute the app and both sample assets.

The quickstart identifies the exact Python and Node versions, PowerShell 7, Git, uv, browser, full extraction, execution policy, interactive terminal, loopback, expected sample failures and state handling. Setup and Launch use a separate state root, a state lease and explicit tool resolution. No material undeclared prerequisite or hardcoded development path was observed. In the published install notes, point users to official prerequisite downloads and state that public HTTPS wheel downloads may reach `files.pythonhosted.org`. Replace the stale published validation wording with the observed online and same-host results. [Quickstart](../../release/windows/QUICKSTART.md) · [Maintainer release notes](../../release/windows/RELEASE-NOTES.md)

The 4:45 storyboard preserves the protected Loan audit from pinned intake through trace, preview, case, native evidence, review, verdict and reopen. Its separate engineering segment preserves ledger phase and model filtering, activity and outcomes, timeline and task evidence at the release SHA. The prior AI footage and optional Hosted Demo footage have their own labels. This review ends at storyboard preservation. [Storyboard](../test/SG-SUB-08/SG-SUB-09-storyboard.md)

## Acceptance and publication

SG-SUB-08A acceptance item 2 requires “Validate on another Windows machine or clean Windows user environment.” The qualification handoff also calls for the exact ZIP on a clean Windows x64 machine or VM. The development-host checks here do not fulfill that environment requirement. For this challenge submission only, the owner can approve substituting the observed exact-ZIP Windows x64 extraction, fresh state, locked install from empty cache and independently replayed core paths, supported by the same ZIP's existing wider qualification. Record the amendment and the remaining clean-environment limitation. [Acceptance item 2](../test/SG-SUB-08/SG-SUB-08A-handoff.md#sg-sub-08a-acceptance)

1. Record the owner-approved environment amendment, confirmation of app and sample distribution rights, and explicit publication authorization. Update the release body with observed validation and source/packaging identities.
2. Verify the approved ZIP and sidecar again. Confirm that `v0.1.0` is unused on the remote and that Engineering verification succeeded on the full source SHA.
3. Create a draft on `SK7Cosmo/SpecGuard` titled **SpecGuard 0.1.0 for Windows**. Choose new tag `v0.1.0` at full SHA `020595845de1eedf382e44678ba479716a1fe119`. Attach the exact `SpecGuard-0.1.0-windows-x64.zip` and `SpecGuard-0.1.0-windows-x64.zip.sha256`. Include the installation instructions, application/profile scope, provenance, validation outcome and remaining environment limitation. Verify both asset names and the target in the draft.
4. Publish after approval. Check that the remote tag resolves to the approved SHA, then download both assets signed out. Check the ZIP size and hash against the approved values and downloaded sidecar.
5. Use `https://github.com/SK7Cosmo/SpecGuard/releases/tag/v0.1.0` as the primary submission link.

## Execution tracking

Session `01a284a2-e526-7d41-91e6-430d399f1b64`, execution `SG-SUB-08A.R1-20261217-01`, P07 `deploy`, activity `review`, execution mode `unavailable` and record origin `contemporaneous`. Desktop reported `gpt-6.2-sol` at `medium`. Medium fit the focused provenance and cross-layer runtime checks. Starting commit `020595845de1eedf382e44678ba479716a1fe119`. Duration and usage measurements are unavailable.

Private working files live in `build/sg-sub-08a-r1`. `verify.py` performed archive and Git source comparisons, `TestSetup.ps1` isolated the online and offline attempts, and `functional.py` drove the packaged launcher and browser. Reassembled with `python -B -m scripts.build_windows_release` using the retained staging inputs. The deferred projection registers the review task before adding its only ledger row. Its report and metrics were regenerated twice with `python -B -m scripts.generate_model_report` and produced identical output at 168 records. Ran `python -B -m unittest discover -s tests -p test_generate_model_report.py` with 17 passes. The consolidated patch passed `git apply --check`. The existing deferred patch, tracked ledger and analytics files retain their previous bytes. The receipt captures the new row and output hashes.
