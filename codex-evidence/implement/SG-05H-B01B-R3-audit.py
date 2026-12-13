"""Independently resolve and review the frozen R3 fixture overlay."""

import hashlib
import json
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing
from copy import deepcopy
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
IMPL = ROOT / "codex-evidence/implement"
CONTRACT = "8b6b0b32f3ada1d4e047c36c3a431e3000e2955432e8f26898b1d734ea522c5e"
R3_INVENTORY = "2175a4b2368e56e335d67841299e0aa6ce9d43016a356d59ac0c71e68faaf1dc"
R3_MANIFEST = "4e4dc57cc5b14bba1ec6eaa5882ee170786c12ea2b9d42845fb262bc96005c23"
KINDS = ("host", "guest", "absence", "inspection", "assertion")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def serial(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")


def pin(value):
    return digest(serial(value))


def distinct_keys(pairs):
    result = dict(pairs)
    assert len(result) == len(pairs)
    return result


def load(path):
    return json.loads(path.read_bytes(), object_pairs_hook=distinct_keys)


def packet(path):
    members = {}
    for line in (path / "SHA256SUMS").read_bytes().decode("ascii").splitlines():
        expected, name = line.split("  ")
        assert Path(name).name == name and name not in members
        raw = (path / name).read_bytes()
        assert digest(raw) == expected and b"\r" not in raw and raw.endswith(b"\n")
        members[name] = expected
    assert set(members) | {"SHA256SUMS"} == {f.name for f in path.iterdir()}
    manifest = load(path / "MANIFEST.json")
    assert {k: v for k, v in members.items() if k != "MANIFEST.json"} == manifest["files"]
    return manifest


def verify_pins():
    primary = IMPL / "SG-05H-B01A-R3"
    assert digest((primary / "SHA256SUMS").read_bytes()) == R3_INVENTORY
    assert digest((primary / "MANIFEST.json").read_bytes()) == R3_MANIFEST
    assert digest((ROOT / "docs/adr/SG-P06-R04G-runner-contract.md").read_bytes()) == CONTRACT
    r3 = packet(primary)
    parent = packet(IMPL / "SG-05H-B01A-R2")
    assert r3["scope"] == parent["scope"]
    for row in r3["parent_pins"] + parent["effective_attachments"]:
        raw = (ROOT / row["path"]).read_bytes()
        if "encoding" in row:
            git_object = f'{r3["baseline"]["git_commit"]}:{row["path"]}'
            blob = subprocess.check_output(["git", "cat-file", "blob", git_object], cwd=ROOT)
            assert raw.replace(b"\r\n", b"\n") == blob
            raw = blob
        assert digest(raw) == row["sha256"], row["path"]
    original, r1 = (packet(IMPL / f"SG-05H-B01A{suffix}") for suffix in ("", "-R1"))
    assert original["counts"]["positive"] == r3["counts"]["codec_positive"] == 27
    assert original["counts"]["denial"] == r3["counts"]["codec_denial"] == 200
    assert len(r1["parent"]["superseded_denial_ids"]) == 2
    print("Owner pins, five direct R3 parent pins, 16 transitive attachments and all four inventories verified")
    return primary, parent


def fold_receipts(graph):
    receipts, facts = graph["receipts"], graph["facts"]
    table = {}
    for kind in KINDS:
        if kind == "assertion":
            facts[kind]["depends_on"] = list(table.values())
        receipts[kind]["facts"] = pin(facts[kind])
        table[kind] = pin(receipts[kind])
    graph["candidate"]["receipts"] = table
    graph["seal"]["candidate"] = pin(graph["candidate"])


def apply_custody(graph, fresh, shared):
    lease = graph["lease"]
    p = graph["producer"]
    storage = fresh["storage_reservation"]
    reservation = pin(storage)
    op = p["intents"][0]
    attached = [item["object"] for item in fresh["storage_objects"]]
    resources = [
        dict(object=identity, lineage=identity, domain=lease["domain"], lease=lease["id"],
             locator=f'{storage["locator"]}/{item["kind"]}', **{"class": op["class"]})
        for identity, item in zip(attached, fresh["storage_objects"], strict=True)
    ]
    op.update(op=fresh["allocation_op"], producerEpoch=fresh["producer_epoch"], reservation=reservation,
              state="accounted", resources=resources)
    p["seal"] |= {"producerEpoch": op["producerEpoch"], "fencingGeneration": fresh["fence_generation"],
                  "operations": [deepcopy(op)]}
    p["absence"]["producerSealDigest"] = pin(p["seal"])
    graph["intent"] |= {"producerEpoch": op["producerEpoch"], "fencingGeneration": fresh["fence_generation"],
                        "allocationOp": op["op"], "reservation": reservation, "namespace": storage["namespace"]}
    observed_inventory = shared["profile"]["inventory"] | {"lease_epoch": lease["epoch"]}
    media = deepcopy(shared["media"])
    for node, identity in zip(("boot", "scratch"), attached, strict=True):
        media["effective"][node]["id"] = identity
    correlation = {"attempt": lease["attempt"], "boot": lease["domain"]["boot"], "guestBoot": fresh["guest_boot"],
                   "scope": fresh["workload_scope"], "through": graph["time"]["terminalReceived"]}
    p.update(planned_epoch=op["producerEpoch"], fence_generation=fresh["fence_generation"], reservation=storage,
             operation_ticks=fresh["operation_ticks"], effective_inventory=observed_inventory,
             effective_media=media, terminal_correlation_attachment=correlation)
    observed = graph["terminal"]["observations"]
    for row in observed:
        row.update(guestBoot=fresh["guest_boot"], scope=fresh["workload_scope"], correlation=pin(correlation))
    graph["facts"]["absence"] = deepcopy(p["absence"])
    graph["facts"]["guest"].update(guest_boot=fresh["guest_boot"], transport=fresh["transport"], terminal=deepcopy(observed[-1]))
    graph["facts"]["host"].update(intent=pin(graph["intent"]), transport=fresh["transport"],
                                  effective_inventory=pin(observed_inventory), effective_media=pin(media))
    for frame in graph["frames_to_ready"]:
        raw = bytes.fromhex(frame["hex"])
        assert digest(raw) == frame["sha256"] and len(raw) == frame["length"]
        replacement = raw[:32] + bytes.fromhex(fresh["channel_nonce_hex"]) + raw[64:]
        frame.update(hex=replacement.hex(), sha256=digest(replacement))


def resolve(primary, parent):
    r2 = IMPL / "SG-05H-B01A-R2"
    data = load(r2 / "synthetic-baseline.json")
    overlay = load(primary / "overlay.json")
    bindings = load(primary / "bindings.json")
    inherited = {"base": data["graph"]}
    for name, record in load(r2 / "joined-variants.json").items():
        inherited[name] = inherited["base"] | record["replace"]
        assert pin(inherited[name]) == record["sha256"]
    assert pin(inherited["base"]) == data["graph_sha256"]
    old_base = inherited["base"]
    old_end = int(old_base["receipts"]["host"]["observedThrough"])
    old_clock = old_base["facts"]["host"]["clock"]
    assert old_end < int(old_clock["staged"]) < int(old_clock["durable"])
    old_op = old_base["producer"]["intents"][0]
    graphs = deepcopy(inherited)
    allowed_host = set("intent paused unpause hello ready start_intent sync_before_write sync_ack_validated "
                       "start_send host_write_shutdown guest_accept first_execution terminalLo terminalHi "
                       "terminalReceived terminal_fence drainLatest producer_sealed absence_complete".split())
    assert allowed_host == set(overlay["host_observed_clock_fields"])
    fresh = overlay["fresh_attempt"]
    fresh_names = {fresh["success_graph"], fresh["denial_graph"]}
    for name in fresh_names:
        previous = inherited[name]["producer"]["intents"][0]
        assert previous["producerEpoch"] == old_op["producerEpoch"] == "12"
        assert previous["op"] == old_op["op"]
    for name, graph in graphs.items():
        graph["facts"]["host"]["clock"] = {k: graph["time"][k] for k in allowed_host}
        graph["facts"]["host"]["sync_ack_guest_boottime"] = graph["time"]["guest_validated_sync"]
        if name in fresh_names:
            apply_custody(graph, fresh, data["shared"])
        fold_receipts(graph)
        if name not in fresh_names:
            assert {k for k in graph if graph[k] != inherited[name][k]} == {"facts", "receipts", "candidate", "seal"}
            old_facts = inherited[name]["facts"]
            assert all(graph["facts"][k] == old_facts[k] for k in ("guest", "absence", "inspection"))
    assert len(graphs) == 30 and {name: pin(g) for name, g in graphs.items()} == bindings["graph_sha256"]
    assert pin(data["recovery"]) == data["recovery_sha256"]
    rows = {}
    for filename in parent["supplemental_case_files"]:
        for prior in load(r2 / filename):
            row = deepcopy(prior)
            f, expected = row["fixture"], row["expected"]
            assert pin(f) == prior["fixture_sha256"] and pin(expected) == prior["expected_sha256"]
            name = f["graph"]
            assert f["graph_sha256"] == pin(inherited[name])
            graph, base, controls = graphs[name], graphs["base"], f["controls"]
            f["graph_sha256"] = pin(graph)
            for field, value in (
                ("original_graph_sha256", base), ("offered_graph_sha256", graph),
                ("matched_success_companion_sha256", graphs[fresh["success_graph"]]),
                ("original_volatile_stage_candidate_sha256", base["candidate"]),
            ):
                if field in controls:
                    controls[field] = pin(value)
            if "offered_seal_at_boundary" in controls:
                seal = controls["offered_seal_at_boundary"]
                seal["candidate"] = pin(graph["candidate"])
                assert seal == graph["seal"] | {k: seal[k] for k in ("eventLo", "eventHi")}
            for field, value in (
                ("stored_candidate_sha256", graph["candidate"]), ("stored_seal_sha256", graph["seal"]),
                ("original_candidate_sha256", base["candidate"]),
            ):
                if field in expected:
                    expected[field] = pin(value)
            key = prior["case_id"]
            assert key not in rows and [pin(f), pin(expected)] == bindings["case_sha256"][key]
            rows[key] = row
    assert len(rows) == overlay["parent_cases"] == 185 and rows.keys() == bindings["case_sha256"].keys()
    print("Independently resolved 30 graph pins and 185 case pairs; verified preserved R2 failure observations")
    return data, overlay, inherited, graphs, rows


def verify_chronology(overlay, inherited, graphs, rows):
    assert overlay["staged_receipt_tie_order"] == ["inspection_complete", "assertion_complete", "stage"]
    for name, g in graphs.items():
        old = inherited[name]
        assert all(g[k] == old[k] for k in ("time", "authority", "authority_actions", "scope",
                                            "bind", "capture_blobs", "admitted_blobs", "proof", "links"))
        ticks = {k: int(v) for k, v in g["time"].items()}
        lo, hi = (int(g["receipts"]["host"][k]) for k in ("observedFrom", "observedThrough"))
        host = g["facts"]["host"]
        assert int(host["sync_ack_guest_boottime"]) == ticks["guest_validated_sync"]
        assert ticks["sync_before_write"] < ticks["sync_ack_validated"] < ticks["start_send"]
        schedules = [ticks["staged"], int(g["seal"]["eventLo"])]
        assert hi == ticks["absence_complete"] < schedules[0] < schedules[1]
        if name == "wrong-observed-order":
            assert lo > hi
        else:
            assert lo == ticks["intent"] and lo <= min(map(int, host["clock"].values()))
            assert max(map(int, host["clock"].values())) == hi
        assertion = g["receipts"]["assertion"]
        assert int(assertion["observedThrough"]) <= schedules[0]
        assert all(int(g["receipts"][k]["observedThrough"]) <= int(assertion["observedFrom"]) for k in KINDS[:-1])
        assert set(host["clock"]).isdisjoint(("staged", "durable"))

    base = graphs["base"]
    winning, losing = (rows["B01AR2-DB-APPROVER-ROLE-" + key] for key in ("COMMIT-FIRST", "LOSS-FIRST"))
    for row, allow in ((winning, True), (losing, False)):
        f = row["fixture"]
        seal = f["controls"]["offered_seal_at_boundary"]
        events = {k: int(v) for k, v in f["steps"] if v.isdigit()}
        assert int(base["receipts"]["host"]["observedThrough"]) < events["stage"] < events["commit"]
        assert events["commit"] == int(seal["eventLo"]) == int(seal["eventHi"])
        assert (events["commit"] < events["effective_loss"]) == allow
        assert seal["candidate"] == pin(base["candidate"])
        assert seal["grant"] == pin(base["authority"]["grant"])
        assert seal["lease"] == base["lease"] and seal["policy"] == base["scope"]["policy"]
        assert bool(sum(row["expected"]["projection_after"])) == allow
    assert int(base["receipts"]["host"]["observedThrough"]) == 113_000_000_000
    print("Receipt observation ends at 113 s; commit-first at 115999999999 ns; loss-first withholds every projection")
    return winning["fixture"]["controls"]["offered_seal_at_boundary"]


def fresh_prerequisites(base, g, overlay):
    fresh = overlay["fresh_attempt"]
    lease, p = g["lease"], g["producer"]
    t = {key: int(v) for key, v in g["time"].items()}
    a, i, seal = g["authority"], g["intent"], p["seal"]
    op, = seal["operations"]
    absence = p["absence"]
    assert int(base["seal"]["eventHi"]) < int(fresh["first_lease_release_at"]) < t["pair_open"]
    assert int(base["lease"]["epoch"]) < int(lease["epoch"]) and all(lease[k] != base["lease"][k] for k in ("attempt", "id", "grant"))
    assert a["pair"]["id"] != base["authority"]["pair"]["id"] and a["pair"]["id"] == a["grant"]["pair"]
    assert a["pair"]["scope"] == a["grant"]["scope"] == g["scope"]
    assert a["pair"]["domain"] == a["grant"]["domain"] == lease["domain"]
    assert int(g["proof"]["window_start"]) <= t["pair_open"] < t["grant_issue"] < t["intent"]
    assert t["grant_issue"] < int(a["pair"]["expiresAt"])
    assert int(a["grant"]["useUntil"]) == int(g["proof"]["window_end_exclusive"])
    assert i["grant_sha256"] == pin(a["grant"]) == g["seal"]["grant"] and a["grant"]["id"] == lease["grant"]
    approver, operator = a["grant"]["approver"], a["grant"]["operator"]
    for role, actor in (("approver", approver), ("operator", operator["actor"])):
        session = a["sessions"][actor["session"]]
        permission = a["permissions"][role]
        assert session["owner"] == actor["principal"] == permission["principal"]
        assert permission["scope"] == g["scope"] and session["domain"] == lease["domain"]
        assert t["durable"] < min(int(session["expiry"]), int(permission["expiresAt"]))
        assert not session["revoked"] and not permission["revoked"]
    mapping = a["map"]
    assert operator["uid"] == mapping["uid"] == a["attested_peer_uid"]
    assert operator["mapEpoch"] == mapping["epoch"] and operator["actor"]["principal"] == mapping["principal"]
    assert not mapping["revoked"] and t["durable"] < int(mapping["exclusive_expiry"])
    assert t["guest_accept"] < int(a["grant"]["launchUntil"])
    assert t["durable"] < min(t["attemptDeadline"], int(a["grant"]["useUntil"]))

    assert i["lease"] == op["lease"] == seal["lease"] == absence["lease"] == g["seal"]["lease"] == lease
    assert absence["attempt"] == lease["attempt"] and absence["currentDomain"] == lease["domain"]
    assert i["producerEpoch"] == op["producerEpoch"] == seal["producerEpoch"] == p["planned_epoch"] == "13"
    assert base["producer"]["planned_epoch"] == "12" and i["fencingGeneration"] == seal["fencingGeneration"] == "15"
    assert op == p["intents"][0] and op["op"] == i["allocationOp"] != base["producer"]["intents"][0]["op"]
    assert op["reservation"] == i["reservation"] == pin(p["reservation"])
    assert i["namespace"] == p["reservation"]["namespace"] and lease["attempt"] in i["namespace"]
    assert op["state"] == "accounted" and seal["all_create_expose_channels_closed"]
    inventory, media = p["effective_inventory"], p["effective_media"]
    assert inventory["lease_epoch"] == lease["epoch"] and inventory["manager_containment"] == "before_allocation"
    assert inventory["worker_placement"] == "within_reserved_scope_at_birth"
    assert g["facts"]["host"]["effective_inventory"] == pin(inventory)
    assert g["facts"]["host"]["effective_media"] == pin(media)
    for node, resource in zip(("boot", "scratch"), op["resources"], strict=True):
        assert media["effective"][node]["id"] == resource["object"] == resource["lineage"]
        assert resource["lease"] == lease["id"] and resource["domain"] == lease["domain"]
        assert resource["locator"].startswith(p["reservation"]["locator"] + "/")
    assert media["effective"]["boot"]["id"] != media["effective"]["scratch"]["id"]
    assert absence["producerSealDigest"] == pin(seal) and not any(absence["remaining"].values())
    assert seal["lost"] == absence["lost"] == "0"
    times = {k: int(v) for k, v in p["operation_ticks"].items()}
    assert t["intent"] == int(i["durable_at"]) == times["intent"]
    assert times["intent"] < times["pending"] < times["invoke"] < times["accounted"] < t["paused"]
    assert t["guest_accept"] < t["first_execution"] < t["drainLatest"] < t["drainCutoff"]
    assert times["fence"] == t["drainLatest"] < times["channels_quiescent"]
    assert times["channels_quiescent"] <= times["final_counters"] <= times["sealed"] <= times["released"]
    assert times["sealed"] == t["producer_sealed"] and times["released"] < int(absence["start"])
    assert int(absence["start"]) < t["absence_complete"] == int(absence["finish"]) < t["teardownCutoff"]
    assert t["absence_complete"] < t["staged"] < t["durable"] == int(g["seal"]["eventLo"])
    assert g["facts"]["guest"]["transport"] == g["facts"]["host"]["transport"] != base["facts"]["guest"]["transport"]
    correlation = p["terminal_correlation_attachment"]
    assert int(correlation["through"]) == t["terminalReceived"]
    assert all(event["correlation"] == pin(correlation) and event["attempt"] == lease["attempt"]
               and event["guestBoot"] == correlation["guestBoot"] == g["facts"]["guest"]["guest_boot"]
               and event["scope"] == correlation["scope"] for event in g["terminal"]["observations"])
    old_nonce = bytes.fromhex(base["frames_to_ready"][0]["hex"])[32:64]
    assert all(bytes.fromhex(f["hex"])[32:64] == bytes.fromhex(fresh["channel_nonce_hex"]) != old_nonce
               for f in g["frames_to_ready"])


def verify_uniqueness_input(data, overlay, inherited, graphs, rows):
    fresh = overlay["fresh_attempt"]
    base, good, bad = (graphs[name] for name in ("base", fresh["success_graph"], fresh["denial_graph"]))
    for name, graph in ((fresh["success_graph"], good), (fresh["denial_graph"], bad)):
        fresh_prerequisites(base, graph, overlay)
        for upstream, effective in zip(inherited[name]["frames_to_ready"], graph["frames_to_ready"], strict=True):
            a, b = (bytes.fromhex(frame["hex"]) for frame in (upstream, effective))
            assert a[:32] + a[64:] == b[:32] + b[64:] and digest(b) == effective["sha256"]
    for graph in (base, good, bad):
        for kind, r in graph["receipts"].items():
            assert r["scope"] == graph["scope"] and r["lease"] == graph["lease"]
            assert r["attempt"] == graph["lease"]["attempt"] and r["lost"] == "0"
            assert r["facts"] == pin(graph["facts"][kind])
            assert graph["candidate"]["receipts"][kind] == pin(r)
            assert all(r[key] == expected for key, expected in data["shared"]["profile"]["observer_methods"][kind].items())
        assert graph["seal"]["candidate"] == pin(graph["candidate"])
    assert good["receipts"]["host"]["id"] != base["receipts"]["host"]["id"] == bad["receipts"]["host"]["id"]
    normal = deepcopy(bad)
    normal["receipts"]["host"]["id"] = good["receipts"]["host"]["id"]
    fold_receipts(normal)
    assert normal == good
    case = rows["B01AR2-DB-DUPLICATE-RECEIPT"]
    controls = case["fixture"]["controls"]
    steps = dict(case["fixture"]["steps"])
    assert controls["matched_success_companion_sha256"] == pin(good)
    assert steps["reserve_after_release_and_use_fresh_grant"] == good["intent"]["durable_at"]
    assert steps["attempt_projection_after_graph_validation"] == good["seal"]["eventHi"]
    assert case["expected"]["new_attempt_projection"] == [0] * 6
    print("Fresh custody meets upstream modeled checks; the repeated host receipt ID is the sole input difference")
    return base, good, bad


def project(writer, graph):
    key = graph["lease"]["attempt"]
    writer.execute("INSERT INTO record VALUES (?,?)", (key, serial(graph["candidate"])))
    writer.execute("INSERT INTO seal VALUES (?,?)", (key, serial(graph["seal"])))
    for kind, row in graph["receipts"].items():
        writer.execute("INSERT INTO receipt VALUES (?,?,?,?)", (row["id"], key, serial(row), serial(graph["facts"][kind])))
    for index, row in graph["admitted_blobs"].items():
        blob = bytes.fromhex(row["hex"])
        assert sha_stream(blob, row)
        writer.execute("INSERT INTO artifact VALUES (?,?,?)", (key, index, blob))
    for row in graph["links"]:
        writer.execute("INSERT INTO link VALUES (?,?)", (key, serial(row)))
    writer.execute("INSERT INTO admission VALUES (?)", (key,))
    writer.execute("INSERT INTO history VALUES (?,?)", (key, b"proof_only"))


def sha_stream(blob, row):
    return digest(blob) == row["sha256"] and len(blob) == row["length"]


def observe(db, key):
    return tuple(db.execute(f"SELECT * FROM {table} WHERE attempt=? ORDER BY 1, 2" if table != "admission"
                            else "SELECT * FROM admission WHERE attempt=?", (key,)).fetchall()
                 for table in ("admission", "record", "seal", "artifact", "link", "history", "receipt"))


def sqlite_probe(data, base, good, bad, winning, losing):
    schema = """
        CREATE TABLE record(attempt TEXT PRIMARY KEY, bytes BLOB);
        CREATE TABLE seal(attempt TEXT PRIMARY KEY, bytes BLOB);
        CREATE TABLE receipt(id TEXT PRIMARY KEY, attempt TEXT, envelope BLOB, facts BLOB);
        CREATE TABLE artifact(attempt TEXT, idx TEXT, bytes BLOB, PRIMARY KEY(attempt, idx));
        CREATE TABLE link(attempt TEXT PRIMARY KEY, bytes BLOB);
        CREATE TABLE admission(attempt TEXT PRIMARY KEY);
        CREATE TABLE history(attempt TEXT PRIMARY KEY, bytes BLOB);
    """
    first, next_attempt = (g["lease"]["attempt"] for g in (base, good))
    prior = bytes.fromhex(data["recovery"]["block"]["prior_record"]["hex"])
    with tempfile.TemporaryDirectory(prefix="sg-b01br3-") as tmp:
        for name, original in (("authority-order", base | {"seal": winning}), ("unique-receipt", base)):
            path = Path(tmp) / (name + ".sqlite")
            with closing(sqlite3.connect(path, isolation_level=None)) as db, closing(sqlite3.connect(path)) as reader:
                db.executescript(schema)
                db.execute("INSERT INTO history VALUES ('prior',?)", (prior,))
                if name == "authority-order":
                    loss, commit = (int(dict(losing["fixture"]["steps"])[k]) for k in ("effective_loss", "commit"))
                    assert loss < commit and not any(observe(reader, first))
                db.execute("BEGIN")
                project(db, original)
                assert not any(observe(reader, first))
                db.execute("COMMIT")
                existing = observe(reader, first)
                assert list(map(len, existing)) == [1, 1, 1, 3, 1, 1, 5]
                if name == "unique-receipt":
                    db.execute("BEGIN")
                    try:
                        project(db, bad)
                    except sqlite3.IntegrityError as exc:
                        assert exc.sqlite_errorname == "SQLITE_CONSTRAINT_PRIMARYKEY"
                        assert str(exc) == "UNIQUE constraint failed: receipt.id"
                        assert observe(db, next_attempt)[1]
                    else:
                        raise AssertionError("The repeated receipt ID reached commit")
                    finally:
                        db.execute("ROLLBACK")
                    assert not any(observe(db, next_attempt)) and observe(reader, first) == existing
                    db.execute("BEGIN")
                    project(db, good)
                    assert not any(observe(reader, next_attempt))
                    db.execute("COMMIT")
                    complete = observe(reader, next_attempt)
                    assert list(map(len, complete)) == [1, 1, 1, 3, 1, 1, 5]
            with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as reopened:
                assert observe(reopened, first) == existing
                saved_seal = existing[2][0][1]
                assert saved_seal == serial(original["seal"])
                assert existing[1][0][1] == serial(original["candidate"])
                assert reopened.execute("SELECT bytes FROM history WHERE attempt='prior'").fetchone() == (prior,)
                if name == "unique-receipt":
                    assert observe(reopened, next_attempt) == complete
    print(f"Independent SQLite {sqlite3.sqlite_version}: exact seal on reopen, receipt.id denial, zero new projection, matched success")


if __name__ == "__main__":
    assert __debug__
    starts, manifest = verify_pins()
    data, overlay, inherited, graphs, rows = resolve(starts, manifest)
    winning = verify_chronology(overlay, inherited, graphs, rows)
    base, good, bad = verify_uniqueness_input(data, overlay, inherited, graphs, rows)
    sqlite_probe(data, base, good, bad, winning, rows["B01AR2-DB-APPROVER-ROLE-LOSS-FIRST"])
