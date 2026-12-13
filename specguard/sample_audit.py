"""Synthetic records for the prepared Local Engineering audit."""

from hashlib import sha256

from .evidence import ReportOrigin, junit_artifact
from .junit import parse_junit

TITLE = "Order export sample audit"
DISCOUNT_CRITERION = "SG-R024-AC01"
DISCOUNT_FIELD = "discount"
SPECIFICATION = """## SG-R001
Required export field.
### SG-R001-AC01
The order export includes the records field.
## SG-R002
Export readiness.
### SG-R002-AC01
The order export includes the export_ready status.
## SG-R024
Discount boundary.
### SG-R024-AC01
Accept integer discounts up to and including 100. Reject integer discounts greater than 100.
"""
SOURCE = """from fastapi import APIRouter

router = APIRouter()


@router.get("/orders/export")
def export_orders():
    # SG-R001-AC01, SG-R002-AC01
    return {"status": "export_ready"}


def apply_discount(discount):
    # SG-R024-AC01
    return "discount_accepted" if discount <= 100 else "discount_rejected"
"""
TESTS = """from service import apply_discount, export_orders


def test_missing_records():
    response = export_orders()
    assert "records" in response


def test_export_ready():
    values = export_orders().values()
    assert "export_ready" in values


def test_discount():
    output = apply_discount(100)
    assert "discount_accepted" in output
"""
REPORT_NAME = "order-export-synthetic.xml"
REPORT = """<testsuite name="order-export-synthetic">
  <testcase classname="test_review" name="test_missing_records"><failure/></testcase>
  <testcase classname="test_review" name="test_export_ready"/>
</testsuite>
"""
FILES = {"service.py": SOURCE, "test_review.py": TESTS}
SPECIFICATION_DIGEST = sha256(SPECIFICATION.encode()).hexdigest()
REPORT_DIGEST = sha256(REPORT.encode()).hexdigest()
REPORT_ARTIFACT_DIGEST = sha256(
    junit_artifact(parse_junit(REPORT.encode()))
).hexdigest()
ACQUISITION = "sg-sub-01-authored-synthetic-junit"
COMMIT = "40ba8c18d9167b4b1bec4656aa80cc0afb20cbff"


def report_origin(commit):
    return ReportOrigin(commit, SPECIFICATION_DIGEST, ACQUISITION)


def sample_view(baseline):
    if baseline and (
        baseline["commit"] != COMMIT
        or baseline["specification_digest"] != SPECIFICATION_DIGEST
    ):
        return None
    return {
        "title": TITLE,
        "revision": COMMIT,
        "specification": SPECIFICATION,
        "implementation": SOURCE,
        "tests": TESTS,
        "report_name": REPORT_NAME,
        "report": REPORT,
        "report_artifact_digest": REPORT_ARTIFACT_DIGEST,
        "specification_digest": SPECIFICATION_DIGEST,
        "acquisition_reference": ACQUISITION,
        "assertions": [
            {
                "test": "test_missing_records",
                "criterion": "SG-R001-AC01",
                "line": 6,
                "outcome": "failed",
                "observation": "The response omits the records field.",
            },
            {
                "test": "test_export_ready",
                "criterion": "SG-R002-AC01",
                "line": 11,
                "outcome": "passed",
                "observation": "The export_ready status appears in the response.",
            },
        ],
        "rule": {
            "criterion": DISCOUNT_CRITERION,
            "kind": "numeric",
            "definition": {
                "field": DISCOUNT_FIELD,
                "kind": "integer",
                "upper": {"value": 100, "inclusive": True},
                "valid_outcome": "accept",
                "violation_outcome": "reject",
            },
            "test": "test_discount",
        },
    }
