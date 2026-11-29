"""Bounded JUnit intake for the controlled evidence component."""

import re
from dataclasses import dataclass
from typing import Literal
from xml.etree.ElementTree import ParseError, XMLParser

from .specification import SECRET_PATTERNS, inspect_covered_secrets

MAX_REPORT_BYTES = 16 * 1024**2
MAX_XML_DEPTH = 64
MAX_TEST_CASES = 100_000
PARSER_VERSION = "junit-v1"

type Outcome = Literal["passed", "failed", "error", "skipped"]

_DECLARATION = re.compile(r"<!DOCTYPE\b|<!ENTITY\b")
_ENCODING = re.compile(r"""\bencoding\s*=\s*(['"])([^'"]+)\1""")
_INLINE_PASSWORD = re.compile(r"""(?i)\bpassword["']?\s*[:=]\s*\S""")
_OUTCOMES = {"failure": "failed", "error": "error", "skipped": "skipped"}
_COUNTERS = {
    "tests": None,
    "failures": "failed",
    "errors": "error",
    "skipped": "skipped",
}
_CHILDREN = {
    "testsuites": {"testsuite"},
    "testsuite": {"testsuite", "testcase", "properties", "system-out", "system-err"},
    "testcase": {*_OUTCOMES, "properties", "system-out", "system-err"},
    "properties": {"property"},
}
_TEXT_ELEMENTS = {*_OUTCOMES, "system-out", "system-err", "property"}


class ReportRejected(ValueError):
    def __init__(self, code, *, line=None, case_number=None):
        super().__init__(code)
        self.code = code
        self.line = line
        self.case_number = case_number


def safe_text(value: str | None) -> str | None:
    """Withhold a field that falls outside the bounded evidence text policy."""
    if value is None or len(value) > 4096:
        return None
    try:
        if (
            inspect_covered_secrets(value.encode("utf-8")) is True
            and not _INLINE_PASSWORD.search(value)
            and all(char >= " " or char in "\r\n\t" for char in value)
        ):
            return value
    except Exception:  # noqa: BLE001 - Never retain a detector error containing source.
        return None
    return None


@dataclass(frozen=True)
class TestResult:
    classname: str | None
    name: str | None
    outcome: Outcome
    identity_withheld: bool


@dataclass
class _Frame:
    tag: str
    counters: dict | None = None
    totals: dict | None = None


class _JUnitTarget:
    def __init__(self):
        self.stack = []
        self.results = []
        self.identities = set()
        self.current = None
        self.outcome = None

    def reject(self, code):
        raise ReportRejected(
            code, case_number=len(self.results) + 1 if self.current else None
        )

    def start(self, tag, attributes):
        if len(self.stack) == MAX_XML_DEPTH:
            self.reject("xml-depth-limit")
        parent = self.stack[-1].tag if self.stack else None
        allowed = _CHILDREN.get(parent, ()) if parent else ("testsuites", "testsuite")
        if tag not in allowed:
            self.reject("unsupported-structure")
        frame = _Frame(tag)
        if tag in ("testsuites", "testsuite"):
            frame.counters = {}
            frame.totals = dict.fromkeys(_COUNTERS.values(), 0)
            for key, outcome in _COUNTERS.items():
                if key in attributes:
                    value = attributes[key]
                    if (
                        not re.fullmatch(r"[0-9]{1,6}", value)
                        or int(value) > MAX_TEST_CASES
                    ):
                        self.reject("invalid-suite-counter")
                    frame.counters[outcome] = int(value)
        elif tag == "testcase":
            if len(self.results) == MAX_TEST_CASES:
                self.reject("testcase-count-limit")
            name, classname = attributes.get("name"), attributes.get("classname")
            self.current = (classname, name)
            if (
                not name
                or not name.strip()
                or (classname is not None and not classname.strip())
            ):
                self.reject("invalid-test-identity")
            if self.current in self.identities:
                self.reject("duplicate-test-identity")
            self.identities.add(self.current)
        elif tag in _OUTCOMES:
            if self.outcome is not None:
                self.reject("multiple-test-outcomes")
            self.outcome = _OUTCOMES[tag]
        self.stack.append(frame)

    def end(self, tag):
        frame = self.stack.pop()
        if tag == "testcase":
            classname, name = self.current
            clean_class, clean_name = safe_text(classname), safe_text(name)
            withheld = clean_name != name or clean_class != classname
            outcome = self.outcome or "passed"
            self.results.append(TestResult(clean_class, clean_name, outcome, withheld))
            parent = self.stack[-1].totals
            parent[None] += 1
            if outcome != "passed":
                parent[outcome] += 1
            self.current = self.outcome = None
        elif frame.totals is not None:
            if any(frame.totals[key] != count for key, count in frame.counters.items()):
                self.reject("inconsistent-suite-counter")
            if self.stack:
                parent = self.stack[-1].totals
                for key, count in frame.totals.items():
                    parent[key] += count

    def data(self, text):
        if (
            text
            and not text.isspace()
            and (not self.stack or self.stack[-1].tag not in _TEXT_ELEMENTS)
        ):
            self.reject("unsupported-structure")

    def pi(self, target, text):
        self.reject("forbidden-processing-instruction")

    def close(self):
        if not self.results:
            self.reject("no-test-results")
        return tuple(
            sorted(
                self.results,
                key=lambda result: (
                    result.classname or "",
                    result.name or "",
                    result.outcome,
                    result.identity_withheld,
                ),
            )
        )


def parse_junit(content: bytes) -> tuple[TestResult, ...]:
    if type(content) is not bytes:
        raise ReportRejected("invalid-report-bytes")
    if len(content) > MAX_REPORT_BYTES:
        raise ReportRejected("report-byte-limit")
    try:
        inspection = inspect_covered_secrets(content)
    except Exception:  # noqa: BLE001 - Withhold content on scanner failure.
        inspection = None
    if inspection is not True and not (
        type(inspection) is str and inspection in SECRET_PATTERNS
    ):
        raise ReportRejected("report-inspection-incomplete")
    try:
        document = content.decode("utf-8-sig")
    except UnicodeError:
        raise ReportRejected("invalid-utf8") from None
    if "\x00" in document:
        raise ReportRejected("invalid-utf8")
    if match := _DECLARATION.search(document):
        raise ReportRejected(
            "forbidden-xml-declaration", line=document.count("\n", 0, match.start()) + 1
        )
    if document.startswith("<?xml") and (end := document.find("?>")) >= 0:
        encoding = _ENCODING.search(document, 5, end)
        if encoding and encoding[2].lower() != "utf-8":
            raise ReportRejected("unsupported-xml-encoding", line=1)
    parser = XMLParser(target=_JUnitTarget())
    try:
        parser.feed(document)
        return parser.close()
    except ParseError as exc:
        raise ReportRejected("malformed-xml", line=exc.position[0]) from None
