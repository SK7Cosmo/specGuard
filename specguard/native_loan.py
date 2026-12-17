"""Bounded, Windows-only execution of the exact SG-SUB-04C snapshot."""

import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from hashlib import sha256
from pathlib import Path

from .junit import ReportRejected, parse_junit, safe_text

COMMIT = "3c04a45b9afe098b45c3ca04a758270be8013997"
TREE = "fc20624f3555aeccc17b4f3d395618b9ecf89709"
LOCK = "20207ea3ba231bb5b0c0aeb5055e4dc17339670ebccf3bdffdf82e3e0b11ab18"
SOURCE = "b186860362095a0c6e264c2c0e6c57555b814766cce976bf10b9429d5516d173"
TEST_IDENTITIES = "9c66dcd881e51fb46fed9a0e7d97d0f1b98fcd9ebdedd139d9255d28cb249728"
POLICY = "loan-api-windows-pytest-v1"
TIMEOUT = 30
LOG_LIMIT = 16 * 1024
REPORT_LIMIT = 256 * 1024
WORKER = Path(__file__).with_name("_static") / "loan_api_worker.py"


def _fingerprint(values):
    return sha256(json.dumps(values, separators=(",", ":")).encode()).hexdigest()


def matches(snapshot):
    return (snapshot.commit, snapshot.tree) == (COMMIT, TREE)


def _sources(snapshot):
    if (
        not matches(snapshot)
        or snapshot.unsupported_paths
        or any(item.mode != "100644" for item in snapshot.locations.values())
    ):
        raise ValueError("unapproved-snapshot")
    files = {name: snapshot.read(name) for name in sorted(snapshot.locations)}
    if (
        _fingerprint([(name, sha256(body).hexdigest()) for name, body in files.items()])
        != SOURCE
    ):
        raise ValueError("unapproved-snapshot")
    return files


class LoanNativeRunner:
    def __init__(self, site_packages, scratch):
        dependencies = Path(site_packages)
        if (
            sys.platform != "win32"
            or sys.implementation.name != "cpython"
            or sys.version_info[:3] != (3, 12, 7)
            or not dependencies.is_absolute()
            or dependencies.resolve() != dependencies
            or dependencies.name != "site-packages"
            or not dependencies.is_dir()
        ):
            raise ValueError(
                "Native execution requires a provisioned Windows Loan API environment"
            )
        self.dependencies = dependencies
        # Use CPython directly so the Job can prohibit child processes.
        self.python = Path(sys.base_prefix) / "python.exe"
        self.scratch = scratch

    def execute(self, snapshot, stop, *, timeout=TIMEOUT):
        start = time.monotonic()
        result = {
            "status": "execution-failed",
            "reason": "worker-unavailable",
            "exit_code": None,
        }
        report = None
        try:
            with tempfile.TemporaryDirectory(
                prefix="sg-loan-", dir=self.scratch
            ) as directory:
                root = Path(directory)
                for name, body in _sources(snapshot).items():
                    path = root / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(body)
                temporary = root / "tmp"
                temporary.mkdir()
                reason, code, output = self._execute_worker(
                    root, temporary, stop, start + timeout
                )
                result["exit_code"] = code
                log = "\n".join(
                    line if safe_text(line) is not None else "[line withheld]"
                    for line in output.decode("utf-8", errors="replace")
                    .replace(directory, "<run>")
                    .splitlines()
                )
                result["log"] = log
                if reason:
                    result.update(
                        status=reason
                        if reason in ("cancelled", "timed-out")
                        else "execution-failed",
                        reason=reason,
                    )
                elif code in (0, 1):
                    report, counts = self._validated_report(root, code)
                    result.update(
                        status="completed",
                        reason=None,
                        counts=counts,
                        junit_digest=sha256(report).hexdigest(),
                    )
                else:
                    result["reason"] = "pytest-did-not-complete"
        except (OSError, ValueError) as error:
            result["reason"] = (
                error.code
                if isinstance(error, ReportRejected)
                else "unapproved-snapshot"
                if str(error) == "unapproved-snapshot"
                else "worker-or-report-unavailable"
            )
            result["status"] = "execution-failed"
            report = None
        result["duration_ms"] = round((time.monotonic() - start) * 1000)
        return result, report

    @staticmethod
    def _validated_report(root, code):
        with (root / "loan-api-junit.xml").open("rb") as stream:
            report = stream.read(REPORT_LIMIT + 1)
        if len(report) > REPORT_LIMIT:
            raise ReportRejected("report-byte-limit")
        cases = parse_junit(report)
        if (
            any(case.identity_withheld or not case.classname for case in cases)
            or _fingerprint([(case.classname, case.name) for case in cases])
            != TEST_IDENTITIES
        ):
            raise ReportRejected("unexpected-test-inventory")
        counts = Counter(case.outcome for case in cases)
        if (
            counts["error"]
            or counts["skipped"]
            or bool(counts["failed"]) != (code == 1)
        ):
            raise ReportRejected("incomplete-test-outcomes")
        # Remove the machine attribute from the retained pytest XML.
        report = re.sub(
            rb'(<testsuite\s[^>]*?) hostname="[^"]*"', rb"\1", report, count=1
        )
        return report, {
            key: counts[key] for key in ("passed", "failed", "skipped", "error")
        }

    def _execute_worker(self, root, temporary, stop, deadline):
        from ._static.windows_job import close_job, limit_worker

        if reason := _stop_reason(stop, deadline):
            return reason, None, b""
        env = {
            name: os.environ[name]
            for name in ("SYSTEMROOT", "WINDIR")
            if name in os.environ
        }
        env.update(
            TEMP=str(temporary),
            TMP=str(temporary),
            USERPROFILE=str(root),
            PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
        )
        with subprocess.Popen(
            [str(self.python), "-I", "-S", "-B", str(WORKER), str(self.dependencies)],
            cwd=root,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW,
        ) as process:
            job = None
            reader = None
            output = bytearray()
            overflow = threading.Event()

            def capture():
                while chunk := process.stdout.read1(4096):
                    if len(output) + len(chunk) > LOG_LIMIT:
                        overflow.set()
                        return
                    output.extend(chunk)

            try:
                job = limit_worker(process.pid, 512 * 1024**2)
                reader = threading.Thread(target=capture, daemon=True)
                reader.start()
                process.stdin.write(b"1")
                process.stdin.close()
                reason = None
                while process.poll() is None:
                    reason = _stop_reason(stop, deadline)
                    if reason or overflow.wait(0.05):
                        break
            finally:
                if job is not None:
                    close_job(job)
                if process.poll() is None:
                    process.kill()
                process.wait()
                if reader is not None:
                    reader.join()
            reason = reason or _stop_reason(stop, deadline)
            return (
                reason or ("log-limit" if overflow.is_set() else None),
                process.returncode,
                bytes(output),
            )


def _stop_reason(stop, deadline):
    if stop():
        return "cancelled"
    if time.monotonic() >= deadline:
        return "timed-out"
    return None
