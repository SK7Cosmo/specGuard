# Phase 04 | BUILD | SG-05C-R1 | Preserve Nested Markdown Criterion Headings

- Date 2026-11-28, Asia/Kolkata. Execution `SG-05C-R1-20261128-01`, registry phase `P04` / `build`, activity `remediation`, mode `default`, origin `contemporaneous`.
- Codex session `01a2233b-7883-7f03-b664-e0ffa3feb56b` from `CODEX_SESSION_ID`. The user confirmed Sol / Medium (`GPT-6.2 Sol` / `Medium` in the ledger). Medium effort fits the bounded parser change and the byte-offset and inspection checks at an untrusted-input boundary. Duration, tokens and resource use were unavailable.
- Started from a clean worktree on `feat/sg-05c-requirement-dna` at `780e24e37943ac71edad8c31cd9b79782e8f8728`, also the reviewed head. [SG-05C implementation evidence](SG-05C.md).

## Review and resolution

The native Codex review flagged a P2, “Retain nested headings within Markdown criterion sections,” on `specguard/specification.py` lines 222–223. The GitHub review thread was open when fetched. [PR #1](https://github.com/SK7Cosmo/SpecGuard/pull/1) · [Inline review comment 4728124086](https://github.com/SK7Cosmo/SpecGuard/pull/1#discussion_r4728124086).

The approved contract defines level-two ATX requirement headings and level-three criterion headings containing explicit expected outcomes. Fences and comments do not create structural headings. SG-R001-AC01 checks requirement/criterion grouping and SG-R004-AC01 requires exact retained source spans. A level-four heading already recognized by the tokenizer is inside the corresponding criterion until a level-three or shallower heading. Its loss is a confirmed defect. The reviewer's proposal to collect descendants up to that boundary was an implementation suggestion. [PRD](../../docs/PRD.md) · [Requirements](../../docs/REQUIREMENTS.yaml) · [Test plan](../../docs/TEST_PLAN.md).

The original parser split at every recognized heading and assembled each criterion from only its immediate body. The fix appends recognized descendant heading lines and their bodies in source order and ends the span at the first level-three or shallower heading, or EOF. The text assembly uses the existing comment-filtered lines and fence handling. The span still slices the original byte buffer, and the raw and derived inspection paths still run before staging succeeds. Heading counts, line and byte bounds, record grammar, requirement scopes, and byte-derived identity retain their existing rules.

The repro returned only `Return status 200.` and `SourceLocation(27, 65, 3)`. After the fix it also returns `#### Required payload` and `The body must contain an id.`, with `SourceLocation(27, 120, 3)` covering the exact original CRLF bytes. The second fixture covers multiple level-four headings, levels five and six, adjacent criteria, a new requirement and a plain criterion without a final newline. Existing canonical Markdown and YAML cases also ran.

## Verification

The local checks use the existing Windows Python 3.12.7 virtual environment, Git 2.53.0.windows.2, installed dependencies, and synthetic fixtures. Git fixtures use disposable repositories. HTTP tests use an ephemeral loopback listener. Run the commands from the repository root with `.venv/Scripts/python.exe` and `.venv/Scripts/ruff.exe` for Python and Ruff.

| Check | Observed result |
|---|---|
| `python -B -m unittest` with the two new Markdown test methods selected | Before the production edit, both tests failed across six text/span subtests. The plain criterion passed its subtests. |
| `python -B -m unittest tests.test_specification tests.test_git_snapshot -v` | 17 passed. The run included exact bytes and digest, repeatability, existing parser bounds, raw and derived secret inspection, and canonical catalog cases. |
| `python -E -s -B -m unittest discover -s tests -v` with permitted loopback | 53 discovered, 52 passed, 1 skipped. The sandboxed attempt stalled at the asynchronous authority tests and was stopped after the permitted run. Real HTTP, fresh-process session proofs and denial of protected routes passed. The browser test requires Chrome 157.0.8103.79. Installed Chrome is 158.0.8127.37, so the browser variable was left unset. |
| `ruff check` and `ruff format --check` over `specguard` and the SG-05C test files | Passed. |
| `uv --no-cache --offline lock --check --no-python-downloads --python .venv/Scripts/python.exe` | Passed with 21 locked packages. |
| `python -B experiments/sg04r/validate_documents.py` | Passed. The approved baseline has 54 requirements, 68 criteria and all 12 mandatory conditions open. |
| `python -B -m unittest tests.test_generate_model_report` | 16 passed, covering invalid records and sanitized report output. |
| `python -B -m scripts.generate_model_report` and `git diff --check` | Passed. Repeat generation was byte-stable. Both metrics copies were identical and omitted the session ID, execution ID, starting commit, review comment ID and private ledger fields. Git emitted configured line-ending notices only. |
| `npm.cmd run build --prefix frontend` | Next.js 16.4.6 static export passed. Canonical, public and exported metrics shared SHA-256 `d2522c6ae33a601bac0cb05bdae0bcfccbd0c5099de09f5196275c2ade5f900e`. The export had no API directory. |

## Scope and disposition

Production and test edits are limited to `specguard/specification.py` and `tests/test_specification.py`. No runtime dependency, configuration, requirement or activation policy changed. The Local Engineering profile exercises only staged parsing and existing gated routes. The Hosted Demo profile consumes the sanitized static metrics asset. No Vercel deployment was exercised. D01–D12 remain open, including the prior SG-05C limitations on integrated intake, sink capture, independent review and persistence. No protected capability was activated.

Evidence updates are this record, `EVIDENCE_INDEX.md`, `models/LIFECYCLE_REGISTRY.yaml`, `models/MODEL_USAGE.csv`, `models/MODEL_REPORT.md`, `models/MODEL_METRICS.json`, and `frontend/public/analytics/model-metrics.json`. The evidence checkpoint skill was unavailable in the installed skill catalog. Codex used the GitHub connector for read-only review lookup, patch edits, and controlled PowerShell checks. The user confirmed model metadata. The work stayed on the existing branch, with no commit, push, merge or next work package.

Keep PR #1 open for the authorized update and re-review. Resolve the P2 thread after the remediation is on the PR head and verified there. The documented activation conditions remain open.

## Follow-up native review, 2026-11-29

This continues the same SG-05C-R1 execution and Codex session with the previously confirmed GPT-6.2 Sol / Medium settings. The clean branch started this turn at `78bc2db0f9750b49c97e46ca0a6a29cfcb764e46`, the reviewed PR head. GitHub showed both new threads open. The original nested-heading thread was open and marked outdated. [PR #1](https://github.com/SK7Cosmo/SpecGuard/pull/1).

| Finding | Validation and fix |
|---|---|
| [P1 · Password assignments after bare CR](https://github.com/SK7Cosmo/SpecGuard/pull/1#discussion_r4728168341) | Confirmed under SG-R004-AC02. Python's multiline start anchor only recognized LF, so ignored content after bare CR could bypass derived inspection and be retained in the original bytes. The raw rule now recognizes the start of input and positions following CR or LF. The bounded review also reproduced misses at a UTF-8 BOM and in ignored ATX headings and line-leading comments. The same rule covers those prefixes and accepts empty labels followed immediately by a comment closer. Raw scanning uses the existing byte buffer and preserves the exact bytes and digest of accepted input. |
| [P2 · Comment delimiters inside code spans](https://github.com/SK7Cosmo/SpecGuard/pull/1#discussion_r4728168347) | Confirmed under SG-R001-AC01. The scanner opened a cross-line comment at a literal opener and could swallow a later criterion. On each physical line it now skips matched equal-width backtick spans when looking for comment openers. Unmatched and escaped openers stay literal. Real comments still carry state across lines and the first actual comment still delimits heading IDs. Nested headings, criterion boundaries and original-byte source spans were verified. |

The bounded review checked interaction with real comments, escaped or unmatched backticks, mixed-width runs, criterion ID boundaries, raw and derived inspection, and literal line breaks. The backtick lookup records the final run by width to avoid rescanning unmatched openers. Existing fence handling, input bounds and parser structure were retained. Inline backtick handling is confined to one physical line. Multi-line code spans and full CommonMark parsing remain outside this line-oriented implementation. Detector coverage remains limited to the candidate classes and patterns. Integrated intake and sink evidence remain open.

| Check | Observed follow-up result |
|---|---|
| Three new specification test methods | All three failed before their production fixes. The test matrix covers LF, CRLF, CR-only and mixed endings, labeled assignments in headings, body and ignored comments, BOM handling, exact clean bytes and digest, one- and two-backtick spans, real comments, nested headings and adjacent criteria. |
| `python -E -s -B -m unittest tests.test_specification tests.test_git_snapshot -q` | 20 passed, including the earlier nested-heading regressions and canonical fixtures. |
| `python -E -s -B -m unittest discover -s tests -v` with permitted loopback | 56 discovered, 55 passed, 1 skipped. Real HTTP and protected-route denials passed. Installed Chrome 158.0.8127.37 still differs from the test pin 157.0.8103.79. |
| Ruff lint and format, offline `uv lock --check`, `experiments/sg04r/validate_documents.py`, and `git diff --check` | Passed. The validator confirmed 54 requirements, 68 criteria and D01–D12 open. |
| `python -E -s -B -m scripts.generate_model_report` and `tests.test_generate_model_report` | The existing execution row was updated in place. Report regeneration yielded the same Markdown and sanitized JSON bytes because the aggregate inputs did not change. All 16 report-generator tests passed. |
| `npm.cmd run build --prefix frontend` | Static export passed. The exported analytics asset matched the canonical and public metrics hashes. The export had no API directory. No hosted deployment was exercised. |

Follow-up edits are limited to `specguard/specification.py`, `tests/test_specification.py`, this evidence record and the existing `models/MODEL_USAGE.csv` row. The evidence checkpoint skill remains unavailable. Sandbox escalations were limited to local loopback for full-suite runs. There was no task, branch, dependency, or activation change. No protected capability was activated and no commit, push, merge or next package began.

PR #1 is pending an authorized branch update and verification on its updated head. Keep the review threads open until the fixes are visible and verified there. D01–D12 remain open.
