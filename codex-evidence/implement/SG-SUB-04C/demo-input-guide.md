# Loan API demonstration inputs

The primary audit starts with the standalone Loan API Git repository at `3c04a45b9afe098b45c3ca04a758270be8013997` and [the product specification](loan-api-specification.md). Set the operator-owned Local Engineering profile's `repository` to an absolute local clone path and include only the intended full commit in `commits`. Supply trusted absolute Git and Node executables and a fresh local database path. Start the controlled profile with `python -m specguard --synthetic-workflow <profile.json>`. Open the operator session with the terminal code, create the audit and ingest the spec as Markdown. Hosted Demo remains a static profile. See the [SpecGuard setup instructions](../../../README.md).

## Manual API requests

Start the standalone API following its README. Post any object from [the synthetic inputs](synthetic-requests.json) to `http://127.0.0.1:8000/v1/loan-applications` as JSON. Use the resulting `Location` for status retrieval in the same server process.

| Payload key | Scenario |
| --- | --- |
| `eligible` | Standard approval |
| `ineligible` | Multiple underwriting reasons |
| `credit_679` | One below the minimum credit score |
| `income_29999` | One dollar below the minimum income |
| `debt_40_percent` | Exactly 40 percent debt-to-income ratio |
| `amount_50000` | Maximum principal |
| `extended_term_rate` | Preferred credit band, just above the base-rate term |
| `invalid_applicant` | Invalid applicant email |
| `eligible` followed by GET | Retrieve the original decision body |

PowerShell 7 example from the SpecGuard root:

```powershell
$inputs = Get-Content -Raw codex-evidence/implement/SG-SUB-04C/synthetic-requests.json | ConvertFrom-Json -AsHashtable
$base = 'http://127.0.0.1:8000'
$post = Invoke-WebRequest -Uri "$base/v1/loan-applications" -Method Post -ContentType application/json -Body ($inputs.eligible | ConvertTo-Json -Depth 4) -NoProxy
$post.Content
Invoke-RestMethod -Uri ($base + $post.Headers.Location[0]) -NoProxy
```

## Audit walkthrough for SG-SUB-04D

1. Create the audit, pin the commit and stage the specification. Inspect the six extracted requirements and 13 acceptance criteria.
2. Analyze the pinned snapshot and inspect the source inventory and uncovered criteria. This sample has no exact-ID trace candidates. Inspect relevant declarations and request a separately authorized AI preview for a selected criterion and grounded span. Review the quoted pinned bytes, then confirm or reject the suggestion with attributed rationale. Use manual source links when appropriate.
3. Confirm field rules for missing or mistyped inputs and numeric rules for eligible ranges. Review and approve generated cases before execution or evidence mapping. Use full synthetic payloads when a generated case supplies only a field value.
4. After restricted runner support is available, run the repository's pytest suite. Execute supported generated audit cases through their own reviewed bindings. For a fallback comparison, optionally import the supplied JUnit report against the pinned baseline and review specific test-to-assertion relevance. Add documented manual evidence where appropriate.
5. Review verified, failed and unresolved verdicts and their supporting evidence. Export the report, then reopen the audit to check persisted source, review and evidence provenance.

Keep the owner reference and pre-generated JUnit away from audit creation and AI input. Authorize any later Groq send separately under the current Local Engineering controls.
