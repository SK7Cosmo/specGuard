# Loan API product specification

## Product overview

A fictional personal-loan service accepts a synthetic applicant's declaration, makes an immediate underwriting decision and makes that decision available by application ID. The service demonstrates consistent application validation, explainable rejection and deterministic pricing. This document defines sample policy. All money inputs are in whole US dollars. Rates are annual percentage points. Applications exist for the life of a single API process. Use synthetic applicants and reserved example domains.

## Request and response contract

Submit JSON to `POST /v1/loan-applications`. The object contains `applicant`, `amount_usd` and `term_months`. The applicant object contains `full_name`, `email`, `annual_income_usd`, `monthly_debt_usd` and `credit_score`. Every field is required. Amount, term, income, debt and score are JSON integers. All underwriting rules operate on structurally valid applications.

A created application returns a JSON object with `application_id` (UUID string), `status` (`approved` or `rejected`), `amount_usd` and `term_months` (echoed integers), `annual_interest_rate_percent` (two-decimal string or null), and `rejection_reasons` (array of string codes). For each successful POST, the `Location` header contains the relative path of the new resource. Read the same decision at `GET /v1/loan-applications/{application_id}`.

## SG-R901

**Submit and validate applications**

Validate the request before applying underwriting policy and assign each recorded decision its own identity.

### SG-R901-AC01

**Create a decision**

For any valid request, return HTTP 201, a distinct UUID v4 application ID, the submitted amount and term, and a Location header of /v1/loan-applications/{application_id}. A business rejection still creates a decision.

### SG-R901-AC02

**Validate required fields**

Reject missing or extra fields at either object level with HTTP 422 and a detail array identifying invalid field locations. The trimmed full_name must contain 2 to 80 characters. The email must have a nonempty local part, an @ and a dotted domain, with no whitespace and at most 254 characters. Invalid email such as demo.invalid and a whitespace-only name fail validation.

### SG-R901-AC03

**Validate numeric input**

Require strict integers. Credit score must be 300 to 850 inclusive, annual income must be positive and monthly debt must be zero or positive. Requested amount and term must be positive. For example, score 299, score "710", income 0 and debt -1 produce HTTP 422 with the affected path in detail.

## SG-R902

**Screen credit and income**

Apply inclusive minimums to credit score and income.

### SG-R902-AC01

**Minimum credit score**

A credit score of at least 680 meets the credit policy. A lower score adds credit_score_below_minimum. With other values eligible, 679 rejects and 680 approves.

### SG-R902-AC02

**Minimum annual income**

Declared annual income of at least 30000 USD meets the income policy. Lower positive income adds income_below_minimum. With other values eligible, 29999 rejects and 30000 approves.

## SG-R903

**Screen debt burden**

Assess the applicant's existing monthly debt relative to gross monthly income. Use the exact ratio without rounding before comparison.

### SG-R903-AC01

**Inclusive debt-to-income cap**

Compute monthly_debt_usd × 12 / annual_income_usd. A ratio up to and including 40 percent meets the debt policy. A greater ratio adds debt_to_income_above_maximum. At 60000 USD annual income, monthly debt of 1999 and 2000 meets the policy and 2001 exceeds it.

## SG-R904

**Screen amount and duration**

Apply the supported principal and term ranges.

### SG-R904-AC01

**Loan amount range**

Amounts from 2000 through 50000 USD inclusive meet the amount policy. A structurally valid amount outside the range adds amount_outside_supported_range.

### SG-R904-AC02

**Loan term range**

Terms from 12 through 60 months inclusive meet the term policy. A structurally valid term outside the range adds term_outside_supported_range.

## SG-R905

**Decide and price**

Evaluate all underwriting rules and price approved loans.

### SG-R905-AC01

**Explain decisions**

Approve when every underwriting rule is met and return an empty rejection_reasons array. Otherwise return status rejected, a null annual_interest_rate_percent, and every failed rule's code in credit, income, debt, amount, term order.

### SG-R905-AC02

**Base pricing tiers**

For approved loans up to 36 months, the annual base rate is 8.00 percent at scores 680 through 739 and 6.50 percent at scores 740 and above. Return the rate as a string with two decimal places.

### SG-R905-AC03

**Extended term rate premium**

For approved loans exceeding 36 months, add 1.25 percentage points to the applicable base rate. A score of 740 with a 37-month term receives "7.75".

## SG-R906

**Retrieve application status**

Expose the recorded decision by ID.

### SG-R906-AC01

**Retrieve a recorded decision**

For a known UUID, return HTTP 200 with the original decision fields and values. Both approved and rejected records can be retrieved.

### SG-R906-AC02

**Handle unknown and invalid IDs**

For a well-formed absent UUID, return HTTP 404 with detail "Loan application not found". For a malformed UUID, return HTTP 422 with a validation detail array.

## Example scenarios

| Scenario | Inputs | Expected outcome |
| --- | --- | --- |
| Standard approval | Score 710, annual income 60000, monthly debt 800, amount 12000, term 36 | HTTP 201, approved, 8.00 percent |
| Multiple rejection reasons | Score 620, annual income 24000, monthly debt 1200, amount 60000, term 72 | HTTP 201, rejected with all five codes and null rate |
| Invalid applicant | Omit email from an otherwise valid request | HTTP 422 with applicant.email in the error location |
| Retrieval | GET the Location path from either recorded decision | HTTP 200 with the original response body |
