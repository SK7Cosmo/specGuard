"""SQLite projections of authorized simulated events in a test-owned file."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

from .runner_v2_fixture import SEAL, bounded, uint, validate_recovery
from .runner_v2_wire import ProtocolDenied, canonical, require, sha


PROJECTIONS = ("admission", "record", "seal", "artifact", "link", "history")
SCHEMA = """
CREATE TABLE record(attempt TEXT PRIMARY KEY NOT NULL, data BLOB NOT NULL);
CREATE TABLE seal(attempt TEXT PRIMARY KEY NOT NULL REFERENCES record(attempt), data BLOB NOT NULL);
CREATE TABLE receipt(id TEXT PRIMARY KEY NOT NULL, attempt TEXT NOT NULL REFERENCES record(attempt), data BLOB NOT NULL);
CREATE TABLE artifact(attempt TEXT NOT NULL REFERENCES record(attempt), idx TEXT NOT NULL, data BLOB NOT NULL,
                      PRIMARY KEY(attempt, idx));
CREATE TABLE link(attempt TEXT NOT NULL REFERENCES record(attempt), baseline TEXT NOT NULL, criterion TEXT NOT NULL,
                  PRIMARY KEY(attempt, baseline, criterion));
CREATE TABLE admission(attempt TEXT PRIMARY KEY NOT NULL REFERENCES record(attempt));
CREATE TABLE history(attempt TEXT PRIMARY KEY NOT NULL, data BLOB NOT NULL);
CREATE TABLE recovery_block(attempt TEXT PRIMARY KEY NOT NULL, data BLOB NOT NULL);
CREATE TABLE recovery_clear(challenge TEXT PRIMARY KEY NOT NULL, attempt TEXT UNIQUE NOT NULL, data BLOB NOT NULL);
CREATE TABLE unresolved(attempt TEXT PRIMARY KEY NOT NULL);
"""


class FixtureStore:
    """The caller supplies a disposable file and an ordered fake authority clock.

    Only the fake event is serialized with authorization. SQLite projects that event
    atomically for fixture observations. Native conditional durability is a separate boundary.
    """

    def __init__(self, path, *, reopen=False):
        self.path = Path(path).resolve()
        require(self.path.is_file() if reopen else not self.path.exists(), "fixture-store-path")
        self.db = sqlite3.connect(self.path, isolation_level=None, timeout=0)
        self.db.execute("PRAGMA foreign_keys = ON")
        if not reopen:
            self.db.executescript(SCHEMA)
        self._stages = {}
        self._denied = set()
        self._unknown = self.db.execute("SELECT EXISTS(SELECT 1 FROM unresolved)").fetchone()[0] == 1

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.db.close()
        self._stages.clear()

    def seed_history(self, raw):
        self.db.execute("INSERT INTO history VALUES ('prior', ?)", (raw,))

    def prior_history(self):
        with closing(self._reader()) as reader:
            return reader.execute("SELECT data FROM history WHERE attempt='prior'").fetchone()[0]

    def block(self, info):
        self.db.execute("INSERT INTO recovery_block VALUES (?, ?)", (info["attempt"], canonical(info)))

    def is_blocked(self):
        return self._unknown or self.db.execute("SELECT EXISTS(SELECT 1 FROM recovery_block)").fetchone()[0] == 1

    def clear(self, attempt, observation, sample_current):
        """Sample fake recovery authority and clock after acquiring the SQLite writer."""
        self.db.execute("BEGIN IMMEDIATE")
        try:
            row = self.db.execute("SELECT data FROM recovery_block WHERE attempt=?", (attempt,)).fetchone()
            require(row is not None and not self._unknown, "recovery-block")
            effect = validate_recovery(observation, json.loads(row[0]), **sample_current())
            self.db.execute("INSERT INTO recovery_clear VALUES (?, ?, ?)", (effect["challenge_consumed"], attempt, canonical(effect)))
            self.db.execute("DELETE FROM recovery_block WHERE attempt=?", (attempt,))
            self.db.execute("COMMIT")
            return effect
        except BaseException:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
            raise

    def projection(self, attempt):
        with closing(self._reader()) as reader:
            return [reader.execute(f"SELECT count(*) FROM {table} WHERE attempt=?", (attempt,)).fetchone()[0]
                    for table in PROJECTIONS]

    def _reader(self):
        return sqlite3.connect(self.path.as_uri() + "?mode=ro", uri=True, isolation_level=None, timeout=0)

    def _insert(self, stage, seal):
        attempt = stage.attempt
        self.db.execute("INSERT INTO record VALUES (?, ?)", (attempt, stage.candidate))
        self.db.execute("INSERT INTO seal VALUES (?, ?)", (attempt, seal))
        self.db.executemany("INSERT INTO receipt VALUES (?, ?, ?)",
                            [(key, attempt, raw) for key, raw in stage.receipts])
        self.db.executemany("INSERT INTO artifact VALUES (?, ?, ?)",
                            [(attempt, index, raw) for index, raw in stage.artifacts])
        self.db.executemany("INSERT INTO link VALUES (?, ?, ?)", [(attempt, *row) for row in stage.links])
        self.db.execute("INSERT INTO history VALUES (?, ?)", (attempt, b"proof_only"))
        self.db.execute("INSERT INTO admission VALUES (?)", (attempt,))

    @staticmethod
    def _seal(stage, offered, candidate, grant):
        raw = bounded(offered, SEAL, 4096, "sg.runner.admission.v2")
        require(offered["attempt"] == stage.attempt and offered["lease"] == candidate["lease"]
                and offered["candidate"] == sha(stage.candidate).hex()
                and offered["grant"] == candidate["grant"] == sha(stage.grant).hex()
                and offered["approver"] == grant["approver"] and offered["operator"] == grant["operator"]
                and offered["policy"] == candidate["scope"]["policy"] and offered["baseline"] == candidate["scope"]["baseline"]
                and uint(offered["journalSequence"]) > 0 and uint(offered["eventLo"]) <= uint(offered["eventHi"]),
                "admission-seal")
        return raw

    def stage(self, stage):
        require(not self.is_blocked() and stage.attempt not in self._denied, "admission-fenced")
        previous = self._stages.setdefault(stage.attempt, stage)
        if previous != stage:
            self._deny(stage.attempt)
            raise ProtocolDenied("admission-changed-stage")

    def _deny(self, attempt):
        self._stages.pop(attempt, None)
        self._denied.add(attempt)

    def record_unresolved(self, attempt):
        self.db.execute("INSERT OR IGNORE INTO unresolved VALUES (?)", (attempt,))
        self._unknown = True
        self._stages.clear()

    def admit(self, stage, offered, authority, at, *, before_durable=None, rollback=False):
        require(self._stages.get(stage.attempt) is not None, "admission-stage-unavailable")
        self.stage(stage)
        candidate, grant = json.loads(stage.candidate), json.loads(stage.grant)
        raw = self._seal(stage, offered, candidate, grant)
        try:
            # Busy before acquiring the writer lock is a verified zero-write attempt.
            self.db.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as error:
            if error.sqlite_errorcode == sqlite3.SQLITE_BUSY:
                raise ProtocolDenied("fixture-writer-wait") from None
            self._deny(stage.attempt)
            raise ProtocolDenied("fixture-writer-unavailable") from None
        try:
            self._insert(stage, raw)
            if before_durable is not None:
                before_durable()
            if rollback:
                self.db.execute("ROLLBACK")
                return False
            with authority.lock:
                event = at() if callable(at) else at
                require(stage.staged_at <= uint(offered["eventLo"]) <= event == uint(offered["eventHi"]),
                        "admission-event-order")
                authority.guard(grant, candidate["lease"], event)
                self.db.execute("COMMIT")
            self._stages.pop(stage.attempt, None)
            return True
        except sqlite3.IntegrityError as error:
            self.db.execute("ROLLBACK")
            self._deny(stage.attempt)
            reason = {"UNIQUE constraint failed: record.attempt": "admission-attempt-unique",
                      "UNIQUE constraint failed: receipt.id": "admission-receipt-unique"}.get(str(error), "admission-integrity")
            raise ProtocolDenied(reason) from None
        except sqlite3.Error:
            # A failure during projection or COMMIT must not be retried on an unproved result.
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
            self.record_unresolved(stage.attempt)
            raise ProtocolDenied("admission-unresolved") from None
        except BaseException:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
            self._deny(stage.attempt)
            raise

    def replay(self, stage, seal, authority, at, *, seal_authenticated, surface="read"):
        require(surface in ("read", "search", "reopen", "export"), "replay-surface")
        candidate, grant = json.loads(stage.candidate), json.loads(stage.grant)
        expected_seal = self._seal(stage, seal, candidate, grant)
        with authority.lock:
            authority.read_guard(candidate["scope"], at)
            require(not self._unknown and seal_authenticated is True, "replay-trust")
            with closing(self._reader()) as db:
                db.execute("BEGIN")
                attempt = (stage.attempt,)
                record = db.execute("SELECT data FROM record JOIN admission USING(attempt) WHERE attempt=?", attempt).fetchone()
                stored = db.execute("SELECT data FROM seal WHERE attempt=?", attempt).fetchone()
                receipts = db.execute("SELECT id, data FROM receipt WHERE attempt=? ORDER BY id", attempt).fetchall()
                artifacts = db.execute("SELECT idx, data FROM artifact WHERE attempt=? ORDER BY idx", attempt).fetchall()
                links = db.execute("SELECT baseline, criterion FROM link WHERE attempt=? ORDER BY baseline, criterion", attempt).fetchall()
                history = db.execute("SELECT data FROM history WHERE attempt=?", attempt).fetchone()
                require(record == (stage.candidate,) and stored == (expected_seal,) and history == (b"proof_only",)
                        and receipts == sorted(stage.receipts) and artifacts == sorted(stage.artifacts)
                        and links == sorted(stage.links), "replay-graph")
        return stage.candidate, expected_seal, stage.links
