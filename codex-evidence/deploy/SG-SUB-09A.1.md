# Phase 07 | DEPLOY | SG-SUB-09A.1 | Insight-driven automated voice-over

Rendered a separate English narration master at `build/sg-sub-09a1/SpecGuard-0.1.0-showcase-narrated.mp4`. The handoff directory contains the 449-word transcript, structured manifest, SRT, 19 Edge TTS clips, synchronized PCM WAV, reproduction scripts and validation receipt. All 15 SG-SUB-09A screenshots match their approved digests. The original silent master matches its approved SHA-256 and all 7,350 H.264 packet hashes, timestamps and durations match the narrated copy. [Approved SG-SUB-09A checkpoint](SG-SUB-09A.md) · [Validation receipt](SG-SUB-09A.1/validation.json)

## Content review

- Matched the transcript to the original 33 scene windows and captions and reviewed representative frames sampled from the silent master. The review cross-checked the pinned Loan API source, the 679 rule and case link, the native execution scope, the 31 passes and three expected sample failures, the logged empty rejection-reason list and the assertion-linked verdicts. Insufficient reviewed evidence remains Unresolved. [Loan API walkthrough](../test/SG-SUB-08.md)
- The preview describes consent and the earlier AI proposal is identified as an authorized, reopened historical review. The narrated Order audit uses a project-authored fixture. Narration explains the persistence and export workflow and describes why each source of evidence matters. [Historical AI review](../test/SG-SUB-04D.md) · [Original capture evidence](SG-SUB-09A.md)
- The analytics narration uses the 172-execution, 90-known-session snapshot on screen, including the Test filter changing from 20 to 16 records. It keeps development accounting separate from runtime AI and uses the captured GitHub verification and Windows release for the closing. [Windows release evidence](SG-SUB-08A-release.md)

## Generation and validation

Used Python 3.12, FFmpeg 7.1, Edge TTS 7.4.2 and en-US-AndrewNeural at default pace and pitch. Public-facing narration text was sent to Edge TTS. Generated clips total 168.744 seconds including their internal and edge pauses. The script fits full clips inside their assigned contiguous scene windows, checks PCM peaks and quiet edges, normalizes clip loudness, fills silence between segments and stream-copies the approved picture. Early renders exposed two tight windows. Moving the historical AI cue 0.2 seconds earlier and extending the analytics overview window into the phase view accommodated the full clips at natural speed.

The final 29,213,474-byte master is 245 seconds, 1920×1080 at 30 fps, with 48 kHz mono AAC at −17.38 LUFS integrated and −1.74 dBTP. There are zero overlaps and zero scene-boundary violations. FFmpeg decoded both tracks through the end. Chrome 158 played the file, decoded audio and resumed frames after seven seeks. The SRT uses approximate intra-clip cue times. No human listening was performed. The owner can review voice tone, pronunciation and pacing on the local handoff master before authorizing publication.

An offline faster-whisper 1.2.1 review used the base.en model on PCM decoded from the final AAC by FFmpeg. It recovered speech in all 19 windows, including SpecGuard, Codex, GitHub, API, JUnit, AI and the key numerical results. The recognizer rendered some near-homophones as different words, including Git as get and Sol as sole. This checks machine intelligibility. Exact pronunciation and listening quality remain for owner review. The full recognition output and replay code are in the local build directory.

## Reproduction and scope

- Ran `python -I -B scripts/render_showcase_narration.py --manifest build/sg-sub-09a1/narration-manifest.json --ffmpeg <FFmpeg executable> --reuse-clips` with digest-checked clips, and ran `scripts/check_showcase_narration_chrome.py` using the isolated Playwright environment with Chrome. Fresh generation requires Edge TTS and outbound access. Reused clips render offline.
- No product server, hosted demo or Vercel deployment was run for this media task. The public release and approved footage were preserved. No application code, runtime dependencies or activation controls changed. The regenerated analytics JSON is the current development-accounting projection. The recorded footage retains its historical snapshot.
- SG-SUB-09B local media handoff is ready. Publication requires owner authorization.

## Execution tracking

Task SG-SUB-09A.1, execution SG-SUB-09A.1-20261217-01 and Desktop session 01a2851b-6df0-7f63-9150-f59fd8b8b545 started from ececb197cbd7c0a92cc449140e230ad86b354631. Desktop reported gpt-6.2-sol at medium, proportionate to narration authoring, media assembly and independent validation. The registry maps this work to P07 deploy with documentation activity, execution mode unavailable and contemporaneous origin. Model duration, tokens and cost are unavailable. The owner authorized the narrated showcase. Scoped network escalation enabled the free authoring and review tools.

Evidence updates include this note, its validation receipt, the evidence index, lifecycle registry, model ledger, generated report and both generated metrics projections. The report generator validated the ledger and all 17 focused tests passed. The first isolated test invocation could not resolve the repository packages. Adding the repository root to that isolated process resolved collection.
