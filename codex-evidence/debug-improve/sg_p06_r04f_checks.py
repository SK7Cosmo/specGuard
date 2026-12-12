"""Independent arithmetic, ordering and storage observations for the R04F review."""

from contextlib import closing
from hashlib import new, sha256
from itertools import permutations
from pathlib import Path
import sqlite3
from struct import pack
from tempfile import TemporaryDirectory


def source_identity():
    def git_oid(algorithm, content):
        return new(algorithm, b"blob " + str(len(content)).encode("ascii") + b"\0" + content).digest()

    leaves = b"alpha", b"bravo"
    expected_bad_entries = {
        "sha1": "ab962a119f8d9f33410e7c7384f30c5048be67255be78657fd0111c715efe0f2",
        "sha256": "78fe7174f80b8e1bcb2886955ab532c9eef0e3d7cc083b5afd1723ca9cc13b91",
    }
    for algorithm, expected_bad_digest in expected_bad_entries.items():
        alpha_oid, bravo_oid = [git_oid(algorithm, leaf) for leaf in leaves]
        assert alpha_oid != bravo_oid
        path = b"x.txt"
        raw_digest = sha256(leaves[0]).digest()
        wrong_entry = (
            pack(">IH", 0, len(path)) + path + pack(">BB", 0, len(bravo_oid))
            + bravo_oid + pack(">Q", len(leaves[0])) + raw_digest
        )
        assert sha256(wrong_entry).hexdigest() == expected_bad_digest
        oid_start = 8 + len(path)
        good_entry = wrong_entry[:oid_start] + alpha_oid + wrong_entry[oid_start + len(bravo_oid):]
        assert good_entry[-32:] == wrong_entry[-32:] == raw_digest
        assert sha256(wrong_entry).digest() != sha256(good_entry).digest()
        print(f"{algorithm}: wrong ENTRY {expected_bad_digest}; verified blob OID differs")


def admission_order():
    check, expiry, publication = 98, 100, 101
    assert check < expiry <= publication
    assert [tick < expiry for tick in (99, 100, 101)] == [True, False, False]
    for cause in ("revocation", "cancellation", "baseline mutation"):
        winning_commits = [order for order in permutations((cause, "commit")) if order[0] == "commit"]
        assert winning_commits == [("commit", cause)]
    # D-RUN-04 checks both scoped role bindings. D-RUN-05 can be read as counting sessions.
    role_sessions = ("alice-session", "alice-session")
    live_sessions = {"alice-session"}
    assert all(session in live_sessions for session in role_sessions)
    assert len(set(role_sessions) & live_sessions) == 1
    print("Admission: 98/100/101 ms reproduced; exact cutoff loses; two live role bindings, one session")


def terminal_time():
    occurrence, receipt, drain = 11500, 12000, 26750
    limit = 15000
    assert drain - occurrence == 15250 and drain - receipt == 14750
    cutoff_ns = (occurrence + limit) * 1_000_000
    assert [tick < cutoff_ns for tick in (cutoff_ns - 1, cutoff_ns, cutoff_ns + 1)] == [True, False, False]
    completions = ((cutoff_ns - 2, cutoff_ns - 1), (cutoff_ns - 1, cutoff_ns + 1))
    assert [upper < cutoff_ns for _, upper in completions] == [True, False]
    print("Terminal: 15.250 s from occurrence, 14.750 s from receipt; cutoff 26.500 s host time")


def producer_order():
    request, fence, empty_scan, late_birth = 1, 2, 3, 4
    assert request < fence < empty_scan < late_birth
    legal_orders = []
    for order in permutations(("resolve", "seal", "fresh census", "clear")):
        resolved, sealed, censused, cleared = [order.index(event) for event in (
            "resolve", "seal", "fresh census", "clear"
        )]
        if resolved < sealed < censused < cleared:
            legal_orders.append(order)
    assert legal_orders == [("resolve", "seal", "fresh census", "clear")]
    print("Recovery: preliminary census at 3 ms misses birth at 4 ms; eligible census must follow seal")


def sqlite_commit_wait():
    # Generic SQLite behavior only. No authority, evidence schema, or runner is used.
    with TemporaryDirectory(prefix="sg-r04f-sqlite-") as directory:
        database = Path(directory) / "example.sqlite3"
        with closing(sqlite3.connect(database, timeout=0)) as writer, closing(
            sqlite3.connect(database, timeout=0)
        ) as reader:
            assert writer.execute("PRAGMA journal_mode=DELETE").fetchone() == ("delete",)
            writer.execute("CREATE TABLE sample (value INTEGER)")
            reader.execute("BEGIN")
            assert reader.execute("SELECT count(*) FROM sample").fetchone() == (0,)
            writer.execute("BEGIN IMMEDIATE")
            writer.execute("INSERT INTO sample VALUES (1)")
            try:
                writer.commit()
            except sqlite3.OperationalError as error:
                assert error.sqlite_errorcode == sqlite3.SQLITE_BUSY
            else:
                raise AssertionError("Expected the reader to block COMMIT")
            assert writer.in_transaction
            reader.rollback()
            writer.commit()
            assert reader.execute("SELECT count(*) FROM sample").fetchone() == (1,)
            writer.execute("INSERT INTO sample VALUES (2)")
            writer.rollback()
            assert reader.execute("SELECT count(*) FROM sample").fetchone() == (1,)
    print(f"SQLite {sqlite3.sqlite_version}: live transaction after SQLITE_BUSY; retry and rollback verified")


if __name__ == "__main__":
    source_identity()
    admission_order()
    terminal_time()
    producer_order()
    sqlite_commit_wait()
