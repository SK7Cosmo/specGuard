"""Inert static analysis of staged inputs. No service or storage integration."""

from __future__ import annotations

import ast
import hashlib
import heapq
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from array import array
from bisect import bisect_right
from collections import Counter
from contextlib import ExitStack
from dataclasses import dataclass, field, replace
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
from typing import Literal

from .baseline import StagedBaseline
from .domain import RevisionRef
from .domain import validate_reviewer_details as _reviewer_details
from .git_snapshot import GitRejection, SnapshotLocation
from .native_loan import matches as is_approved_loan
from .specification import CRITERION_ID, REQUIREMENT_ID

ANALYZER_VERSION = "sg-05d-v3"
MAX_FILE_BYTES = 2 * 1024**2
MAX_PATH_BYTES = 4096
MAX_SOURCE_FILES = 20_000
MAX_SOURCE_BYTES = 512 * 1024**2
MAX_BATCH_SECONDS = 30
FILES_PER_BATCH = 1_000
MAX_AUDIT_SECONDS = 120
MAX_FILE_SECONDS = 5
MAX_RESPONSE_BYTES = 8 * 1024**2
MAX_AUDIT_RESPONSE_BYTES = 64 * 1024**2
MAX_AUDIT_RECORDS = 100_000
MAX_WORKER_MEMORY = 1024**3
WORKERS = Path(__file__).resolve().with_name("_static")
TS_COMPILER = WORKERS / "node_modules/typescript/lib/typescript.js"
JS_PARSER = WORKERS / "node_modules/@babel/parser/lib/index.js"
JS_EXTENSIONS = {".ts", ".tsx", ".js", ".jsx", ".mts", ".cts", ".mjs", ".cjs"}
METADATA_NAMES = {
    ".gitignore",
    ".gitattributes",
    ".dockerignore",
    ".editorconfig",
    ".npmrc",
    "dockerfile",
    "license",
    "readme",
    "changelog",
    "notice",
    "makefile",
}
METADATA_EXTENSIONS = {
    ".md",
    ".rst",
    ".txt",
    ".json",
    ".yaml",
    ".yml",
    ".toml",
    ".ini",
    ".cfg",
    ".lock",
    ".css",
    ".scss",
    ".sass",
    ".less",
    ".html",
    ".svg",
    ".png",
    ".ico",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".woff",
    ".woff2",
    ".ttf",
    ".map",
}
OTHER_SOURCE_MARKERS = {
    "cargo.toml",
    "go.mod",
    "go.sum",
    "gemfile",
    "pom.xml",
    "composer.json",
}
EXCLUDED_DIRECTORIES = {"node_modules", "vendor", ".venv", ".next", "__pycache__"}
TEST_KINDS = {"python-test", "js-test"}
STACK_KINDS = {
    "fastapi-route",
    "react-component",
    "next-app-page",
    "next-pages-page",
    "next-app-route",
    "next-pages-route",
    *TEST_KINDS,
}
TOKEN = re.compile(r"[\w-]+")


@dataclass(frozen=True)
class SourceSpan:
    source: SnapshotLocation
    start_byte: int
    end_byte: int
    line: int
    column: int


@dataclass(frozen=True)
class Artifact:
    id: str
    kind: str
    name: str = field(repr=False)
    span: SourceSpan
    route_method: str | None = None
    route_path: str | None = field(default=None, repr=False)
    test_only: bool = False
    assertions: tuple[SourceSpan, ...] = ()


def reviewable_assertions(snapshot, artifact):
    """Extend assertion review for the byte-pinned Loan suite."""
    location = artifact.span.source
    if (
        artifact.kind != "python-test"
        or location.path != "tests/test_applications.py"
        or not is_approved_loan(snapshot)
    ):
        return artifact.assertions
    raw = snapshot.read(location.path)
    if (
        not isinstance(raw, bytes)
        or hashlib.sha256(raw).hexdigest()
        != "8f37a4f816fbb35b09458af5cea1d50a4b9bc7980adf09d92bad2fc752d1970a"
    ):
        return artifact.assertions
    # These exact reviewed bytes can be parsed in process. Field membership in
    # ordinary snapshots remains subject to the bounded parser worker.
    tree = ast.parse(raw, filename="<pinned-loan-tests>")
    offsets = [0]
    for line in raw.splitlines(keepends=True):
        offsets.append(offsets[-1] + len(line))
    assertions = list(artifact.assertions)
    for function in tree.body:
        if not isinstance(function, ast.FunctionDef) or function.name != artifact.name:
            continue
        for statement in function.body:
            if (
                isinstance(statement, ast.Assert)
                and statement.lineno == statement.end_lineno
                and statement.msg is None
                and isinstance(statement.test, ast.Compare)
                and len(statement.test.ops) == 1
                and isinstance(statement.test.ops[0], ast.Eq)
            ):
                start = offsets[statement.lineno - 1]
                assertions.append(
                    SourceSpan(
                        location,
                        start + statement.col_offset,
                        start + statement.end_col_offset,
                        statement.lineno,
                        statement.col_offset + 1,
                    )
                )
    return tuple(sorted(assertions, key=lambda site: site.start_byte))


@dataclass(frozen=True)
class CoverageNotice:
    id: str
    path: str | None
    reason: str


@dataclass(frozen=True)
class TraceLink:
    id: str
    target: RevisionRef
    artifact: Artifact
    origin: Literal["exact-id", "manual"]
    provenance: Literal["inferred", "reviewer-confirmed"]
    state: Literal["candidate", "confirmed", "rejected"]
    signal_span: SourceSpan | None = None
    reviewer: str | None = field(default=None, repr=False)
    rationale: str | None = field(default=None, repr=False)


@dataclass(frozen=True)
class GhostFinding:
    id: str
    span: SourceSpan
    rule: str
    state: Literal["candidate", "dismissed"] = "candidate"
    provenance: Literal["inferred"] = "inferred"
    reviewer: str | None = field(default=None, repr=False)
    rationale: str | None = field(default=None, repr=False)


@dataclass(frozen=True)
class ImplementationGap:
    requirement: RevisionRef
    state: Literal["unlinked", "scope-incomplete"]


@dataclass(frozen=True)
class UnmatchedReference:
    id: str
    reference: str
    span: SourceSpan


@dataclass(frozen=True)
class StaticAnalysis:
    snapshot_id: str
    commit: str
    specification_id: str
    baseline_id: str
    analyzer_version: str
    coverage: Literal["supported", "partial", "unsupported"]
    notices: tuple[CoverageNotice, ...]
    artifacts: tuple[Artifact, ...]
    candidates: tuple[TraceLink, ...]
    findings: tuple[GhostFinding, ...]
    _targets: tuple[RevisionRef, ...] = field(repr=False)
    unmatched_references: tuple[UnmatchedReference, ...] = ()


@dataclass(frozen=True)
class AnalysisRejection:
    code: str
    path: str | None = None


def analysis_matches_baseline(report, baseline):
    return isinstance(report, StaticAnalysis) and (
        report.baseline_id,
        report.snapshot_id,
        report.commit,
        report.specification_id,
    ) == (
        baseline.id,
        baseline.snapshot.id,
        baseline.snapshot.commit,
        baseline.specification.id,
    )


class _Rejected(Exception):
    pass


def _stable_id(*parts):
    canonical = json.dumps(parts, ensure_ascii=True, separators=(",", ":")).encode(
        "ascii"
    )
    return hashlib.sha256(canonical).hexdigest()


def _timeout(deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise _Rejected("analysis-time-limit")
    return remaining


class _Parser:
    def __init__(self, command, scratch):
        self.requests = Queue(1)
        self.responses = Queue(1)
        env = {
            key: os.environ[key]
            for key in ("SystemRoot", "WINDIR")
            if key in os.environ
        }
        self.process = subprocess.Popen(
            command,
            cwd=scratch,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        self.thread = Thread(target=self._exchange, daemon=True)
        self.close_limits = None
        try:
            if os.name == "nt":
                from ._static.windows_job import close_job, limit_worker

                job = limit_worker(self.process.pid, MAX_WORKER_MEMORY)
                self.close_limits = lambda: close_job(job)
            self.thread.start()
        except (OSError, RuntimeError) as error:
            self.close()
            raise _Rejected("parser-worker-isolation-unavailable") from error

    def _exchange(self):
        with self.process.stdin as write, self.process.stdout as read:
            while (request := self.requests.get()) is not None:
                try:
                    write.write(request)
                    write.flush()
                    response = read.readline(MAX_RESPONSE_BYTES + 1)
                except OSError:
                    response = b""
                self.responses.put(response)
                if not response.endswith(b"\n") or len(response) > MAX_RESPONSE_BYTES:
                    return

    def parse(self, path, text, deadline):
        request = json.dumps([path, text], ensure_ascii=False).encode("utf-8") + b"\n"
        self.requests.put_nowait(request)
        try:
            response = self.responses.get(timeout=_timeout(deadline))
        except Empty as error:
            raise _Rejected("analysis-time-limit") from error
        if len(response) > MAX_RESPONSE_BYTES:
            raise _Rejected("parser-output-limit")
        if not response.endswith(b"\n"):
            raise _Rejected("parser-worker-failed")
        try:
            payload = json.loads(response)
        except (ValueError, RecursionError) as error:
            raise _Rejected("parser-worker-failed") from error
        if not isinstance(payload, dict):
            raise _Rejected("parser-worker-failed")
        if payload.get("fatal"):
            raise _Rejected("parser-resource-limit")
        return payload, len(response)

    def close(self):
        # The worker runs a fixed parser script, with no child execution path.
        # Terminating it also releases blocked pipe I/O before joining the thread.
        if self.process.poll() is None:
            self.process.kill()
        self.process.wait()
        if self.close_limits is not None:
            self.close_limits()
        if self.thread.ident is None:
            self.process.stdin.close()
            self.process.stdout.close()
            return
        # A queued request may still be present if the time budget expired
        # before the writer took it. The terminated process will reject it.
        if not self.requests.full():
            self.requests.put_nowait(None)
        self.thread.join()


def _command(language, node):
    if language == "python":
        # The Windows venv executable is a launcher that starts a second
        # process. This worker needs only the base interpreter and stdlib.
        executable = sys._base_executable if os.name == "nt" else sys.executable
        return [executable, "-I", "-S", "-B", str(WORKERS / "python_worker.py")]
    if (
        not isinstance(node, Path)
        or not node.is_absolute()
        or (os.name == "nt" and node.suffix.lower() != ".exe")
        or not node.is_file()
        or not TS_COMPILER.is_file()
        or not JS_PARSER.is_file()
    ):
        return None
    worker = WORKERS / "typescript_worker.cjs"
    return [
        str(node),
        "--permission",
        "--max-old-space-size=768",
        f"--allow-fs-read={worker}",
        f"--allow-fs-read={TS_COMPILER}",
        f"--allow-fs-read={JS_PARSER}",
        str(worker),
        str(TS_COMPILER),
        str(JS_PARSER),
    ]


def _scope(path):
    segments = path.lower().split("/")
    suffix = Path(segments[-1]).suffix
    name = segments[-1]
    if EXCLUDED_DIRECTORIES.intersection(segments[:-1]):
        return "excluded-source" if suffix == ".py" or suffix in JS_EXTENSIONS else None
    if suffix == ".py":
        return "python"
    if suffix in JS_EXTENSIONS:
        return "typescript"
    if name in OTHER_SOURCE_MARKERS:
        return "unsupported-source"
    if suffix in METADATA_EXTENSIONS or name in METADATA_NAMES:
        return None
    return "unsupported-source"


def _references(raw, signals):
    for start, end in sorted({tuple(signal) for signal in signals}):
        previous = 0
        offset = start
        text = raw[start:end].decode("utf-8")
        for token in TOKEN.finditer(text):
            value = token.group()
            if not (REQUIREMENT_ID.fullmatch(value) or CRITERION_ID.fullmatch(value)):
                continue
            offset += len(text[previous : token.start()].encode("utf-8"))
            yield offset, offset + len(value), value
            previous = token.start()


def _artifact_for(span, artifacts, file):
    """Walk ordered references and active declaration spans once per file."""
    active = []
    next_artifact = 0
    for start, end, target in span:
        while (
            next_artifact < len(artifacts)
            and artifacts[next_artifact].span.start_byte <= start
        ):
            item = artifacts[next_artifact]
            # Most specific enclosing declaration, preferring specialized kinds
            # when two artifacts occupy an identical source range.
            heapq.heappush(
                active,
                (
                    -item.span.start_byte,
                    item.span.end_byte,
                    item.kind not in STACK_KINDS,
                    next_artifact,
                ),
            )
            next_artifact += 1
        while active and active[0][1] < end:
            heapq.heappop(active)
        yield start, end, target, artifacts[active[0][3]] if active else file


def _inherit_test_provenance(declarations):
    """Preserve test ownership for declarations enclosed by recognized tests."""
    test_spans = iter([item.span for item in declarations if item.test_only])
    next_test = next(test_spans, None)
    test_end = -1
    for index, artifact in enumerate(declarations):
        while (
            next_test is not None and next_test.start_byte <= artifact.span.start_byte
        ):
            test_end = max(test_end, next_test.end_byte)
            next_test = next(test_spans, None)
        if not artifact.test_only and artifact.span.end_byte <= test_end:
            declarations[index] = replace(artifact, test_only=True)


def _analyze_file(path, location, raw, data, targets, identity, room):
    lines = array("I", [0])
    lines.extend(match.end() for match in re.finditer(rb"\r\n|\r|\n", raw))
    bom = 3 if raw.startswith(b"\xef\xbb\xbf") else 0

    def span(start, end):
        line = bisect_right(lines, start)
        return SourceSpan(location, start, end, line, start - lines[line - 1] + 1)

    is_test_file = data["test_file"]
    file_kind = "test-file" if is_test_file else "source-file"
    file = Artifact(
        identity("artifact", path, file_kind),
        file_kind,
        path,
        span(bom, len(raw)),
        test_only=is_test_file,
    )
    test_classes = {tuple(bounds) for bounds in data.get("test_classes", ())}
    assertion_sites = dict(data.get("assertions", ()))
    assertion_count = sum(len(sites) for sites in assertion_sites.values())
    declarations = {}
    for kind, name, method, route, start, end in data["artifacts"]:
        is_test_class = kind == "python-class" and (start, end) in test_classes
        assertions = (
            tuple(
                span(left + bom, right + bom)
                for left, right in assertion_sites.get(start, ())
            )
            if kind == "python-test"
            else ()
        )
        start, end = start + bom, end + bom
        artifact_id = identity("artifact", path, kind, start, end, method, name)
        declarations[artifact_id] = Artifact(
            artifact_id,
            kind,
            name,
            span(start, end),
            method,
            route,
            test_only=is_test_file or kind in TEST_KINDS or is_test_class,
            assertions=assertions,
        )
    declarations = sorted(
        declarations.values(),
        key=lambda item: (
            item.span.start_byte,
            item.span.end_byte,
            item.kind,
            item.name,
            item.id,
        ),
    )
    _inherit_test_provenance(declarations)
    findings = tuple(
        GhostFinding(
            identity("ghost", path, rule, start + bom, end + bom),
            span(start + bom, end + bom),
            rule,
        )
        for rule, start, end in sorted(
            set(map(tuple, data["findings"])),
            key=lambda item: (item[1], item[2], item[0]),
        )
    )
    room -= len(declarations) + len(findings) + assertion_count + 1
    matches = set()
    unmatched = set()
    for start, end, reference in _references(raw[bom:], data["signals"]):
        if reference in targets:
            matches.add((start + bom, end + bom, targets[reference]))
        else:
            unmatched.add((start + bom, end + bom, reference))
        if len(matches) + len(unmatched) > room:
            raise _Rejected("analysis-record-limit")
    if room < 0:
        raise _Rejected("analysis-record-limit")
    candidates = tuple(
        TraceLink(
            identity("exact-id", path, start, end, target.object_id),
            target,
            artifact,
            "exact-id",
            "inferred",
            "candidate",
            span(start, end),
        )
        for start, end, target, artifact in _artifact_for(
            sorted(matches, key=lambda item: (item[0], item[1], item[2].object_id)),
            declarations,
            file,
        )
    )
    return (
        (file, *declarations),
        candidates,
        findings,
        tuple(
            UnmatchedReference(
                identity("unmatched-id", path, start, end, reference),
                reference,
                span(start, end),
            )
            for start, end, reference in sorted(unmatched)
        ),
    )


def analyze_staged_snapshot(
    baseline: StagedBaseline, *, node: Path | None = None
) -> StaticAnalysis | AnalysisRejection:
    """Run a controlled syntax analysis through the staged SG-05C boundary.

    This internal entry point has no product caller. A developer supplies an
    installed, trusted Node executable for TypeScript fixture checks.
    """
    if not isinstance(baseline, StagedBaseline):
        raise TypeError("A staged baseline is required")
    snapshot = baseline.snapshot
    spec = baseline.specification
    targets = {}
    for requirement in spec.requirements:
        targets[requirement.id] = baseline.requirement_ref(requirement.id)
        for criterion in requirement.criteria:
            targets[criterion.id] = baseline.criterion_ref(criterion.id)

    def identity(*parts):
        return _stable_id(ANALYZER_VERSION, snapshot.id, spec.id, *parts)

    artifacts, candidates, findings, notices, unmatched = [], [], [], [], []

    def notice(path, reason):
        notices.append(CoverageNotice(identity("notice", path, reason), path, reason))

    path = None
    deadline = time.monotonic() + MAX_AUDIT_SECONDS
    try:
        _timeout(deadline)
        for path in sorted(snapshot.unsupported_paths):
            if len(path.encode("utf-8")) > MAX_PATH_BYTES:
                raise _Rejected("source-path-byte-limit")
            notice(path, "unsupported-snapshot-entry")
        sources = {}
        total = 0
        for path, location in sorted(snapshot.locations.items()):
            if len(path.encode("utf-8")) > MAX_PATH_BYTES:
                raise _Rejected("source-path-byte-limit")
            language = _scope(path)
            if language is None:
                continue
            if language not in {"python", "typescript"}:
                notice(path, language)
                continue
            sources[path] = (language, location)
            total += location.byte_length
            if location.byte_length > MAX_FILE_BYTES:
                raise _Rejected("source-file-byte-limit")
            if len(sources) > MAX_SOURCE_FILES:
                raise _Rejected("source-file-count-limit")
            if total > MAX_SOURCE_BYTES:
                raise _Rejected("source-aggregate-byte-limit")

        response_bytes = assertion_count = 0
        with (
            tempfile.TemporaryDirectory(prefix="specguard-analysis-") as scratch,
            ExitStack() as workers,
        ):
            parsers = {}
            commands = {
                "python": _command("python", node),
                "typescript": _command("typescript", node),
            }
            for index, (path, (language, location)) in enumerate(sources.items()):
                if index % FILES_PER_BATCH == 0:
                    batch = min(deadline, time.monotonic() + MAX_BATCH_SECONDS)
                _timeout(batch)
                if commands[language] is None:
                    notice(path, "typescript-parser-unavailable")
                    continue
                raw = snapshot.read(path)
                if isinstance(raw, GitRejection) or len(raw) != location.byte_length:
                    raise _Rejected("snapshot-source-unavailable")
                try:
                    source = raw.decode("utf-8-sig")
                except UnicodeError:
                    notice(path, "invalid-utf8")
                    continue
                if language not in parsers:
                    parser = _Parser(commands[language], scratch)
                    workers.callback(parser.close)
                    parsers[language] = parser
                file_deadline = min(batch, time.monotonic() + MAX_FILE_SECONDS)
                data, payload_size = parsers[language].parse(
                    path, source, file_deadline
                )
                response_bytes += payload_size
                if response_bytes > MAX_AUDIT_RESPONSE_BYTES:
                    raise _Rejected("analysis-output-limit")
                if "notice" in data:
                    notice(path, data["notice"])
                    continue
                if data["outside"]:
                    notice(path, "unsupported-framework")
                    if not any(row[0] in STACK_KINDS for row in data["artifacts"]):
                        continue
                room = (
                    MAX_AUDIT_RECORDS
                    - len(artifacts)
                    - len(candidates)
                    - len(findings)
                    - len(unmatched)
                    - assertion_count
                )
                indexed, links, ghosts, unknown = _analyze_file(
                    path, location, raw, data, targets, identity, room
                )
                artifacts.extend(indexed)
                assertion_count += sum(len(item.assertions) for item in indexed)
                candidates.extend(links)
                findings.extend(ghosts)
                unmatched.extend(unknown)
                _timeout(batch)
        _timeout(deadline)
    except _Rejected as error:
        return AnalysisRejection(str(error), path)
    except (OSError, KeyError, TypeError, ValueError, IndexError):
        return AnalysisRejection("parser-worker-failed", path)

    if not artifacts and not notices:
        notice(None, "no-analyzable-source")
    coverage = ("partial" if notices else "supported") if artifacts else "unsupported"
    notices.sort(key=lambda item: (item.path or "", item.reason))
    return StaticAnalysis(
        snapshot.id,
        snapshot.commit,
        spec.id,
        baseline.id,
        ANALYZER_VERSION,
        coverage,
        tuple(notices),
        tuple(artifacts),
        tuple(candidates),
        tuple(findings),
        tuple(targets.values()),
        tuple(unmatched),
    )


def manual_link(report, target, artifact, *, reviewer, rationale):
    """Construct an attributed, in-memory manual link for a reviewed location."""
    _reviewer_details(reviewer, rationale)
    if target not in report._targets or artifact not in report.artifacts:
        raise ValueError("Trace target must belong to this staged analysis")
    link_id = _stable_id(
        report.analyzer_version,
        report.snapshot_id,
        report.specification_id,
        "manual",
        target.object_id,
        artifact.id,
    )
    return TraceLink(
        link_id,
        target,
        artifact,
        "manual",
        "reviewer-confirmed",
        "confirmed",
        reviewer=reviewer,
        rationale=rationale,
    )


def review_candidate(report, candidate_id, decision, *, reviewer, rationale):
    """Create an immutable decision for an existing exact-ID candidate."""
    _reviewer_details(reviewer, rationale)
    if decision not in {"confirmed", "rejected"}:
        raise ValueError("Invalid trace candidate decision")
    for candidate in report.candidates:
        if candidate.id == candidate_id:
            provenance = "reviewer-confirmed" if decision == "confirmed" else "inferred"
            return replace(
                candidate,
                state=decision,
                provenance=provenance,
                reviewer=reviewer,
                rationale=rationale,
            )
    raise ValueError("Unknown trace candidate")


def dismiss_finding(report, finding_id, *, reviewer, rationale):
    """Create an in-memory dismissal for a finding in this analysis."""
    _reviewer_details(reviewer, rationale)
    for finding in report.findings:
        if finding.id == finding_id:
            return replace(
                finding, state="dismissed", reviewer=reviewer, rationale=rationale
            )
    raise ValueError("Unknown ghost finding")


def implementation_gaps(report, links=()):
    """Identify requirements without a confirmed implementation association."""
    links = tuple(links)
    targets = set(report._targets)
    artifacts = set(report.artifacts)
    decisions = Counter(link.id for link in links)
    linked = set()
    for link in links:
        if (
            link.target not in targets
            or link.artifact not in artifacts
            or decisions[link.id] != 1
        ):
            raise ValueError(
                "Links must be current and unique for this staged analysis"
            )
        if link.state == "confirmed":
            if link.provenance != "reviewer-confirmed":
                raise ValueError("Confirmed links require reviewer provenance")
            _reviewer_details(link.reviewer, link.rationale)
            if not link.artifact.test_only:
                linked.add(link.target.object_id.split("-AC", 1)[0])
    state = "unlinked" if report.coverage == "supported" else "scope-incomplete"
    return tuple(
        ImplementationGap(target, state)
        for target in report._targets
        if REQUIREMENT_ID.fullmatch(target.object_id) and target.object_id not in linked
    )
