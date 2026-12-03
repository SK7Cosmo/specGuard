"""Inspect the G6 apply transaction with a disposable SQLite store and synthetic graph."""
import ast
from contextlib import closing, contextmanager
from hashlib import sha256
from hmac import compare_digest, digest
import json
from pathlib import Path
import re
import sqlite3
import tempfile
from types import SimpleNamespace


@contextmanager
def immediate(connection):
    connection.execute("BEGIN IMMEDIATE")
    with connection:
        yield


class Probe:
    def __init__(self, path, artifact):
        self.path = path
        self.artifact = artifact
        self.restores = 0
        self.ai = SimpleNamespace(wire=SimpleNamespace(credential=None))

    def _connect(self):
        return sqlite3.connect(self.path)

    def _restore(self, db):
        self.restores += 1
        assert db.execute("SELECT body FROM artifacts").fetchone()[0] == self.artifact
        return None, "fixture", b"fixture"


def reviewed_methods():
    root = Path(__file__).resolve().parents[2]
    src = (root / "specguard/local_workflow.py").read_text(encoding="utf-8")
    assert sha256(src.encode()).hexdigest() == "79070e64ddf75a6b1c13a70454a649317d79ec8181d1f9dd5aa62363cae4bbdd"
    tree = ast.parse(src)
    # The fixture supplies harmless fixed metadata and an inert graph. No application import.
    bindings = dict(globals(), safe_text=lambda value: value,
                    WorkspaceError=type("WorkspaceError", (Exception,), {}),
                    ReportRejected=type("ReportRejected", (Exception,), {}))
    names = {"WorkflowFailure", "_invalid", "_safe_metadata", "_unique_pairs", "_KEY", "_REVIEW",
             "_AI_APPLY", "_SAFE_ERRORS", "_require_authority", "_replay", "_check_operation_limit",
             "AI_DISPATCH", "METADATA_BYTES", "MAX_OPERATIONS", "READS", "WRITES"}
    for node in tree.body:
        target = node.targets[0] if isinstance(node, ast.Assign) else None
        name = target.id if isinstance(target, ast.Name) else getattr(node, "name", None)
        if name in names:
            exec(ast.unparse(node), bindings)
    workflow = next(node for node in tree.body if getattr(node, "name", None) == "LocalWorkflow")
    for node in workflow.body:
        if getattr(node, "name", None) in {"perform", "_request", "_write"}:
            exec(ast.unparse(node), bindings)
            setattr(Probe, node.name, bindings[node.name])
    return bindings["WorkflowFailure"]


def main():
    failure_type = reviewed_methods()
    with tempfile.TemporaryDirectory() as scratch:
        path = Path(scratch) / "evidence.sqlite"
        probe = Probe(path, b'<testsuite name="review"><testcase name="sample"/></testsuite>')
        with closing(probe._connect()) as db, db:
            db.execute("CREATE TABLE artifacts(digest TEXT, body BLOB)")
            db.execute("INSERT INTO artifacts VALUES (?,?)", (sha256(probe.artifact).hexdigest(), probe.artifact))
            db.execute("CREATE TABLE operations(operation TEXT,key TEXT,binding BLOB,selection TEXT)")
            db.execute("INSERT INTO operations VALUES ('report','existing',x'31','fixture')")
        original = path.read_bytes()

        def rejected(raw, key):
            try:
                probe.perform("apply", raw, key, lambda: True)
            except failure_type as error:
                assert (error.status, error.details["code"]) == (422, "invalid-request")
            else:
                raise AssertionError("Unexpectedly accepted")

        for raw in (b"{", b"null"):
            rejected(raw, "case")
        assert probe.restores == 0
        for number, name in enumerate(("approve_runner", "run", "cancel_run", "recover_run")):
            raw = json.dumps({"operation_name": name, "version": 1, "baseline": str(number) * 64,
                              "arguments": {}}).encode()
            for _ in range(2):
                rejected(raw, f"case{number}")
        assert path.read_bytes() == original
        print(f"10 denials, {probe.restores} graph restores, {len(original)} identical bytes, "
              f"SHA-256 {sha256(original).hexdigest()}", flush=True)
        assert probe.restores == 0, "Unsupported apply names reached the graph"


if __name__ == "__main__":
    main()
