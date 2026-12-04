# Phase 04 | BUILD | SG-05I-G8C3 | Independent Checkout Portability Closure

**G8C2-01 CLOSED. The G8 controlled component PR is ready for developer publication.** The four exact-byte pins survive a fresh checkout under the tested Git configurations. The verifier still rejects changed evidence. All four prior component findings retain their closed dispositions.

## Entry and candidate

December 4, 2026, Asia/Calcutta. The feature branch `feat/sg-05i-g8-offline-product`, HEAD, local main, origin/main tracking ref and merge base were all at `00442ddd86206d3aaf0c397144e14922c7a037f2`. This verifies the local baseline. The project index was empty. Read G8C2 and G8F3 and inspected the root attributes. All 54 previous review files match the completed G8F3 entry snapshot. The older G8C2 scratch report predates its final regression addendum. The G8C2 driver and all other review files match that older copy too. Current verifier, contract and matrix match the preserved G8C2 inputs byte-for-byte. [G8C2](SG-05I-G8C2.md) · [G8F3](../implement/SG-05I-G8F3.md)

Task `SG-05I-G8C3`, execution `SG-05I-G8C3-20261204-01`, session `01a23c70-5e66-78c2-81fa-105a8cfec2f8`. Recorded model `gpt-6.2-sol`, reasoning effort `medium`, from the current turn metadata. Medium fits scoped deterministic checkout verification. Registry `P04 / build / review / default / contemporaneous`. Whole-turn duration, tokens and cost were unavailable.

## Git round trips and closure

`python -I -B codex-evidence/review/sg05i_g8c3_checkout.py` made four separate scratch source repositories and four independent clones. In each source it set local Git config, ran real `git add` and `git commit`, cloned with `--no-checkout`, set local receiver config and ran detached checkout. The three corrected repositories committed the actual candidate `.gitattributes`. The historical repository omitted it. Global and system configuration were excluded from the scratch test, with `core.eol=crlf` set in every source and recipient. No clone used `.git/info/attributes`. The project repository was not used as the destination for any Git mutation. The initial local clone attempt hit Git's bundled shell IPC restriction. The scoped rerun completed outside AppContainer with local paths only. [Attributes](../../.gitattributes) · [Independent clone driver](sg05i_g8c3_checkout.py)

| `core.autocrlf` | Candidate attributes used | Original, staged blob, committed blob and checkout | Handoff |
|---|---|---|---|
| true, historical | No | All four source and blob hashes agreed. All four checked-out files converted to CRLF. Contract checkout SHA-256 was `f73d48d3f8ae9df9a374bfd3dd54c679f4103dfcad3cc3c7c697ffd7eeba34b4`, the original G8C2-01 value. | Rejected at the raw contract hash. |
| true | Yes | All four byte representations matched each trusted digest below. Ordinary text converted to CRLF. | Authentic and restored passed. Five mutations rejected. |
| false | Yes | All four byte representations matched each trusted digest below. Ordinary text stayed LF. | Authentic and restored passed. Five mutations rejected. |
| input | Yes | All four byte representations matched each trusted digest below. Ordinary text stayed LF. | Authentic and restored passed. Five mutations rejected. |

| Protected path | Original, staged, committed and corrected checkout SHA-256 | Historical checkout SHA-256 |
|---|---|---|
| `codex-evidence/implement/SG-05I-G8F-handoff-contract.json` | `45ecaa3c7100c9c89b8955baf4ecbf8b6cea9290c0aaae0a077ad15108141b7e` | `f73d48d3f8ae9df9a374bfd3dd54c679f4103dfcad3cc3c7c697ffd7eeba34b4` |
| `codex-evidence/review/SG-05I-G8R.md` | `55fe2a0fa0d6f93e98f34889cc80a6ba91bf4a663344923473b842b3404e9ab7` | `c3f369abd2209bb2b64c91288dfdbaf017620a85fb8dbd5b34c0580534f1289b` |
| `codex-evidence/review/sg05i_g8r_checks.py` | `09b5505a164549fbfa604cd6728f2fdc0bc0c4a77da103ef8a4e318912e094b6` | `8471d7faee567332a75a4242a5f021f50c73c25688b25b8fd3da18f3f4b41e4f` |
| `codex-evidence/implement/sg05i_g8_verify.py` | `f78f6203af2f8a160a6949290925421ce1f55edcc432dde40de578f50a2e743e` | `9ce873601ccddbb3d044066bcf24884c1e81479597374147540ac0c4a94baf54` |

The four exact, root-relative attribute patterns produced `text=set` and `eol=lf`, with `filter` and `working-tree-encoding` unspecified. The rules left all four attributes unspecified for the unrelated lockfile, requirements, text control, existing PNG and mixed-byte fixture. The PNG and the synthetic control containing a UTF-8 BOM, mixed line endings, NUL and a non-UTF-8 byte survived add and checkout exactly. The ordinary text control continued to follow the selected Git mode.

Each corrected clone rejected a changed MVP-01 outcome, byte additions to the contract and each raw-pinned G8R artifact, and a coordinated edit to the matrix, browser receipt and its declared digest. Restoring the original inputs made each handoff pass. The verifier SHA and both trusted contract/matrix anchors remain unchanged. All 53 original criteria and five scenario IDs remain bound. The reviewed 35 observed and five partial offline criteria and three rehearsals remain BUILD dispositions.

The preserved historical `CheckoutRepro` also ran against the actual candidate attributes. It stopped at its explicit assertion that the checkout bytes **differ** from the originals. That failure premise was invalidated by byte equality, before the driver's verifier call. This executed historical control is recorded separately from the affirmative add/commit/clone checks. The first invocation from the archived subdirectory inherited the enclosing project Git repository and could not serve as an isolated historical red. The independent no-attributes clone established the historical red. No new material defect was demonstrated.

## Regression preservation

The checks ran in disposable `build/g8c3` with Python 3.12.7, SQLite 3.45.3, Git 2.53.0.windows.2, Node 26.3.0, Chrome 158.0.8127.107, Playwright 1.65.2 and TypeScript 5.9.3. Windows IPC approval covered synthetic loopback, local browser checks and scratch Git operations. Provider checks used mocks or socket-free fixtures. Runner controls remained inert.

| Check | Result |
|---|---|
| `python -E -s -B -m unittest discover -s tests -v` | 260/260 passed in 228.248 s, zero skips. Includes remediator checkout regression, protected dispatch/reopen, durable recovery and browser coverage. |
| `python -E -s -B codex-evidence/review/sg05i_<group>_checks.py -v` | 24 historical checks passed (G4A 11, G4C 3, G5C2 6, G5C3 1, G6C 3). G8R 5/5 and G8C 6/6 passed, including fresh receipts for the two receipt checks. |
| `python -I -B codex-evidence/review/sg05i_g8c2_checks.py Closure -v` | 4/4 passed, including 58 individual text mutations, coordinated substitution and reviewed-update checks. The separate historical red premise and affirmative checkout replay are recorded above. |
| `npm.cmd test --prefix frontend` and strict TypeScript checks | 5/5 frontend tests passed. The TypeScript CLI passed `--noEmit --allowJs --checkJs --strict --target ES2022 --module NodeNext --moduleResolution NodeNext --lib ES2022,DOM,DOM.Iterable` for `workflow.mjs`, `local-client.mjs` and `controlled-client.mjs`. |
| `npm.cmd run build`, `npm.cmd run build:controlled`, `npm.cmd run build:hosted` | Three static builds against the final ledger. |
| `python -I -B codex-evidence/implement/sg05i_g7_check_manifest.py` | 54 requirements and 68 criterion pairs. All 53 original P0 criterion IDs, five scenario IDs, and 12 open gates confirmed. |
| `python -E -s -B -m unittest discover -s tests -p test_generate_model_report.py` and `python -E -s -B -m scripts.generate_model_report` | 16/16 generator tests passed. Report and metrics regenerated from validated ledger. |
| `python -I -B experiments/sg04r/validate_documents.py` | Passed with 68 traceability rows and 349 local links. |
| `python -I -B codex-evidence/implement/sg05i_g8_verify.py --exports` | Passed on final scratch and installed profiles. Each export had 15 files and nine resolved index resources. Hosted Demo contained zero matches for 151 protected markers and 43 fresh receipt identifiers and digests. Hydrated Hosted Demo isolation passed again over loopback (1/1, 1.181 s). Live Vercel behavior remains unverified. |

The three installed export file sets matched their fresh builds by SHA-256. The two tracked metrics copies and three built assets share SHA-256 `658aa4dca77baa3bc508789de1067bc287c559b2d66dcf037746b9f567dcfe28`. Hosted HTML contained 53 distinct tasks, 79 contemporaneous records and 23 known sessions from the validated 81-row ledger. Ruff lint and format passed on the independent clone driver. Git diff validation passed, the project index is empty and candidate files match entry.

## Changed-file inventory

- Added `codex-evidence/review/SG-05I-G8C3.md` and `codex-evidence/review/sg05i_g8c3_checkout.py`.
- Updated `PLANS.md`, `codex-evidence/EVIDENCE_INDEX.md`, `docs/design/SG-05I-G1-p0-gap-matrix.md`, `codex-evidence/models/LIFECYCLE_REGISTRY.yaml` and `codex-evidence/models/MODEL_USAGE.csv`.
- Regenerated `codex-evidence/models/MODEL_REPORT.md`, `codex-evidence/models/MODEL_METRICS.json` and `frontend/public/analytics/model-metrics.json`.
- Rebuilt ignored static profiles `frontend/out`, `frontend/out-controlled` and `frontend/out-hosted`. Scratch holds the clone comparison JSON, test logs and previous exports.

## Readiness decisions

| Decision | Verdict |
|---|---|
| G8 controlled component PR | **READY for developer publication** |
| Offline capability activation | **WITHHELD** pending designated evidence and developer disposition |
| Controlled HTTPS verification | **BLOCKED** pending approved receivers and an independent observer |
| Real runner activation | **BLOCKED** pending approved isolation and verification |
| SG-05J entry | **NOT READY** |
| Product P0 acceptance | **PENDING** |

All D01–D12 remain OPEN. Scope remains independent BUILD closure.

## Proposed manual publication

Run in PowerShell from the project root with an authenticated GitHub CLI. The staged check reads raw blobs directly from the index and compares them to the independent review hashes before committing. The first staging rehearsal found one pre-existing blank line at the end of the preserved G8C2 report. The commands allow just that whitespace rule for that file and verify its exact staged hash. The corrected checks passed for all 38 proposed paths in a disposable clone.

```powershell
$branch = 'feat/sg-05i-g8-offline-product'
if ((git branch --show-current) -ne $branch -or
    (git rev-parse HEAD) -ne '00442ddd86206d3aaf0c397144e14922c7a037f2' -or
    (git diff --cached --name-only)) { throw 'Unexpected branch, baseline or index' }
$files = @(
  '.gitattributes'
  'PLANS.md'
  'codex-evidence/EVIDENCE_INDEX.md'
  'codex-evidence/models/LIFECYCLE_REGISTRY.yaml'
  'codex-evidence/models/MODEL_METRICS.json'
  'codex-evidence/models/MODEL_REPORT.md'
  'codex-evidence/models/MODEL_USAGE.csv'
  'docs/design/SG-05I-G1-p0-gap-matrix.md'
  'frontend/public/analytics/model-metrics.json'
  'specguard/local_workflow.py'
  'tests/test_local_workflow.py'
  'tests/test_local_workflow_reference.py'
  'tests/test_g8_offline.py'
  'tests/test_g8f_browser.py'
  'tests/test_g8f_case_evidence.py'
  'tests/test_g8f_dispatch.py'
  'tests/test_g8f_handoff.py'
  'tests/test_g8f2_observations.py'
  'tests/test_g8f3_checkout.py'
  'codex-evidence/implement/SG-05I-G8.md'
  'codex-evidence/implement/SG-05I-G8-case-results.csv'
  'codex-evidence/implement/SG-05I-G8-fixture-oracles.json'
  'codex-evidence/implement/SG-05I-G8F.md'
  'codex-evidence/implement/SG-05I-G8F-approved-case-observation.json'
  'codex-evidence/implement/SG-05I-G8F-browser-observation.json'
  'codex-evidence/implement/SG-05I-G8F-handoff-contract.json'
  'codex-evidence/implement/SG-05I-G8F2.md'
  'codex-evidence/implement/SG-05I-G8F3.md'
  'codex-evidence/implement/sg05i_g7_check_manifest.py'
  'codex-evidence/implement/sg05i_g8_verify.py'
  'codex-evidence/review/SG-05I-G8R.md'
  'codex-evidence/review/SG-05I-G8C.md'
  'codex-evidence/review/SG-05I-G8C2.md'
  'codex-evidence/review/SG-05I-G8C3.md'
  'codex-evidence/review/sg05i_g8r_checks.py'
  'codex-evidence/review/sg05i_g8c_checks.py'
  'codex-evidence/review/sg05i_g8c2_checks.py'
  'codex-evidence/review/sg05i_g8c3_checkout.py'
)
git add -- $files
if ($LASTEXITCODE) { throw 'Staging failed' }
git diff --cached --check -- . ':(exclude)codex-evidence/review/SG-05I-G8C2.md'
if ($LASTEXITCODE) { throw 'Staged diff check failed' }
git -c core.whitespace=-blank-at-eof diff --cached --check -- codex-evidence/review/SG-05I-G8C2.md
if ($LASTEXITCODE) { throw 'Staged diff check failed' }
@'
from hashlib import sha256
from subprocess import check_output

pins = {
    "codex-evidence/implement/SG-05I-G8F-handoff-contract.json": "45ecaa3c7100c9c89b8955baf4ecbf8b6cea9290c0aaae0a077ad15108141b7e",
    "codex-evidence/review/SG-05I-G8R.md": "55fe2a0fa0d6f93e98f34889cc80a6ba91bf4a663344923473b842b3404e9ab7",
    "codex-evidence/review/sg05i_g8r_checks.py": "09b5505a164549fbfa604cd6728f2fdc0bc0c4a77da103ef8a4e318912e094b6",
    "codex-evidence/implement/sg05i_g8_verify.py": "f78f6203af2f8a160a6949290925421ce1f55edcc432dde40de578f50a2e743e",
}
for path, expected in pins.items():
    blob = check_output(["git", "cat-file", "blob", ":" + path])
    actual = sha256(blob).hexdigest()
    if actual != expected:
        raise SystemExit(f"{path}: staged SHA-256 {actual} != {expected}")
    fields = check_output(["git", "check-attr", "--cached", "-z", "text", "eol", "--", path]).split(b"\0")[:-1]
    if dict(zip(fields[1::3], fields[2::3], strict=True)) != {b"text": b"set", b"eol": b"lf"}:
        raise SystemExit(f"{path}: staged attributes differ from review")
    print(actual, path)
historical = check_output(["git", "cat-file", "blob", ":codex-evidence/review/SG-05I-G8C2.md"])
if sha256(historical).hexdigest() != "28f032e827bf3db2430a34c5ddbdf99a0164f400429703f65137e4b2d2a74cda":
    raise SystemExit("G8C2 report differs from the preserved bytes")
'@ | python -I -
if ($LASTEXITCODE) { throw 'Staged evidence verification failed' }
git diff --cached --stat
git commit -m "Complete SpecGuard G8 controlled offline integration"
if ($LASTEXITCODE) { throw 'Commit failed' }
git push --set-upstream origin $branch
if ($LASTEXITCODE) { throw 'Push failed' }
gh pr create --repo SK7Cosmo/SpecGuard --base main --head $branch --draft --title "Complete G8 controlled offline integration" --body "Independent BUILD review closed the G8 component findings. Evidence records 35 observed and five partial offline criteria and three rehearsals. D01-D12 remain open. See codex-evidence/review/SG-05I-G8C3.md."
```
