# Phase 04 | BUILD | SG-05H-PR-R1 | START chronology remediation

December 13, 2026, Asia/Calcutta. P04 / build / remediation / default / contemporaneous. Starting commit `399b20a59443aed36a65ba3e9ed7bdc979f5539d` on `feat/sg-05h-fixture-runner` in SpecGuard-PR. Codex Desktop reported `gpt-6.2-sol / medium`, proportionate to the bounded timing predicate and focused reproductions. Session `01a26d5e-35d6-7923-885b-8cae7341fd87` and execution `01a26e11-70b9-7ba3-a7d6-bb6e6c5cc832`. The owner authorized the P2 review correction. Usage measurements were unavailable.

The SHA-1 positive transcript, with only `StartClock.accepted_guest_tick` set to 0, accepted one START on the original code despite validated SYNC_ACK reporting `g0 = 2_000_000_000`. The separate modeled launch guard also accepted tick 0. R04G.1 requires a validated same-boot SYNC sample, acceptance after validated input and orderly host shutdown, and an exclusive cutoff. The accepted interval is `g0 <= tick < cutoff`. Equal samples can represent ordered events at one timer tick. [Approved clock rule](../../docs/adr/SG-P06-R04G-runner-contract.md#d-run-04--proof-only-authority)

The transcript validator retains g0 and the frozen validated clock on the same attested binding. It uses that clock for START acceptance and the STARTED report. The modeled launch guard retains g0 after its existing boot, clock, session authority and lease checks pass. Both deny before incrementing the accepted counter. [Transcript validator](../../specguard/runner_v2.py) · [Launch fixture](../../specguard/runner_v2_fixture.py)

The two new tests failed on pre-fix acceptance, then passed with all 19 fixture tests and 41 existing runner regressions. Coverage includes tick 0, g0 minus one, equality at g0, an interior tick, the existing exclusive cutoff, and a matching STARTED frame after rejection. Rejected acceptance recorded no START or first execution and no new durable evidence. The SQLite evidence snapshot was identical after reopen. All 17 report tests passed. No frozen oracle, historical receipt or publication log changed. The approved analytics blobs remain in the parent history. The two regenerated copies agree and carry one attributable execution in the same session. Native execution remains disabled and D01–D12 stay OPEN.

```powershell
python -E -s -B -m unittest discover -s tests -p 'test_runner_v2*.py' -v
python -E -s -B -m unittest discover -s tests -p 'test_runner.py' -v
python -E -s -B -m unittest discover -s tests -p 'test_generate_model_report.py' -v
python -E -s -B -m scripts.generate_model_report
```
