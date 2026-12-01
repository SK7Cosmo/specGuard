"""Independent SG-05H database oracles. Run with python -I -S -B on a local filesystem."""

import ast
import hashlib
import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def inspected_module(name, checksum):
    source = (ROOT / "specguard" / name).read_text(encoding="utf-8")
    if hashlib.sha256(source.encode()).hexdigest() != checksum:
        raise ValueError(f"Review the new SQL in {name} before updating this fixture")
    return ast.parse(source)


storage = inspected_module(
    "storage.py", "e9b88aa4ac5cade77aa588e275dc24013cb647e7c1c7eedab39f74003432fee0"
)
store = inspected_module(
    "runner_store.py", "9a1dfacec8f4ec582434ed446e9bad025162f27b30b1e8bae0caf2d858969311"
)
ddl = ast.literal_eval(next(
    node.value for node in storage.body
    if isinstance(node, ast.Assign) and node.targets[0].id == "_RUNNER_SCHEMA"
))


def sql(method, prefix):
    function, = (n for n in ast.walk(store) if isinstance(n, ast.FunctionDef) and n.name == method)
    statement, = (
        n.value for n in ast.walk(function) if isinstance(n, ast.Constant)
        and isinstance(n.value, str) and n.value.lstrip().startswith(prefix)
    )
    return statement


APPROVE = sql("approve", "INSERT INTO runner_approvals")
CONSUME = sql("reserve", "UPDATE runner_approvals")
INSERT_ATTEMPT = sql("reserve", "INSERT INTO runner_attempts")
EVENT = sql("_event", "INSERT INTO runner_events")
FRESH = sql("progress", "SELECT 1")
PROGRESS = sql("progress", "UPDATE runner_attempts")
HISTORY = sql("events", "SELECT")
PAYLOAD = b'["independent benign identity"]'
DIGEST = hashlib.sha256(PAYLOAD).hexdigest()
ACTOR = "1" * 32


def connection(path):
    db = sqlite3.connect(path, timeout=5)
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA synchronous=FULL")
    return db


def lock_sidecar(handle):
    if os.name == "nt":
        import msvcrt
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


def approval(db, key):
    db.execute(APPROVE, (key, ACTOR, "audit", "baseline", DIGEST, 10, 30))
    db.execute(EVENT, (key, None, ACTOR, "approved", None, 10))


def reserve(db, key="one", attempt="attempt", *, commit=True):
    db.execute("BEGIN IMMEDIATE")
    changed = db.execute(CONSUME, (key, ACTOR, "audit", "baseline", DIGEST, 20, 20)).rowcount
    if changed:
        db.execute(INSERT_ATTEMPT, (attempt, key, PAYLOAD))
        db.execute(EVENT, (key, attempt, ACTOR, "approval-consumed", None, 20))
    if commit:
        db.commit()
    return changed


class PersistenceReview(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="sg05h-review-")
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "review.db"
        with closing(connection(self.path)) as db, db:
            self.assertEqual(db.execute("PRAGMA journal_mode=WAL").fetchone(), ("wal",))
            for statement in ddl.values():
                db.execute(statement)
            approval(db, "one")

    def child(self, mode):
        return subprocess.Popen(
            [sys.executable, "-I", "-S", "-B", __file__, mode, str(self.path)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )

    def state(self):
        with closing(connection(self.path)) as db:
            return (
                db.execute("SELECT state FROM runner_approvals WHERE id='one'").fetchone()[0],
                db.execute("SELECT state FROM runner_attempts").fetchall(),
                db.execute("SELECT kind FROM runner_events ORDER BY id").fetchall(),
            )

    def test_thread_race_and_committed_replay(self):
        barrier = threading.Barrier(4, timeout=5)

        def compete(number):
            with closing(connection(self.path)) as db:
                barrier.wait()
                return reserve(db, attempt=str(number))

        with ThreadPoolExecutor(4) as pool:
            self.assertEqual(sorted(pool.map(compete, range(4))), [0, 0, 0, 1])
        self.assertEqual(self.state(), ("consumed", [("approval-consumed",)], [("approved",), ("approval-consumed",)]))

    def test_separate_process_contender(self):
        with closing(connection(self.path)) as first:
            reserve(first, commit=False)
            with self.child("compete") as second:
                self.assertEqual(second.stdout.readline().strip(), "contending")
                first.commit()
                out, err = second.communicate(timeout=10)
                self.assertEqual((second.returncode, out.strip(), err), (0, "0", ""))

    def test_sidecar_excludes_other_open_handles_and_process(self):
        sidecar = self.path.with_suffix(".lock")
        with sidecar.open("x+b") as owner:
            lock_sidecar(owner)
            with sidecar.open("r+b") as other, self.assertRaises(OSError):
                lock_sidecar(other)
            with self.child("lease") as child:
                output, err = child.communicate(timeout=10)
                self.assertEqual((child.returncode, output.strip(), err), (0, "busy", ""))
        with sidecar.open("r+b") as reopened:
            lock_sidecar(reopened)

    def test_closed_process_before_commit(self):
        with self.child("before-commit") as child:
            _, err = child.communicate(timeout=10)
            self.assertEqual((child.returncode, err), (41, ""))
        self.assertEqual(self.state(), ("approved", [], [("approved",)]))

    def test_closed_process_after_consume(self):
        with self.child("after-consume") as child:
            _, err = child.communicate(timeout=10)
            self.assertEqual((child.returncode, err), (41, ""))
        self.assertEqual(self.state(), ("consumed", [("approval-consumed",)], [("approved",), ("approval-consumed",)]))

    def test_closed_process_after_intent_retains_slot(self):
        with self.child("after-intent") as child:
            _, err = child.communicate(timeout=10)
            self.assertEqual((child.returncode, err), (41, ""))
        self.assertEqual(self.state(), ("consumed", [("launch-intent",)], [("approved",), ("approval-consumed",), ("launch-intent",)]))
        with closing(connection(self.path)) as db:
            with db:
                approval(db, "another")
            with self.assertRaises(sqlite3.IntegrityError), db:
                reserve(db, "another", "second-attempt")
            self.assertEqual(db.execute("SELECT state FROM runner_approvals WHERE id='another'").fetchone(), ("approved",))

    def test_failed_recovery_keeps_block_on_reopen(self):
        with closing(connection(self.path)) as db:
            reserve(db)
            with db:
                db.execute(PROGRESS, ("launch-intent", None, "attempt"))
            with db:
                db.execute(sql("reconcile", "UPDATE runner_attempts"),
                           ("cleanup-blocked", "interrupted-after-intent", 22, "attempt"))
                db.execute(EVENT, ("one", "attempt", ACTOR, "cleanup-blocked", "interrupted-after-intent", 22))
            with self.assertRaises(sqlite3.IntegrityError), db:
                db.execute(sql("recover", "UPDATE runner_attempts"), ("attempt",))
                # An unsatisfied foreign key makes the accompanying audit write fail.
                db.execute(EVENT, ("missing", "attempt", ACTOR, "recovered", "cleanup-verified", 24))
        self.assertEqual(self.state()[0:2], ("consumed", [("cleanup-blocked",)]))
        self.assertEqual(self.state()[2][-1], ("cleanup-blocked",))

    def test_failed_running_write_preserves_intent(self):
        with self.child("after-intent") as child:
            _, err = child.communicate(timeout=10)
            self.assertEqual((child.returncode, err), (41, ""))
        with closing(connection(self.path)) as db:
            db.execute("BEGIN IMMEDIATE")
            db.set_authorizer(lambda op, table, *_: sqlite3.SQLITE_DENY
                              if (op, table) == (sqlite3.SQLITE_UPDATE, "runner_attempts") else sqlite3.SQLITE_OK)
            with self.assertRaises(sqlite3.DatabaseError), db:
                db.execute(PROGRESS, ("running", 21, "attempt"))
        self.assertEqual(self.state()[0:2], ("consumed", [("launch-intent",)]))

    def test_final_state_requires_prior_launch(self):
        # Ask only about the benign lifecycle edge from a reserved fixture to
        # completed. A successful statement is always rolled back by this oracle.
        with closing(connection(self.path)) as db:
            reserve(db)
            authority = sql("_authority", "SELECT")
            self.assertIsNotNone(db.execute(authority, ("attempt", "approval-consumed")).fetchone())
            db.execute("BEGIN IMMEDIATE")
            try:
                changed = db.execute(sql("finish", "UPDATE runner_attempts"),
                                     ("completed", "exited", 22, 0, 0, False, "attempt")).rowcount
            except sqlite3.IntegrityError:
                changed = 0
            finally:
                db.rollback()
            self.assertEqual(changed, 0, "store accepted completion without launch intent")

    def test_write_failure_at_commit_rolls_back_all_three_writes(self):
        with closing(connection(self.path)) as db:
            reserve(db, commit=False)
            db.set_authorizer(lambda op, arg, *_: sqlite3.SQLITE_DENY
                              if (op, arg) == (sqlite3.SQLITE_TRANSACTION, "COMMIT") else sqlite3.SQLITE_OK)
            with self.assertRaises(sqlite3.DatabaseError):
                db.commit()
            db.rollback()
        self.assertEqual(self.state(), ("approved", [], [("approved",)]))

    def test_scope_digest_actor_expiry_and_pre_intent_revocation(self):
        with closing(connection(self.path)) as db, db:
            values = ["one", ACTOR, "audit", "baseline", DIGEST, 20, 20]
            for index, replacement in enumerate(["missing", "other", "other", "other", "other", 9, 30]):
                changed = values.copy()
                changed[index] = replacement
                self.assertEqual(db.execute(CONSUME, changed).rowcount, 0)
            db.commit()
            reserve(db)
            revoke = sql("revoke", "UPDATE runner_approvals")
            self.assertEqual(db.execute(revoke, (True, "one", ACTOR, True)).rowcount, 1)
            self.assertIsNone(db.execute(FRESH, ("one", 21, 21)).fetchone())
            self.assertEqual(db.execute(CONSUME, values).rowcount, 0)

    def test_expiry_at_write_lock_boundary(self):
        # Two clock readings bracket a real writer lock. Register the statement trace
        # to ensure the competing BEGIN has been issued before releasing the writer.
        waiting = threading.Event()
        clock = [20]

        def check():
            with closing(connection(self.path)) as other:
                sampled = clock[0]
                other.set_trace_callback(lambda stmt: waiting.set() if stmt == "BEGIN IMMEDIATE" else None)
                other.execute("BEGIN IMMEDIATE")
                fresh = other.execute(FRESH, ("one", sampled, sampled)).fetchone()
                self.assertIsNone(other.execute(FRESH, ("one", clock[0], clock[0])).fetchone())
                return fresh

        with ThreadPoolExecutor(1) as pool, closing(connection(self.path)) as holder:
            reserve(holder)
            holder.execute("BEGIN IMMEDIATE")
            pending = pool.submit(check)
            try:
                self.assertTrue(waiting.wait(5))
                clock[0] = 30
            finally:
                holder.rollback()
            self.assertIsNone(pending.result(timeout=6), "expired approval passed the intent predicate")

    def test_retry_after_approval_commit_has_one_authorization(self):
        # Model a lost acknowledgment and the method's allocation of a new ID on retry.
        with closing(connection(self.path)) as db, db:
            approval(db, "new-server-id")
        with closing(connection(self.path)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM runner_approvals WHERE state='approved'").fetchone(), (1,))

    def test_history_detects_damaged_manifest(self):
        with closing(connection(self.path)) as db, db:
            reserve(db)
            db.execute("UPDATE runner_attempts SET manifest=? WHERE id='attempt'", (b"damaged fixture",))
        with closing(connection(self.path)) as db:
            ordinary = [row for row in db.execute(HISTORY, ("audit", "baseline")) if row[1] == "attempt"]
            self.assertFalse(ordinary, "ordinary history still attributes an unverified attempt digest")


def helper(mode, name):
    path = Path(name).resolve(strict=True)
    if path.parent.parent != Path(tempfile.gettempdir()).resolve() or not path.parent.name.startswith("sg05h-review-") or path.name != "review.db":
        raise ValueError("Expected temporary review fixture")
    with closing(connection(path)) as db:
        if mode == "lease":
            with path.with_suffix(".lock").open("r+b") as other:
                try:
                    lock_sidecar(other)
                except OSError:
                    print("busy")
                else:
                    print("acquired")
            return
        if mode == "compete":
            print("contending", flush=True)
            print(reserve(db, attempt="process"))
            return
        if mode not in {"before-commit", "after-consume", "after-intent"}:
            raise ValueError("Unknown fixture")
        reserve(db, commit=mode != "before-commit")
        if mode == "after-intent":
            with db:
                db.execute("BEGIN IMMEDIATE")
                db.execute(PROGRESS, ("launch-intent", None, "attempt"))
                db.execute(EVENT, ("one", "attempt", ACTOR, "launch-intent", None, 21))
        os._exit(41)


class CleanupContractReview(unittest.TestCase):
    def test_observer_scope_survives_the_cleanup_proof_boundary(self):
        # Both observers report honestly about their own scope. Only one scope
        # can establish cleanup of this attempt. Project onto the actual record.
        contract = ast.parse((ROOT / "specguard/runner_contract.py").read_text(encoding="utf-8"))
        proof, = (node for node in contract.body if isinstance(node, ast.ClassDef) and node.name == "CleanupProof")
        fields = [node.target.id for node in proof.body if isinstance(node, ast.AnnAssign)]
        local = dict(attempt_id="attempt", processes_absent=True, allocations_absent=True,
                     inventory_id="original")
        other = dict(local, inventory_id="independent-empty-domain")
        self.assertNotEqual(tuple(local.get(k) for k in fields), tuple(other.get(k) for k in fields),
                            "the durable recovery decision cannot distinguish these observers from proof fields")


if __name__ == "__main__":
    if len(sys.argv) == 3 and not sys.argv[1].startswith("-"):
        helper(*sys.argv[1:])
    else:
        unittest.main()
