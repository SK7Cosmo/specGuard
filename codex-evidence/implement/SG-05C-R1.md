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
