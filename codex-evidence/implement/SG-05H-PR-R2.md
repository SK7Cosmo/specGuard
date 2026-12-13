# Phase 04 | BUILD | SG-05H-PR-R2 | Protocol denial and readiness

December 13, 2026, Asia/Calcutta. `P04 / build / remediation / default / contemporaneous`. Starting commit `c72aae2254e3d8a07f899c2c571adf61023b2954` on `feat/sg-05h-fixture-runner` in SpecGuard-PR. Codex Desktop reported `gpt-6.2-sol / medium`, proportionate to a bounded state and launch-boundary check. Session `01a26d5e-35d6-7923-885b-8cae7341fd87`, execution `01a26e1b-ddae-7840-9ea0-17deb3b0815f`. The owner authorized the P2 correction. Usage measurements were unavailable.

The original implementation reached READY, raised `channel-eof`, and reported discarded data. The historical READY counter still supplied current readiness. The modeled launch then recorded one accepted START and one first execution. EOF after START intent, after emission and after acceptance before execution also bypassed the next launch guard. R04G.1 incorporates the R04C.1 finality rules. Early EOF closes the guest gate, and terminal faults fence new actions. [Protocol finality](../../docs/adr/SG-P06-R04C-runner-contract.md#protocol-states-and-finality) · [Approved runner contract](../../docs/adr/SG-P06-R04G-runner-contract.md#d-run-03--protocol-confinement-and-exact-source)

The transcript reports terminal denial separately from current readiness. Modeled intent, send, acceptance and first execution recheck the bound protocol's current readiness and stop on its loss. An earlier accepted START stays in history. The existing missing-source denial and PR-R1 same-boot acceptance interval were preserved. Bounded inspection found the stale-readiness consumers in the same inert launch model. [Transcript validator](../../specguard/runner_v2.py) · [Launch fixture](../../specguard/runner_v2_fixture.py) · [PR-R1 receipt](SG-05H-PR-R1.md)

The six denial subcases failed before the fix. They cover EOF after READY and between launch stages, invalid framing and premature shutdown. The tests also cover repeated attempts, historical READY counters, the normal launch and exact SQLite evidence snapshots after reopen. Denial before acceptance yields zero accepted STARTs, zero first executions and zero durable evidence additions. Denial after acceptance preserves the earlier accepted START and prevents first execution. All 20 fixture tests, 41 runner regressions and 17 report-generator tests passed. The 412 observation rows and 224 transition rows reproduced byte for byte. Publication logs, their manifest and frozen oracles were preserved. The regenerated analytics copies are identical and record one new execution in the same session. Native execution stays disabled and D01–D12 stay OPEN.

```powershell
python -E -s -B -m unittest discover -s tests -p 'test_runner_v2*.py' -v
python -E -s -B -m unittest discover -s tests -p 'test_runner.py' -v
python -E -s -B -m unittest discover -s tests -p 'test_generate_model_report.py' -v
python -E -s -B -m scripts.generate_model_report
```
