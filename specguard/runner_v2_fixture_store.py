"""SQLite projections of authorized simulated events in a test-owned file."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from threading import Lock, RLock
from weakref import WeakValueDictionary

from .runner_v2_fixture import SEAL, bounded, prepare_admission, teardown_window, uint, validate_recovery
from .runner_v2_wire import ProtocolDenied, canonical, require, sha


PROJECTIONS = ("admission", "record", "seal", "artifact", "link", "history")
EVIDENCE_TABLES = (*PROJECTIONS, "receipt", "admission_journal")
SURFACES = ("read", "search", "reopen", "export")
_ORDERS = WeakValueDictionary()
_ORDERS_LOCK = Lock()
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
CREATE TABLE admission_journal(attempt TEXT PRIMARY KEY NOT NULL REFERENCES admission(attempt), data BLOB NOT NULL);
CREATE TABLE recovery_block(attempt TEXT PRIMARY KEY NOT NULL, data BLOB NOT NULL);
CREATE TABLE recovery_clear(challenge TEXT PRIMARY KEY NOT NULL, attempt TEXT UNIQUE NOT NULL, data BLOB NOT NULL);
CREATE TABLE authority_epoch(id INTEGER PRIMARY KEY CHECK (id=1), domain BLOB NOT NULL);
CREATE TABLE grant_consumption(grant_id TEXT PRIMARY KEY NOT NULL, grant BLOB NOT NULL, intent BLOB NOT NULL,
                               released INTEGER NOT NULL DEFAULT 0 CHECK (released IN (0, 1)));
CREATE UNIQUE INDEX single_live_grant ON grant_consumption(released) WHERE released=0;
CREATE TABLE unresolved(attempt TEXT PRIMARY KEY NOT NULL);
"""


class FixtureStore:
    """The caller supplies a disposable file and an ordered fake authority clock.

    Only the fake event is serialized with authorization. SQLite projects that event
    atomically for fixture observations. Native conditional durability is a separate boundary.
    """

    def __init__(self, path, *, reopen=False, detector=None):
        self.path = Path(path).resolve()
        with _ORDERS_LOCK:
            self.order = _ORDERS.setdefault(self.path, RLock())
        require(self.path.is_file() if reopen else not self.path.exists(), "fixture-store-path")
        self.db = sqlite3.connect(self.path, isolation_level=None, timeout=0)
        self.db.execute("PRAGMA foreign_keys = ON")
        if not reopen:
            self.db.executescript(SCHEMA)
        self._stages = {}
        self._denied = set()
        self._detector = detector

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
        with self.order:
            self.db.execute("INSERT INTO recovery_block VALUES (?, ?)", (info["attempt"], canonical(info)))

    def finish_teardown(self, block, origins, **observations):
        with self.order:
            try:
                return teardown_window(origins, **observations)
            except ProtocolDenied:
                self.block(block)
                raise

    @staticmethod
    def _unresolved(db):
        return db.execute("SELECT EXISTS(SELECT 1 FROM unresolved)").fetchone()[0] == 1

    @staticmethod
    def _blocked(db):
        return FixtureStore._unresolved(db) or db.execute("SELECT EXISTS(SELECT 1 FROM recovery_block)").fetchone()[0] == 1

    def is_blocked(self):
        with closing(self._reader()) as reader:
            reader.execute("BEGIN")
            return self._blocked(reader)

    def current_domain(self):
        with closing(self._reader()) as reader:
            row = reader.execute("SELECT domain FROM authority_epoch WHERE id=1").fetchone()
            return json.loads(row[0]) if row else None

    def work_guard(self, domain):
        # A separate committed snapshot also sees the old block during a tentative clear.
        with closing(self._reader()) as reader:
            reader.execute("BEGIN")
            require(not self._blocked(reader), "fixture-work-blocked")
            row = reader.execute("SELECT domain FROM authority_epoch WHERE id=1").fetchone()
            require(row is None or row == (canonical(domain),), "fixture-authority-epoch")

    def consume(self, identity, grant, intent, domain):
        self._begin()
        try:
            self.work_guard(domain)
            self.db.execute("INSERT INTO grant_consumption(grant_id, grant, intent) VALUES (?, ?, ?)",
                            (identity, grant, intent))
            self.db.execute("COMMIT")
        except sqlite3.IntegrityError:
            raise ProtocolDenied("lease-contention") from None
        finally:
            self._rollback()

    def active_binding(self, identity):
        with closing(self._reader()) as reader:
            return reader.execute("SELECT grant, intent FROM grant_consumption WHERE grant_id=? AND released=0",
                                  (identity,)).fetchone()

    def release(self, lease):
        journal = self._journal(self.db, lease["attempt"])
        require(journal is not None and json.loads(journal[0])["lease"] == lease, "lease-no-durable-disposition")
        updated = self.db.execute("UPDATE grant_consumption SET released=1 WHERE grant_id=? AND released=0", (lease["grant"],))
        require(updated.rowcount == 1, "authority-custody")

    def clear(self, attempt, observation, sample_current, *, before_durable=None):
        """Sample fake recovery authority and clock after acquiring the SQLite writer."""
        with self.order:
            self._begin()
            try:
                challenge = observation["challenge"]["id"]
                require(self.db.execute("SELECT 1 FROM recovery_clear WHERE challenge=?", (challenge,)).fetchone() is None,
                        "recovery-challenge-spent")
                row = self.db.execute("SELECT data FROM recovery_block WHERE attempt=?", (attempt,)).fetchone()
                require(row is not None and not self._unresolved(self.db), "recovery-block")
                if before_durable is not None:
                    before_durable()
                current = sample_current()
                effect = validate_recovery(observation, json.loads(row[0]), current)
                previous = self.current_domain()
                require(previous is None or previous == current["domain"], "fixture-authority-epoch")
                domain = current["domain"] | {"authorityEpoch": effect["authorityEpoch"]}
                self.db.execute("INSERT INTO recovery_clear VALUES (?, ?, ?)", (challenge, attempt, canonical(effect)))
                self.db.execute("INSERT OR REPLACE INTO authority_epoch VALUES (1, ?)", (canonical(domain),))
                self.db.execute("UPDATE grant_consumption SET released=1 WHERE released=0")
                self.db.execute("DELETE FROM recovery_block WHERE attempt=?", (attempt,))
                try:
                    self._commit()
                except sqlite3.Error:
                    self._rollback()
                    self._record_unresolved(attempt)
                    raise ProtocolDenied("recovery-unresolved") from None
                return effect
            finally:
                self._rollback()

    def _begin(self):
        try:
            self.db.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as error:
            if error.sqlite_errorcode == sqlite3.SQLITE_BUSY:
                raise ProtocolDenied("fixture-writer-wait") from None
            raise ProtocolDenied("fixture-writer-unavailable") from None

    def _commit(self):
        self.db.execute("COMMIT")

    def _rollback(self):
        if self.db.in_transaction:
            self.db.execute("ROLLBACK")

    def projection(self, attempt):
        with closing(self._reader()) as reader:
            reader.execute("BEGIN")
            return [reader.execute(f"SELECT count(*) FROM {table} WHERE attempt=?", (attempt,)).fetchone()[0]
                    for table in PROJECTIONS]

    def evidence_snapshot(self):
        with closing(self._reader()) as reader:
            reader.execute("BEGIN")
            return {table: tuple(reader.execute(f"SELECT * FROM {table} ORDER BY {self._row_order(table)}"))
                    for table in EVIDENCE_TABLES}

    @staticmethod
    def _row_order(table):
        return "1, 2" if table in ("artifact", "link") else "1"

    def staged(self, attempt):
        return self._stages.get(attempt)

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

    def stage(self, graph, shared, **capture):
        attempt = graph["lease"]["attempt"]
        with self.order:
            require(not self.is_blocked() and attempt not in self._denied, "admission-fenced")
            try:
                stage = prepare_admission(graph, shared, self._detector, **capture)
                require(self._stages.setdefault(attempt, stage) == stage, "admission-changed-stage")
            except ProtocolDenied:
                self._deny(attempt)
                raise
            return stage

    def _deny(self, attempt):
        self._stages.pop(attempt, None)
        self._denied.add(attempt)

    def _record_unresolved(self, attempt):
        self.db.execute("INSERT OR IGNORE INTO unresolved VALUES (?)", (attempt,))
        self._stages.clear()

    def admit(self, stage, offered, authority, at, *, before_durable=None, rollback=False):
        require(authority.store is self, "admission-authority-store")
        with self.order:
            return self._admit(stage, offered, authority, at, before_durable, rollback)

    def _admit(self, stage, offered, authority, at, before_durable, rollback):
        require(self._stages.get(stage.attempt) == stage, "admission-stage-unavailable")
        candidate, grant = json.loads(stage.candidate), json.loads(stage.grant)
        # Busy before acquiring the writer lock leaves the exact volatile stage eligible for recheck.
        self._begin()
        raw = None
        committing = False
        try:
            raw = self._seal(stage, offered, candidate, grant)
            self._insert(stage, raw)
            if before_durable is not None:
                before_durable()
            if rollback:
                return False
            event = at() if callable(at) else at
            require(stage.staged_at <= uint(offered["eventLo"]) <= event == uint(offered["eventHi"]),
                    "admission-event-order")
            authority.guard(grant, candidate["lease"], event)
            authority.custody_guard(grant, candidate["lease"], stage.intent)
            authority.authenticate_event(raw)
            self.db.execute("INSERT INTO admission_journal VALUES (?, ?)", (stage.attempt, raw))
            committing = True
            self._commit()
            self._stages.pop(stage.attempt, None)
            return True
        except sqlite3.IntegrityError as error:
            self._deny(stage.attempt)
            reason = {"UNIQUE constraint failed: record.attempt": "admission-attempt-unique",
                      "UNIQUE constraint failed: receipt.id": "admission-receipt-unique"}.get(str(error), "admission-integrity")
            raise ProtocolDenied(reason) from None
        except sqlite3.Error:
            # A failure during projection or COMMIT must not be retried on an unproved result.
            self._rollback()
            self._deny(stage.attempt)
            if committing:
                with closing(self._reader()) as reader:
                    if self._journal(reader, stage.attempt) == (raw,):
                        raise ProtocolDenied("admission-reply-lost") from None
            self._record_unresolved(stage.attempt)
            raise ProtocolDenied("admission-unresolved") from None
        except BaseException:
            self._deny(stage.attempt)
            raise
        finally:
            self._rollback()

    @staticmethod
    def _journal(db, attempt):
        return db.execute("SELECT data FROM admission_journal WHERE attempt=?", (attempt,)).fetchone()

    def replay(self, stage, seal, authority, at, *, surface="read"):
        require(surface in SURFACES and authority.store is self, "replay-surface")
        candidate, grant = json.loads(stage.candidate), json.loads(stage.grant)
        expected_seal = self._seal(stage, seal, candidate, grant)
        with authority.lock:
            authority.read_guard(candidate["scope"], at)
            with closing(self._reader()) as db:
                db.execute("BEGIN")
                require(not self._unresolved(db), "replay-trust")
                attempt = (stage.attempt,)
                record = db.execute("SELECT data FROM record JOIN admission USING(attempt) WHERE attempt=?", attempt).fetchone()
                stored = db.execute("SELECT data FROM seal WHERE attempt=?", attempt).fetchone()
                receipts = db.execute("SELECT id, data FROM receipt WHERE attempt=? ORDER BY id", attempt).fetchall()
                artifacts = db.execute("SELECT idx, data FROM artifact WHERE attempt=? ORDER BY idx", attempt).fetchall()
                links = db.execute("SELECT baseline, criterion FROM link WHERE attempt=? ORDER BY baseline, criterion", attempt).fetchall()
                history = db.execute("SELECT data FROM history WHERE attempt=?", attempt).fetchone()
                require(record is not None, "replay-not-admitted")
                require(self._journal(db, stage.attempt) == (expected_seal,), "replay-journal")
                require(record == (stage.candidate,) and stored == (expected_seal,) and history == (b"proof_only",)
                        and receipts == sorted(stage.receipts) and artifacts == sorted(stage.artifacts)
                        and links == sorted(stage.links), "replay-graph")
        return stage.candidate, expected_seal, stage.links
