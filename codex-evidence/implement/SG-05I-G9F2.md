# Phase 04 | BUILD | SG-05I-G9F2 | Independent Git Child-Process Observation

**Both Git criteria are observed at offline BUILD scope.** The actual Local Engineering workflow met the two canonical oracles under Linux syscall observation. The native Windows regressions verify the product responses independently of that trace. Native Windows syscall behavior and product acceptance remain unverified. D01–D12 stay OPEN.

## Entry and applicability

December 4, 2026 (Asia/Calcutta). The existing `feat/sg-05i-g9-offline-verification` worktree was at `530b94c224b36ca4055328a92e0896c86c7cc95b`, matching the local `main` merge base, with an empty index. The ten modified and seven untracked files matched the combined G9/G9F work. The G9 matrix and G9F update matched their recorded hashes. The report-import recovery implementation, test and earlier review evidence remain intact. [G9 report](SG-05I-G9.md) · [G9 reconciliation](SG-05I-G9-reconciliation.csv) · [G9F report](SG-05I-G9F.md) · [G9F reconciliation](SG-05I-G9F-reconciliation.csv)

Task `SG-05I-G9F2`, execution `SG-05I-G9F2-20261204-01`, session `01a240e4-a7ca-7b01-99ca-c0dbaf20d28c`. Registry `P04 / build / testing / default / contemporaneous`. The developer confirmed GPT-6.2 Sol / High. Independent child attribution and cross-platform evidence scoping justify the model and effort. Whole-task duration, tokens and cost were unavailable.

The original `SG-R032-AC01` case requires refusing a relative escape, a symbolic link and a submodule path, and excluding the outside sentinel from the audit. `SG-R032-AC02` requires rejecting separate missing or malformed inputs before activation with the affected commit or object and a reason, leaving source unchanged, preventing external retrieval, and preserving the earlier audit and evidence. Each case ID matches its criterion ID. The approved language and D06 oracle are platform-neutral. Linux observations can support the bounded BUILD disposition when the actual workflow executes the entire oracle. The Windows drive, reparse-point and process environment branches still require separate native proof for a Windows D06 platform claim. The pin to Python 3.12 in project metadata also requires replay before claiming a supported Linux profile. [Original test plan](../../docs/TEST_PLAN.md#p0-acceptance-cases) · [Requirements](../../docs/REQUIREMENTS.yaml) · [D06 register](../../docs/adr/SG-03D-m3-mandatory-conditions.md) · [Git contract](../../docs/adr/SG-04R-implementation-decisions.md)

## Environment and observer qualification

`wsl.exe --list --verbose` identified Ubuntu WSL2. The distribution had native Git 2.53.0, `strace` 6.19, Linux `6.18.58.1-microsoft-standard-WSL2` x86-64, PyYAML 6.0.3 and SQLite 3.46.1. UID 1000 worked with `ptrace_scope=1` because `strace` launched its own children. The session did not change that setting or install software. Linux Python 3.14.4 is outside the project's Python 3.12 requirement. It loaded the actual repository's `LocalWorkflow`, `LocalGitRepository`, session, analyzer and SQLite code. The existing locked HTTPX 0.28.1 pure-Python module was available from the existing workspace dependency directory. The Python-only fixture used the native analyzer. The supplied existing Windows Node path met the configuration's installed-tool check, and no Windows Node process ran in the recorded product cases. Linux lacked FastAPI, Uvicorn and Playwright, so the traced entry point is the actual session-authorized `LocalWorkflow` core, with the protected browser and HTTP boundary replayed separately on Windows Python 3.12.7.

The probe ran from a disposable archive with the candidate bytes overlaid from the worktree. Fixtures, temporary object-reader stores and SQLite were on the Linux `/tmp` filesystem. The Git adapter SHA-256 `afcc59327266b84f33817d04aa6724e214435ead5f74a44efe7127026a1e62b8` matches the worktree and is recorded in the receipt. All fixture manifests target a local native Git executable. A synthetic remote points only at the traced run's loopback sentinel. Fixture revisions are deterministic Git objects created with plumbing in the disposable store, without executing repository workloads. [Driver](sg05i_g9f2_trace.py) · [Machine-readable receipt](SG-05I-G9F2-observation.json)

`strace --kill-on-exit -ff -ttt -yy -s 160 -o <prefix> -e trace=%file,%process,%network,%memory,read,write,pread64,pwrite64,readv,writev,sendfile,copy_file_range -- <command>` traced each mode in a separate process. Successful Git `execve` and returned clone IDs identify PIDs and descendant traces. The approved read-only source store, generated config and HEAD, loader cache, dynamic libraries, `/dev/null` and IPC were classified independently of Git's arguments. File descriptors distinguish object mappings and pipe writes from source writes. The observer accounts for read-only mappings because Linux Git maps loose objects before parsing. It measures syscalls in the traced tree, with no claim about other processes or kernel page faults.

An explicit Git alias in a separate control launched a trusted Python descendant and exercised three accesses the candidate must refuse and one known write. The trace observed the ordinary outside marker read, the symlink open resolving to the same outside file, the populated submodule file read, and a 24-byte write to a separate control file. The same descendant created two IPv4 sockets. One `connect` returned success and delivered the control message to the loopback receiver; the other returned `ECONNREFUSED` against a bound non-listening port. The successful Git clone event links the control descendant PID to its Git parent. The receiver accepted one control and zero candidate connections. The control took place outside the product intake mode. [Selected syscall evidence](SG-05I-G9F2-trace-excerpt.txt)

## Actual intake observations

| Mode | Attributed Git PIDs | File opens / reads / mappings | Socket and connection events | Actual result |
|---|---|---:|---:|---|
| Observer control | 449 and descendant 450 | 113 / 168 / 92 | 5 | Outside and populated-submodule file reads, a known write, successful and refused connects, one delivery. |
| SG-R032-AC01 | 458, 460 | 28 / 27 / 41 | 0 | The three paths were refused, with two unsupported-entry notices. The audit export excluded both sentinel values. |
| SG-R032-AC02 missing commit | 470, 472, 474, 476 | 52 / 49 / 73 | 0 | 422 `object_missing`, with the requested missing commit in the reason. |
| SG-R032-AC02 malformed tree | 482, 484, 486, 488 | 53 / 52 / 79 | 0 | 422 `malformed_tree`, identifying the tree object. |
| SG-R032-AC02 mismatched blob | 497, 499, 501, 503 | 56 / 54 / 82 | 0 | 422 `object_digest_mismatch`, identifying the blob object. |

In each candidate case, Git mapped the expected fixture object read-only. No Git child opened the outside marker, symlink path or populated submodule. The Git-open classifier observed writes to IPC and no write-enabled file opens on source. The source inventory of relative paths, symlink targets and file digests was equal after each run. No candidate Git process spawned an applicable descendant. Each invalid pin used a fresh product process against the same durable audit. The prior report reopened and the complete export retained the same SHA-256 `edc3d9a332338e267ece9e93f0e6ee0ed5ea3c3922c9ba1063bce091bee044ad`. Git's rejected `cat-file` instance ended with `SIGKILL` from the adapter's process cleanup after a bounded refusal. The prior valid reader exited normally and the Local Workflow returned the precise refusal. The test cross-checks actual calls and loopback arrivals separately from the product's reported status.

The first execution passed the descendant controls but its positive candidate read assertion looked only for `read` and `pread64`. The corrected capture added `%memory`, exposing the expected `mmap`. The second stopped on the test's assumption that every Git reader exits zero, while the trace recorded the product's deliberate cleanup after missing-object rejection. The final execution verifies that difference and passed five modes. These were harness corrections, with no change to the Git adapter. The raw initial and corrected captures are retained under `build/g9f2-01a240e4/observations/first` and `observations/qualified`. The qualified five-mode result is under `observations/replay`, with 36 raw per-PID files. Each digest was independently matched against the copied [receipt](SG-05I-G9F2-observation.json).

To reproduce from the workspace root in WSL with the existing disposable checkout and dependency paths, use a fresh output directory.

```sh
python3 -I -B build/g9f2-01a240e4/codex-evidence/implement/sg05i_g9f2_trace.py \
  --output build/g9f2-01a240e4/observations/replay-new \
  --python-packages .venv/Lib/site-packages \
  --node '/mnt/c/Program Files/nodejs/node.exe'
```

## Evidence disposition

| BUILD disposition | G9F | G9F2 |
|---|---:|---:|
| Observed offline criteria | 38 | 40 |
| Partial offline criteria | 2 | 0 |
| Externally blocked criteria | 13 | 13 |
| Offline scenario rehearsals | 3 | 3 |
| Externally blocked scenarios | 2 | 2 |

The two Git dispositions reflect the Linux oracles plus the native Windows functional replay, with independent native Windows syscall proof still outstanding for supported-profile gate qualification. `SG-R036-AC01` remains observed from G9F. Formal status remains pending in every row. The 68 case mappings and prior scenario rehearsal taxonomy are preserved. [G9F2 update](SG-05I-G9F2-reconciliation.csv)

## Windows regressions and packaging

The Windows replay uses the same disposable archive with the G9F product changes overlaid. Chrome 158.0.8127.107 is configured under both `SPECGUARD_WORKSPACE_BROWSER` and `SPECGUARD_TEST_BROWSER`, with `SPECGUARD_TEST_BROWSER_VERSION` pinned. The Windows tests use scoped disposable loopback and existing pinned dependencies.

| Check and command | Result |
|---|---|
| Focused `python -u -E -s -B` with `unittest` selection of `test_git_snapshot`, `G9OfflineTests.test_snapshot_scope_refuses_non_source_entries_at_protected_boundary`, `G9OfflineTests.test_invalid_pins_preserve_reviewed_audit_and_do_not_modify_source`, and `test_g9f_recovery` | 12/12 in 27.176 s. The recovery browser observed the same interrupted report reason and duplicate-free retry. |
| `python -u -E -s -B -m unittest discover -s tests -v` | 266 distinct tests passed in 327.101 s, with zero failures or skips. Includes the 12 focused cases, the five preserved G9 checks, and 19 Playwright cases including the ingress browser correctly configured. Replays do not increase the distinct count. |
| `python -u -E -s -B codex-evidence/review/sg05i_<group>_checks.py -v` | All 24 historical checks passed (G4A 11, G4C 3, G5C2 6, G5C3 1 and G6C 3). G8R 5/5 and G8C 6/6 passed. G8C consumed fresh browser and case receipts from the current suite. |
| `python -u -I -B codex-evidence/review/sg05i_g8c2_checks.py Closure -v` | 4/4, including 58 individual observation mutations, coordinated substitutions and partial promotion controls. The separate `CheckoutRepro -v` command returned its expected historical failure on the obsolete byte-inequality premise. |
| `python -u -I -B codex-evidence/review/sg05i_g8c3_checkout.py` | All four byte pins survived `true`, `false` and `input` checkout modes. The verifier rejected all 15 corrected-clone mutations and the historical no-attributes checkout. |
| `npm.cmd test --prefix frontend` and strict TypeScript | 5/5 frontend tests. `node specguard/_static/node_modules/typescript/lib/tsc.js --noEmit --allowJs --checkJs --strict --target ES2022 --module NodeNext --moduleResolution NodeNext --lib ES2022,DOM,DOM.Iterable` passed for the `frontend/components` workflow, local and controlled `.mjs` clients. |
| `python -I -B codex-evidence/implement/sg05i_g7_check_manifest.py` and `python -I -B experiments/sg04r/validate_documents.py` | 54 requirements, all 68 mappings, 53 P0 criteria, five scenario IDs, 12 open gates and 364 validated local links. An independent join checked all 58 G7/G9/G9F/G9F2 rows and matched all 36 recorded trace hashes to the capture. |
| `python -E -s -B -m scripts.generate_model_report` and `python -E -s -B -m unittest discover -s tests -p test_generate_model_report.py -v` | Ledger validated, report and metrics regenerated, and 16/16 generator tests passed. |
| `npm.cmd run build --prefix frontend`, `npm.cmd run build:controlled --prefix frontend`, `npm.cmd run build:hosted --prefix frontend` and `python -I -B codex-evidence/implement/sg05i_g8_verify.py --exports` | All three builds passed on the final ledger. Each export had 15 files and nine resolved resources. Zero Hosted Demo matches for 155 preserved markers. An independent scan found zero hits for 48 receipt and fixture identifiers and 10 named markers. The report-recovery control is compiled into Local Engineering only. |
| Final Playwright rerun on the newly built assets | `test_g8_offline.HostedExportTests` and `test_g9f_recovery.ReportRecoveryTests` passed 2/2 in 7.845 s. These overlap the full suite. |
| `.venv/Scripts/ruff.exe check` and `format --check` on the trace driver, and `git diff --check` | Passed. Git issued LF-to-CRLF warnings for regenerated development analytics files. |

Both tracked analytics files and all three exported copies have SHA-256 `1554c262e85a31e130a5ab2f072f27442e4dcfc7ea66fe01c99a84cabbe68cd2`. Final builds and logs are in `build/g9f2-01a240e4`. Local Engineering and Hosted Demo were checked separately. Live Vercel behavior remains outside the observed scope.

## Readiness and changed files

**Ready for consolidated independent BUILD review of the offline evidence.** D06's designated toolchain, parser and host-platform qualification remains open, including native Windows child traces and an approved Python 3.12 Linux run if Linux is to be supported. D12 still needs its independent joined fixture and applicable gate dispositions. G10 controlled HTTPS and G11 real runner prerequisites are unchanged. Live Groq and real runner execution stay disabled. Formal product acceptance is pending.

- Added `codex-evidence/implement/SG-05I-G9F2.md`, `SG-05I-G9F2-reconciliation.csv`, `SG-05I-G9F2-observation.json`, `SG-05I-G9F2-trace-excerpt.txt` and `sg05i_g9f2_trace.py` under the same directory.
- Updated `PLANS.md`, `docs/design/SG-05I-G1-p0-gap-matrix.md`, `codex-evidence/EVIDENCE_INDEX.md`, `codex-evidence/models/LIFECYCLE_REGISTRY.yaml` and `codex-evidence/models/MODEL_USAGE.csv`.
- Regenerated `codex-evidence/models/MODEL_REPORT.md`, `codex-evidence/models/MODEL_METRICS.json` and `frontend/public/analytics/model-metrics.json`. Product source and the G9/G9F reports and reconciliation artifacts retain their prior bytes. The project index, refs and remote state remain at entry.
