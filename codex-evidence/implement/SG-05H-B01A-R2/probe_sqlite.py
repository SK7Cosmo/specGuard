"""Observe the test-owned SQLite projection on the exact joined R2 graphs."""

import json
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

import runpy

verifier = runpy.run_path(str(Path(__file__).with_name("verify_packet.py")))
pin, raw_blob, serial = (verifier[key] for key in ("pin", "raw_blob", "serial"))


ROOT = Path(__file__).resolve().parent


def attach(writer, graph):
    key = graph["lease"]["attempt"]
    writer.execute("INSERT INTO record VALUES (?,?)", (key,serial(graph["candidate"])))
    writer.execute("INSERT INTO seal VALUES (?,?)", (key,serial(graph["seal"])))
    for r in graph["receipts"].values():
        writer.execute("INSERT INTO receipt VALUES (?,?,?)", (r["id"],key,serial(r)))
    for idx,blob in graph["admitted_blobs"].items():
        writer.execute("INSERT INTO artifact VALUES (?,?,?)", (key,idx,raw_blob(blob)))
    for link in graph["links"]:
        writer.execute("INSERT INTO link VALUES (?,?,?)", (key,link["baseline"],link["criterion"]))
    writer.execute("INSERT INTO admission VALUES (?)", (key,))
    writer.execute("INSERT INTO history VALUES (?,?)", (key,b"proof_only"))


def projection(db, key):
    return [db.execute(f"SELECT count(*) FROM {name} WHERE attempt=?", (key,)).fetchone()[0]
            for name in ("admission","record","seal","artifact","link","history")]


def fails_as(writer, graph, field):
    writer.execute("BEGIN")
    try:
        attach(writer, graph)
    except sqlite3.IntegrityError as error:
        assert str(error) == f"UNIQUE constraint failed: {field}", error
    else:
        raise AssertionError(f"Expected SQLite to enforce {field}")
    finally:
        writer.execute("ROLLBACK")


def check():
    fixture = json.loads((ROOT/"synthetic-baseline.json").read_bytes())
    variants = json.loads((ROOT/"joined-variants.json").read_bytes())
    base = fixture["graph"]
    graph = {name:base | item["replace"] for name,item in variants.items()}
    complete = fixture["persistence"]["complete"]
    zero = fixture["persistence"]["zero"]
    key = base["lease"]["attempt"]
    prior_history = raw_blob(fixture["recovery"]["block"]["prior_record"])
    with tempfile.TemporaryDirectory(prefix="sg-b01a-r2-sqlite-") as tmp:
        path = Path(tmp) / "fixture.sqlite3"
        with closing(sqlite3.connect(path,isolation_level=None)) as writer, \
                closing(sqlite3.connect(path,isolation_level=None)) as reader:
            writer.executescript("""
              CREATE TABLE record(attempt TEXT PRIMARY KEY, data BLOB NOT NULL);
              CREATE TABLE seal(attempt TEXT PRIMARY KEY, data BLOB NOT NULL);
              CREATE TABLE receipt(id TEXT PRIMARY KEY, attempt TEXT, data BLOB);
              CREATE TABLE artifact(attempt TEXT, idx TEXT, data BLOB, PRIMARY KEY(attempt,idx));
              CREATE TABLE link(attempt TEXT, baseline TEXT, criterion TEXT, PRIMARY KEY(attempt,baseline,criterion));
              CREATE TABLE admission(attempt TEXT PRIMARY KEY);
              CREATE TABLE history(attempt TEXT PRIMARY KEY, data BLOB);
            """)
            writer.execute("INSERT INTO history VALUES (?,?)", ("prior",prior_history))
            writer.execute("BEGIN")
            attach(writer,base)
            assert projection(reader,key)==zero
            writer.execute("ROLLBACK")
            assert projection(reader,key)==zero
            assert pin(graph["changed-byte-retry"]["candidate"])!=pin(base["candidate"])
            writer.execute("BEGIN")
            attach(writer,base)
            assert projection(reader,key)==zero
            writer.execute("COMMIT")
            assert projection(reader,key)==complete

            fails_as(writer,graph["alternate-same-attempt"],"record.attempt")
            dg = graph["second-attempt-duplicate-receipt"]
            fails_as(writer,dg,"receipt.id")
            assert projection(reader,dg["lease"]["attempt"])==zero
            assert projection(reader,key)==complete

            writer.execute("BEGIN")
            attach(writer,graph["second-attempt-unique"])
            writer.execute("COMMIT")
            assert projection(reader,dg["lease"]["attempt"])==complete

        with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as db:
            assert projection(db,key)==complete
            candidate = db.execute("SELECT data FROM record WHERE attempt=?", (key,)).fetchone()[0]
            seal = db.execute("SELECT data FROM seal WHERE attempt=?", (key,)).fetchone()[0]
            artifacts = dict(db.execute("SELECT idx,data FROM artifact WHERE attempt=?", (key,)))
            receipts = dict(db.execute("SELECT id,data FROM receipt WHERE attempt=?", (key,)))
            links = db.execute("SELECT baseline,criterion FROM link WHERE attempt=?", (key,)).fetchall()
            assert candidate==serial(base["candidate"]) and seal==serial(base["seal"])
            assert artifacts=={i:raw_blob(blob) for i,blob in base["admitted_blobs"].items()}
            assert receipts=={r["id"]:serial(r) for r in base["receipts"].values()}
            assert links==[(r["baseline"], r["criterion"]) for r in base["links"]]
            assert db.execute("SELECT data FROM history WHERE attempt='prior'").fetchone()[0]==prior_history
            assert projection(db,key)==complete and db.total_changes==0
    print(f"SQLite {sqlite3.sqlite_version}: atomic projection, rollback, exact uniqueness constraints, "
          "unrelated attempt success, exact read-only reopen and stable history")


if __name__ == "__main__":
    check()
