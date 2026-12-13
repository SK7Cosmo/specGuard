"""Observe the real collection guard and isolate each frozen denial assertion."""

from contextlib import closing
from io import StringIO
from pathlib import Path
import sqlite3
import sys
import unittest
from unittest.mock import patch


CASES = {
    "CONFINEMENT-WRITER-REMAINS": (
        "writer_inventory", "closed_before_artifact_collection", "unknown_or_live",
    ),
    "CONFINEMENT-LINK-COUNT": ("artifact_link_count", 1, 2),
}
TABLES = (
    "admission", "admission_journal", "artifact", "authority_epoch", "grant_consumption",
    "history", "link", "receipt", "record", "recovery_block", "recovery_clear", "seal", "unresolved",
)


def snapshot(path):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as reader:
        reader.execute("BEGIN")
        tables = reader.execute("SELECT name FROM sqlite_schema WHERE type='table' ORDER BY name")
        assert tuple(name for (name,) in tables) == TABLES
        return {table: tuple(reader.execute(f"SELECT * FROM {table} ORDER BY rowid")) for table in TABLES}


def audit(root, workspace):
    sys.path[:0] = [str(root), str(root / "tests")]
    import specguard.runner_v2_fixture as fixture
    from test_runner_v2_fixture import FixtureOracles

    collect = fixture.FixtureAttempt.collect
    validate = fixture.validate_guest_confinement
    receive_source = fixture.FixtureAttempt.receive_source

    class Selected(FixtureOracles):
        @classmethod
        def setUpClass(cls):
            super().setUpClass()
            cls.cases = {case: cls.cases[case]}

        def fixture_store(self, _path, *, reopen=False, detector=None):
            return super().fixture_store(database, reopen=reopen, detector=detector)

    def observe_source(attempt, at, protocol, transcript, invocation, approved, observed, *, hello_at):
        assert observed == approved
        receive_source(attempt, at, protocol, transcript, invocation, approved, observed, hello_at=hello_at)
        assert protocol.source_state == "ready"
        assert (protocol.effects["ready_frames"], protocol.effects["new_publications"]) == (1, 1)
        events.append("ready")

    def observe_guard(approved, observed):
        assert {key for key in approved.keys() | observed.keys() if approved.get(key) != observed.get(key)} == {field}
        assert (approved[field], observed[field]) == (expected, changed)
        events.append("guard")
        if omit:
            observed = observed | {field: expected}
        validate(approved, observed)

    def observe_collection(attempt, approved, observed):
        assert attempt.state == "executed"
        assert (attempt.start_intents, attempt.possible_sends, attempt.accepted_starts,
                attempt.first_executions, attempt.collections) == (1, 1, 1, 1, 0)
        store = attempt.authority.store
        assert store.path == database
        before = snapshot(database)
        assert before["history"] and before["history"][0][0] == "prior"
        assert len(before["history"]) == len(before["grant_consumption"]) == 1
        assert all(not rows for table, rows in before.items() if table not in {"history", "grant_consumption"})
        events.append("collect")
        snapshots.append(before)
        with patch.object(fixture, "validate_guest_confinement", observe_guard):
            try:
                collect(attempt, approved, observed)
            except fixture.ProtocolDenied as denied:
                assert not omit and str(denied) == "guest-confinement" and denied.wire_reply is None
                assert attempt.collections == 0 and store.staged(attempt.lease["attempt"]) is None
                assert snapshot(database) == before
                events.append("denied")
                raise
        assert omit and attempt.collections == 1
        events.append("accepted")

    for case, (field, expected, changed) in CASES.items():
        for omit in (False, True):
            database = workspace / f"{case.lower()}-{'omit' if omit else 'intact'}.db"
            assert not database.exists()
            events = []
            snapshots = []
            test = Selected("test_frozen_inventory_and_media")
            with patch.object(fixture.FixtureAttempt, "receive_source", observe_source), \
                    patch.object(fixture.FixtureAttempt, "collect", observe_collection):
                result = unittest.TextTestRunner(stream=StringIO()).run(unittest.TestSuite([test]))
            assert result.testsRun == 1 and not result.errors, result.errors
            if omit:
                assert events == ["ready", "collect", "guard", "accepted"], events
                (failed, message), = result.failures
                assert case in str(failed) and "ProtocolDenied not raised" in message
                print(f"{case} negative control: omitting only {field} at collection accepted one collection; "
                      "the selected test failed with ProtocolDenied not raised.")
                continue
            assert result.wasSuccessful(), result.failures
            assert events == ["ready", "collect", "guard", "denied"], events
            # The selected test has closed both fixture store handles at this point.
            before, = snapshots
            assert snapshot(database) == before
            print(f"{case} ({expected!r} -> {changed!r}): READY=1, accepted START=1, executed=1, "
                  "collection guard entered once; guest-confinement, no reply or retained stage, collections=0. "
                  "All 13 SQLite tables, including prior history, identical before, after and on post-close reopen.")


if __name__ == "__main__":
    audit(*(Path(arg).resolve(strict=True) for arg in sys.argv[1:]))
