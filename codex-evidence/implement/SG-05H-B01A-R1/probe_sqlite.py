"""Observe SQLite transaction primitives on an isolated fixture store."""

import hashlib
import json
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_sqlite(directory):
    baseline = json.loads((directory / "synthetic-baseline.json").read_bytes())
    base = baseline["base"]
    records = baseline["canonical_records"]
    prior = base["persistence"]["prior_history_utf8"].encode("utf-8")
    attempt = base["lease"]["attempt"]
    candidate = bytes.fromhex(records["candidate"]["canonical_utf8_hex"])
    seal = bytes.fromhex(records["admission_seal"]["canonical_utf8_hex"])
    link = base["stage"]["link_set"][0]
    receipts = base["receipts"]
    path = directory / "custody-persistence.json"
    cases = {case["case_id"]: case["expected"] for case in json.loads(path.read_bytes())}
    atomic = cases["B01AR1-DB-ATOMIC"]
    rollback = cases["B01AR1-DB-ROLLBACK-EXACT-LIVE"]
    lost_reply = cases["B01AR1-DB-LOST-REPLY"]

    def projection(db):
        selection = ("admission", "record", "seal", "artifact", "link", "history")
        return [db.execute(f"SELECT count(*) FROM {table} WHERE attempt = ?", (attempt,)).fetchone()[0]
                for table in selection]

    def populate(db):
        for table, blob in (("admission", b"admitted"), ("record", candidate), ("seal", seal),
                            ("history", b"proof_only")):
            db.execute(f"INSERT INTO {table} VALUES (?, ?)", (attempt, blob))
        for index, raw in base["stage"]["artifacts_hex"].items():
            db.execute("INSERT INTO artifact VALUES (?, ?, ?)", (attempt, index, bytes.fromhex(raw)))
        for receipt in receipts.values():
            db.execute("INSERT INTO receipt VALUES (?, ?)", (receipt["id"], attempt))
        db.execute("INSERT INTO link VALUES (?, ?, ?)", (attempt, link["baseline"], link["criterion"]))

    def reject_duplicate(db, statement, values):
        try:
            db.execute(statement, values)
        except sqlite3.IntegrityError:
            return
        raise ValueError("Expected SQLite uniqueness error")

    with tempfile.TemporaryDirectory(prefix="sg-b01a-r1-sqlite-") as temp:
        db_path = Path(temp) / "oracle-check.db"
        with closing(sqlite3.connect(db_path, isolation_level=None)) as writer, \
                closing(sqlite3.connect(db_path, isolation_level=None)) as reader:
            for table in ("admission", "record", "seal", "history"):
                writer.execute(f"CREATE TABLE {table}(attempt TEXT PRIMARY KEY, payload BLOB NOT NULL)")
            writer.executescript("""
                CREATE TABLE artifact(attempt TEXT, idx TEXT, payload BLOB, PRIMARY KEY(attempt, idx));
                CREATE TABLE link(attempt TEXT, baseline TEXT, criterion TEXT, PRIMARY KEY(attempt, baseline, criterion));
                CREATE TABLE receipt(id TEXT PRIMARY KEY, attempt TEXT);
            """)
            writer.execute("INSERT INTO history VALUES ('prior', ?)", (prior,))

            writer.execute("BEGIN")
            writer.execute("INSERT INTO record VALUES (?, ?)", (attempt, candidate))
            require(projection(reader) == atomic["projection_before"], "In-flight row visible")
            writer.execute("ROLLBACK")
            require(projection(reader) == rollback["projected_after_verified_rollback"], "Partial rollback survived")

            writer.execute("BEGIN")
            populate(writer)
            require(projection(reader) == atomic["projection_before"], "Uncommitted graph visible")
            writer.execute("COMMIT")
            require(projection(reader) == atomic["projection_after"], "Complete commit missing")
            reject_duplicate(writer, "INSERT INTO record VALUES (?, ?)", (attempt, b"conflict"))
            reject_duplicate(writer, "INSERT INTO receipt VALUES (?, ?)", (receipts["host"]["id"], "other-attempt"))

        with closing(sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True)) as reopened:
            stored = reopened.execute("SELECT payload FROM record WHERE attempt = ?", (attempt,)).fetchone()[0]
            stored_seal = reopened.execute("SELECT payload FROM seal WHERE attempt = ?", (attempt,)).fetchone()[0]
            stored_link = reopened.execute("SELECT baseline, criterion FROM link WHERE attempt = ?", (attempt,)).fetchone()
            prior_now = reopened.execute("SELECT payload FROM history WHERE attempt = 'prior'").fetchone()[0]
            require(stored == candidate and stored_seal == seal and stored_link == (link["baseline"], link["criterion"])
                    and hashlib.sha256(prior_now).hexdigest() == base["persistence"]["prior_history_sha256"],
                    "Read-only reopen changed bytes, links or history")
            require(projection(reopened) == atomic["projection_after_reopen"] == lost_reply["after_replay"]
                    and reopened.total_changes == 0, "Reopen or exact read added projections")
    print(f"SQLite {sqlite3.sqlite_version}: isolated visibility, rollback, two uniqueness constraints, "
          "read-only reopen and stable history checked")


if __name__ == "__main__":
    verify_sqlite(Path(__file__).resolve().parent)
