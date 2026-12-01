"""Replay the independent assertions on v4. --raw retains the three historical SQL callers."""

import ast
import hashlib
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PINS = {
    "storage.py": "d29c4967eef66babf34c69d4c58ab39d64cbbe9a899e3936a3aec5f16d3249b7",
    "runner_store.py": "66a2efe7ed678f115de1ce4483b09f027818e1cf3e3a00e7615cdd3c4b98e404",
    "runner_contract.py": "828fa1e82d7e154ebaddd9d7757d0d155637769b9c94ad514633d0062ed708fe",
}

SETUP = """
import json
sys.path.insert(0, str(ROOT))
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import patch
from specguard.runner_contract import Invocation, Manifest, ResourceInventory
from specguard.runner_store import CleanupScope, RunnerStore
from specguard.storage import APPLICATION_ID, _RUNNER_SCHEMA as ddl

BASE_ID = "b"*64
META = Manifest("audit", BASE_ID, "e"*64, "d"*40, Invocation("/bin/true", ()), "f"*64)
SCOPE = CleanupScope(META.digest, ResourceInventory("observer", ("marker",)), 30)

def seed_decision(db, key):
    decision = hashlib.sha256(key.encode()).hexdigest()[:32]
    request = json.dumps([ACTOR, META.digest, 30], separators=(",", ":")).encode()
    db.execute("INSERT INTO runner_decisions VALUES (?,?,?,?)",
               ("audit", decision, hashlib.sha256(request).hexdigest(), key))

def intent_scope(db):
    payload = SCOPE.payload
    digest = hashlib.sha256(b"attempt" + bytes([0]) + payload).hexdigest()
    db.execute("INSERT INTO runner_cleanup_scopes(attempt_id,scope,digest) VALUES ('attempt',?,?)",
               (payload, digest))

def human_decision(path):
    store = RunnerStore(path)
    with store.lease():
        return store.approve(META, ACTOR, lambda: 10, 30, "a"*32)

def observe_intent(db, path, clock):
    store = RunnerStore(path)
    with store.lease(), patch.object(store, "_db", return_value=nullcontext(db)):
        eligible = store.progress("attempt", "approval-consumed", "launch-intent", lambda: clock[0], scope=SCOPE)
    return True if eligible else None

def ordinary_history(path):
    baseline = SimpleNamespace(id=BASE_ID, audit_id="audit",
                               snapshot=SimpleNamespace(id=META.snapshot_id, commit=META.commit))
    return [(e.approval_id, e.attempt_id) for e in RunnerStore(path).events(baseline)
            if e.kind != "attempt-altered"]
"""


def assertions(source):
    return [
        ast.dump(call)
        for call in ast.walk(ast.parse(source))
        if isinstance(call, ast.Call)
        and isinstance(call.func, ast.Attribute)
        and call.func.attr.startswith("assert")
    ]


def main(raw):
    fixture = ROOT / "codex-evidence/review/sg05h_sqlite.py"
    source = fixture.read_text(encoding="utf-8")
    if (
        hashlib.sha256(source.encode()).hexdigest()
        != "1810846e1798872e6d36720251047b3747947c23f2622ef6cd552ded0743edb3"
    ):
        raise ValueError("Unexpected independent fixture")
    for name, pin in PINS.items():
        if (
            hashlib.sha256(
                (ROOT / "specguard" / name).read_text(encoding="utf-8").encode()
            ).hexdigest()
            != pin
        ):
            raise ValueError(f"Inspect the changed candidate file {name}")
        source = re.sub(
            r'("' + re.escape(name) + r'", ")[a-f0-9]{64}', r"\g<1>" + pin, source
        )
    source = source.replace(
        "ROOT = Path(__file__).resolve().parents[2]", f"ROOT = Path({str(ROOT)!r})"
    )
    source = (
        source[: source.index("ddl = ast.literal_eval")]
        + SETUP
        + "\n\n"
        + source[source.index("def sql(") :]
    )
    source = source.replace(
        "b'[\x22independent benign identity\x22]'", "META.canonical_bytes"
    )
    source = source.replace('"baseline"', "BASE_ID")
    source = source.replace('"-I", "-S", "-B"', '"-I", "-B"')
    source = source.replace(
        '    db.execute(EVENT, (key, None, ACTOR, "approved", None, 10))',
        '    if key != "new-server-id":\n'
        "        seed_decision(db, key)\n"
        '    db.execute(EVENT, (key, None, ACTOR, "approved", None, 10))',
    )
    for args in ("21, 21", "sampled, sampled", "clock[0], clock[0]"):
        source = source.replace(f'("one", {args})', f'("one", DIGEST, {args})')
    source = source.replace(
        '            approval(db, "one")',
        '            db.execute(f"PRAGMA application_id={APPLICATION_ID}")\n'
        '            db.execute("PRAGMA user_version=4")\n'
        "            RunnerStore(self.path).lock_path.touch()\n"
        '            approval(db, "one")',
    )
    source = source.replace(
        '                db.execute(PROGRESS, ("launch-intent"',
        '                intent_scope(db)\n                db.execute(PROGRESS, ("launch-intent"',
    )
    source = source.replace(
        '                db.execute(sql("recover"',
        '                db.execute("UPDATE runner_cleanup_scopes SET evidence_id=?", ("f"*64,))\n                db.execute(sql("recover"',
    )
    original_assertions = assertions(source)
    if not raw:
        source = source.replace(
            '            approval(db, "one")',
            """
            if self._testMethodName == "test_retry_after_approval_commit_has_one_authorization":
                human_decision(self.path)
            else:
                approval(db, "one")""",
        )
        source = source.replace(
            'approval(db, "new-server-id")', "human_decision(self.path)"
        )
        source = source.replace(
            'other.execute("BEGIN IMMEDIATE")\n                fresh = other.execute(FRESH, ("one", DIGEST, sampled, sampled)).fetchone()',
            "fresh = observe_intent(other, self.path, clock)",
        )
        source = source.replace(
            'db.execute(HISTORY, ("audit", BASE_ID))', "ordinary_history(self.path)"
        )
    if assertions(source) != original_assertions:
        raise ValueError("Compatibility changes altered an assertion")
    with tempfile.TemporaryDirectory() as tmp:
        script = Path(tmp) / "sg05h_sqlite_v4.py"
        script.write_text(source, encoding="utf-8")
        return subprocess.run(
            [sys.executable, "-I", "-B", str(script), "-v"], timeout=90, check=False
        ).returncode


if __name__ == "__main__":
    raise SystemExit(main("--raw" in sys.argv[1:]))
