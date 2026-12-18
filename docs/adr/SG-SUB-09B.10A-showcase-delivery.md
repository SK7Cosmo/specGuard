# SG-SUB-09B.10A public showcase delivery

## Decision

Use the existing `SK7Cosmo/SpecGuard` Vercel project, root directory `frontend`, and current public URL. The Vercel-only static showcase export uses the Hosted Demo application profile. The showroom is its root, the saved audit is at `/hosted-demo`, and the existing dashboard remains at `/development-analytics`. The ordinary `build` and `build:hosted` entry points retain their workspace roots. The showcase build stages original product imagery and the approved media solely into `frontend/out-showcase`.

Publish the approved revised MP4 and matching narration SRT as distinct public GitHub v0.1.0 release assets after written owner approval. Supply their exact URLs and SHA-256 digests to the Vercel build. The build downloads those bytes anonymously, verifies the digests, converts SRT timestamps to WebVTT, and copies the MP4 unchanged to the static output. Same-origin native video playback uses Vercel's static CDN, with no media proxy or paid storage dependency. The build fails if media is missing or the digest mismatches. The 29.2 MB SG-SUB-09A.1 preview is within Vercel's stated static upload limits. Production serving, range requests and playback must be verified after deployment. [Vercel limits](https://vercel.com/docs/limits) · [Vercel static files](https://vercel.com/docs/build-output-api/primitives)

## Production handoff

1. Complete revised SG-SUB-09B media validation. Review the final MP4 and SRT and confirm their exact hashes and public release asset names. The owner has directed that the SG-SUB-09A.1 master be used for local preview only.
2. Obtain owner authorization to publish the two revised assets on the existing release without modifying its Windows ZIP, checksum, tag or existing assets. Confirm both anonymous downloads match the authorized hashes.
3. Set these build environment variables on the existing Vercel project for the intended deployment environments. These are public asset coordinates and integrity pins, not credentials.

   | Variable | Required value |
   | --- | --- |
   | `SPECGUARD_SHOWCASE_VIDEO` | Exact approved GitHub v0.1.0 narrated MP4 release asset URL |
   | `SPECGUARD_SHOWCASE_VIDEO_SHA256` | Approved MP4 SHA-256 |
   | `SPECGUARD_SHOWCASE_CAPTIONS` | Exact approved GitHub v0.1.0 narration SRT release asset URL |
   | `SPECGUARD_SHOWCASE_CAPTIONS_SHA256` | Approved SRT SHA-256 |

4. Obtain owner authorization for the reviewed source commit, preview and production deployment. The versioned `frontend/vercel.json` sets `npm run build:showcase` and `out-showcase`. Retain `npm ci`, Node 26, static framework preset and clean URLs. Review exact-commit CI, build and deployment source SHA before promotion. Do not promote any deployment containing provisional media.
5. With a fresh unauthenticated browser, verify the production page, media playback/seek, fullscreen, caption availability, range response, screenshots, Windows ZIP SHA-256, repository link, dashboard interaction and saved demo at 1440px and 390px. Run `scripts/check_showcase_browser.py --url https://spec-guard-audit.vercel.app --chrome <Chrome> --output build/sg-sub-09b-10a-public --video-sha256 <approved MP4 digest> --analytics-sha256 <committed analytics digest>`. Record deployment ID, exact Git commit, CI, production alias, and public verification receipts. Preserve the previous deployment reference for rollback.

For local qualification, use absolute paths to approved MP4 and SRT files in the four corresponding environment variables. Run `npm.cmd run build:showcase --prefix frontend` from the repository root and then `scripts/check_showcase_browser.py --directory frontend/out-showcase --chrome <Chrome> --output build/sg-sub-09b-10a`. The verification driver uses the bound loopback filesystem and an ephemeral static server with HTTP range support. Neither local build nor tests publish data.

## Final candidate handoff (SG-SUB-09B)

The owner-approved recording scope was refined to the genuine public SpecGuard repository, distinct from the standalone Loan API bundle. The revised 245-second master and matching 51-cue SRT are locally qualified. The following are the intended public coordinates and pins, subject to owner's exact-asset approval.

| Build variable | Intended value |
| --- | --- |
| `SPECGUARD_SHOWCASE_VIDEO` | `https://github.com/SK7Cosmo/specGuard/releases/download/v0.1.0/SpecGuard-0.1.0-showcase-narrated.mp4` |
| `SPECGUARD_SHOWCASE_VIDEO_SHA256` | `a62d4831c5ac562e04c5c32b1d52f1d0e5a3301b35da2e7e3479d5f406361fce` |
| `SPECGUARD_SHOWCASE_CAPTIONS` | `https://github.com/SK7Cosmo/specGuard/releases/download/v0.1.0/SpecGuard-0.1.0-showcase-narration.srt` |
| `SPECGUARD_SHOWCASE_CAPTIONS_SHA256` | `6470a0f871d4108cf4241194432190a5f289b7d06dcf771e7e5b06028da28236` |

The local `build/sg-sub-09b/SpecGuard-0.1.0-showcase-narration.srt` is a digest-matched copy of `narration.srt` with the intended public asset name. The exact production asset URLs and environment settings remain pending. [Final media and verification checkpoint](../../codex-evidence/deploy/SG-SUB-09B.md).
