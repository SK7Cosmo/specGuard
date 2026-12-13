"""Resolve and check the two fixture-only changes over the pinned R2 inputs."""

import hashlib
import json
import re
import runpy
import sqlite3
import sys
import tempfile
from contextlib import closing
from copy import deepcopy
from pathlib import Path


DIR = Path(__file__).resolve().parent
IMPL = Path("codex-evidence/implement")
R2 = IMPL / "SG-05H-B01A-R2"
KINDS = ("host", "guest", "absence", "inspection", "assertion")


def sha(value):
    return hashlib.sha256(value).hexdigest()


def wire(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode("ascii")


def pin(value):
    return sha(wire(value))


def unique(pairs):
    value = dict(pairs)
    assert len(pairs) == len(value), "Duplicate JSON key"
    return value


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def inventory():
    raw = (DIR / "SHA256SUMS").read_bytes()
    assert b"\r" not in raw and raw.endswith(b"\n")
    members = {}
    for line in raw.decode("ascii").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9_.-]+)", line)
        assert match, "Malformed raw inventory"
        digest, name = match.groups()
        assert name not in {".", "..", "SHA256SUMS"} and name not in members
        payload = (DIR / name).read_bytes()
        payload.decode("utf-8")
        assert payload.endswith(b"\n") and b"\r" not in payload and not payload.startswith(b"\xef\xbb\xbf")
        assert sha(payload) == digest, f"Changed raw member: {name}"
        members[name] = digest
    assert set(members) | {"SHA256SUMS"} == {p.name for p in DIR.iterdir()}
    manifest = read(DIR / "MANIFEST.json")
    assert members == manifest["files"] | {"MANIFEST.json": members["MANIFEST.json"]}
    return manifest, sha(raw), members["MANIFEST.json"]


def verify_ancestry(root, manifest):
    for ref in manifest["parent_pins"]:
        data = (root / ref["path"]).read_bytes()
        assert sha(data) == ref["sha256"], f"Changed parent: {ref['path']}"
    parent = read(root / R2 / "MANIFEST.json")
    # Check the exact R2 verifier bytes before importing the evidence-only helpers.
    source = root / R2 / "verify_packet.py"
    assert sha(source.read_bytes()) == parent["files"]["verify_packet.py"]
    inherited = runpy.run_path(str(source))
    verified, _ = inherited["verify_inventory"](root)
    assert verified == parent
    return inherited, parent


def update_fresh_attempt(g, fresh, shared, raw_blob):
    """Apply the same fresh lifecycle to both alternatives before receipt IDs are compared."""
    t, lease = g["time"], g["lease"]
    storage = fresh["storage_reservation"]
    namespace = storage["namespace"]
    reservation = pin(storage)
    producer = g["producer"]
    op, = producer["intents"]
    # These are the settled historical identities. The fresh trace separately pins
    # the durable intent, invocation, quiescence and removal of the two objects.
    resources = [{
        "class": op["class"], "object": item["object"], "lineage": item["object"], "domain": lease["domain"],
        "lease": lease["id"], "locator": storage["locator"] + "/" + item["kind"],
    } for item in fresh["storage_objects"]]
    op.update(op=fresh["allocation_op"], producerEpoch=fresh["producer_epoch"],
              reservation=reservation, state="accounted", resources=resources)
    producer.update(planned_epoch=fresh["producer_epoch"], fence_generation=fresh["fence_generation"],
                    reservation=storage, operation_ticks=fresh["operation_ticks"])
    producer["seal"].update(producerEpoch=fresh["producer_epoch"], fencingGeneration=fresh["fence_generation"],
                            operations=deepcopy(producer["intents"]))
    producer["absence"]["producerSealDigest"] = pin(producer["seal"])
    g["intent"].update(producerEpoch=fresh["producer_epoch"], fencingGeneration=fresh["fence_generation"],
                       allocationOp=fresh["allocation_op"], reservation=reservation, namespace=namespace)
    host, guest = (g["facts"][k] for k in ("host", "guest"))
    effective_media = deepcopy(shared["media"])
    for k, resource in zip(("boot", "scratch"), resources, strict=True):
        effective_media["effective"][k]["id"] = resource["object"]
    effective_inventory = shared["profile"]["inventory"] | {"lease_epoch": lease["epoch"]}
    producer["effective_inventory"] = effective_inventory
    producer["effective_media"] = effective_media
    host.update(intent=pin(g["intent"]), transport=fresh["transport"],
                effective_inventory=pin(effective_inventory), effective_media=pin(effective_media))
    guest.update(guest_boot=fresh["guest_boot"], transport=fresh["transport"])
    correlator = {"attempt": lease["attempt"], "boot": lease["domain"]["boot"], "guestBoot": fresh["guest_boot"],
                  "scope": fresh["workload_scope"], "through": t["terminalReceived"]}
    producer["terminal_correlation_attachment"] = correlator
    for observation in g["terminal"]["observations"]:
        observation.update(guestBoot=fresh["guest_boot"], scope=fresh["workload_scope"], correlation=pin(correlator))
    guest["terminal"] = deepcopy(g["terminal"]["observations"][-1])
    g["facts"]["absence"] = deepcopy(producer["absence"])

    nonce = bytes.fromhex(fresh["channel_nonce_hex"])
    frames = []
    for original in g["frames_to_ready"]:
        raw = raw_blob(original)
        data = raw[:32] + nonce + raw[64:]
        frames.append({"hex": data.hex(), "length": len(data), "sha256": sha(data)})
    g["frames_to_ready"] = frames


def rebind(g):
    receipts, facts = g["receipts"], g["facts"]
    for kind in KINDS:
        if kind == "assertion":
            facts[kind]["depends_on"] = [pin(receipts[k]) for k in KINDS[:-1]]
        receipts[kind]["facts"] = pin(facts[kind])
    g["candidate"]["receipts"] = {k: pin(receipts[k]) for k in KINDS}
    g["seal"]["candidate"] = pin(g["candidate"])
    return g


def apply_graphs(prior, spec, shared, raw_blob):
    fresh = spec["fresh_attempt"]
    data = {}
    for name, frozen in prior.items():
        g = deepcopy(frozen)
        t = g["time"]
        host = g["facts"]["host"]
        host["clock"] = {key: t[key] for key in spec["host_observed_clock_fields"]}
        host["sync_ack_guest_boottime"] = t["guest_validated_sync"]
        if name in (fresh["success_graph"], fresh["denial_graph"]):
            update_fresh_attempt(g, fresh, shared, raw_blob)
        data[name] = rebind(g)
    return data


def apply_case(row, graphs, fresh, base):
    """Rebind the existing case and leave its scenario, event order and expectation intact."""
    value = deepcopy(row)
    f, expected = value["fixture"], value["expected"]
    g = graphs[f["graph"]]
    f["graph_sha256"] = pin(g)
    controls = f["controls"]
    for key, obj in {
        "original_graph_sha256": base,
        "offered_graph_sha256": g,
        "matched_success_companion_sha256": graphs[fresh["success_graph"]],
        "original_volatile_stage_candidate_sha256": base["candidate"],
    }.items():
        if key in controls:
            controls[key] = pin(obj)
    if "offered_seal_at_boundary" in controls:
        controls["offered_seal_at_boundary"]["candidate"] = pin(g["candidate"])
    for key, obj in {
        "stored_candidate_sha256": g["candidate"],
        "stored_seal_sha256": g["seal"],
        "original_candidate_sha256": base["candidate"],
    }.items():
        if key in expected:
            expected[key] = pin(obj)
    value["fixture_sha256"] = pin(f)
    value["expected_sha256"] = pin(expected)
    return value


def resolved(root, parent, spec, raw_blob):
    summary = read(root / R2 / "synthetic-baseline.json")
    variants = read(root / R2 / "joined-variants.json")
    base = summary["graph"]
    prior = {"base": base} | {n: base | item["replace"] for n, item in variants.items()}
    assert pin(base) == summary["graph_sha256"]
    assert all(pin(prior[name]) == ref["sha256"] for name, ref in variants.items())
    graphs = apply_graphs(prior, spec, summary["shared"], raw_blob)
    rows = [r for filename in parent["supplemental_case_files"] for r in read(root / R2 / filename)]
    assert len(rows) == spec["parent_cases"]
    assert len(rows) == len({r["case_id"] for r in rows})
    assert all(pin(r["fixture"]) == r["fixture_sha256"] and pin(r["expected"]) == r["expected_sha256"]
               and pin(prior[r["fixture"]["graph"]]) == r["fixture"]["graph_sha256"] for r in rows)
    cases = {r["case_id"].removeprefix("B01AR2-"): apply_case(r, graphs, spec["fresh_attempt"], graphs["base"])
             for r in rows}
    return summary, prior, graphs, rows, cases


def binding_map(graphs, cases):
    return {
        "graph_sha256": {name: pin(g) for name, g in graphs.items()},
        "case_sha256": {r["case_id"]: [r["fixture_sha256"], r["expected_sha256"]] for r in cases.values()},
    }


def check_chronology(g, spec, *, reversed_host=False):
    t = {k: int(v) for k, v in g["time"].items()}
    host, guest = (g["facts"][k] for k in ("host", "guest"))
    clock = host["clock"]
    assert "staged" not in clock and "durable" not in clock, "Admission events embedded in host receipt"
    assert set(clock) == set(spec["host_observed_clock_fields"])
    assert all(int(v) == t[k] for k, v in clock.items())
    assert int(host["sync_ack_guest_boottime"]) == t["guest_validated_sync"]
    receipts = g["receipts"]
    lo, hi = {k: int(v["observedFrom"]) for k, v in receipts.items()}, {
        k: int(v["observedThrough"]) for k, v in receipts.items()
    }
    if reversed_host:
        assert lo["host"] > hi["host"] == t["absence_complete"], "Lost the intended interval-order denial"
    else:
        assert (lo["host"], hi["host"]) == (t["intent"], t["absence_complete"])
        assert all(lo["host"] <= int(stamp) <= hi["host"] for stamp in clock.values())
    assert spec["staged_receipt_tie_order"] == ["inspection_complete", "assertion_complete", "stage"]
    for k in KINDS:
        if k == "host" and reversed_host:
            continue
        assert lo[k] <= hi[k] <= t["staged"] < int(g["seal"]["eventLo"]) <= int(g["seal"]["eventHi"])
    assert (lo["guest"], hi["guest"]) == (t["guest_accept"], t["drainLatest"])
    assert int(guest["start"]) == lo["guest"] < int(guest["first_execution"]) == t["first_execution"]
    populate, terminal = g["terminal"]["observations"]
    assert guest["terminal"] == terminal
    for event in (populate, terminal):
        assert event["hostBoot"] == g["lease"]["domain"]["boot"]
        assert event["guestBoot"] == guest["guest_boot"] and event["attempt"] == g["lease"]["attempt"]
        assert lo["guest"] <= int(event["eventLo"]) <= int(event["eventHi"]) <= int(event["receivedAt"]) <= hi["guest"]
    assert int(populate["receivedAt"]) < int(terminal["eventLo"])
    if "writers" in guest:
        assert guest["writers"] == "closed"
    absence = g["facts"]["absence"]
    assert (int(absence["start"]), int(absence["finish"])) == (lo["absence"], hi["absence"])
    assert t["drainLatest"] < t["producer_sealed"] < lo["absence"] <= hi["absence"] == hi["host"]
    assert lo["inspection"] == t["drainLatest"] <= hi["inspection"] <= lo["assertion"] <= hi["assertion"] <= t["staged"]
    assert all(hi[k] <= lo["assertion"] for k in KINDS[:-1])


def check_fresh(base, g, fresh, inherited):
    lease, prior = g["lease"], base["lease"]
    p = g["producer"]
    op, = p["intents"]
    seal, a = p["seal"], p["absence"]
    intent = g["intent"]
    assert lease["domain"] == prior["domain"]
    assert all(lease[key] != prior[key] for key in ("id", "attempt", "epoch", "grant"))
    assert int(lease["epoch"]) > int(prior["epoch"])
    assert g["authority"]["pair"]["id"] != base["authority"]["pair"]["id"]
    assert str(int(base["seal"]["eventHi"]) + 1) == fresh["first_lease_release_at"]
    assert int(base["producer"]["absence"]["finish"]) < int(base["seal"]["eventLo"])
    assert int(base["seal"]["eventHi"]) < int(fresh["first_lease_release_at"]) < int(g["time"]["pair_open"])
    for key, old, new in (
        ("producer epoch", base["producer"]["planned_epoch"], p["planned_epoch"]),
        ("allocation operation ID", base["producer"]["intents"][0]["op"], op["op"]),
        ("reservation", base["producer"]["intents"][0]["reservation"], op["reservation"]),
        ("guest boot", base["facts"]["guest"]["guest_boot"], g["facts"]["guest"]["guest_boot"]),
        ("transport", base["facts"]["guest"]["transport"], g["facts"]["guest"]["transport"]),
        ("workload scope", base["terminal"]["observations"][0]["scope"], g["terminal"]["observations"][0]["scope"]),
    ):
        assert old != new, f"Fresh attempt reused {key}"
    assert intent["producerEpoch"] == p["planned_epoch"] == op["producerEpoch"] == seal["producerEpoch"] == fresh["producer_epoch"]
    assert intent["fencingGeneration"] == p["fence_generation"] == seal["fencingGeneration"] == fresh["fence_generation"]
    assert int(p["fence_generation"]) > int(base["producer"]["fence_generation"])
    assert intent["allocationOp"] == op["op"] == fresh["allocation_op"]
    assert intent["reservation"] == op["reservation"] == pin(p["reservation"])
    assert intent["namespace"] == p["reservation"]["namespace"] and lease["attempt"] in intent["namespace"]
    assert intent["lease"] == op["lease"] == seal["lease"] == a["lease"] == lease
    assert a["currentDomain"] == lease["domain"] and a["attempt"] == lease["attempt"]
    assert g["facts"]["host"]["intent"] == pin(intent)
    assert op["state"] == "accounted" and seal["operations"] == [op] and seal["all_create_expose_channels_closed"]
    assert seal["last_sequence"].keys() == {op["producer"]}
    assert a["producerSealDigest"] == pin(seal) and not any(a["remaining"].values()) and a["lost"] == seal["lost"] == "0"
    assert [r["object"] for r in op["resources"]] == [r["object"] for r in fresh["storage_objects"]]
    scoped_inventory = p["effective_inventory"]
    assert scoped_inventory["lease_epoch"] == lease["epoch"]
    assert scoped_inventory["manager_containment"] == "before_allocation"
    assert scoped_inventory["worker_placement"] == "within_reserved_scope_at_birth"
    assert scoped_inventory["inventory_coverage"] == "complete"
    assert scoped_inventory["lease_epoch"] != prior["epoch"]
    media = p["effective_media"]
    assert all(inherited["media_checks"](media).values())
    assert [media["effective"][k]["id"] for k in ("boot", "scratch")] == [r["object"] for r in op["resources"]]
    assert pin(media["manifest"]) == g["facts"]["host"]["image"]
    assert g["facts"]["host"]["effective_inventory"] == pin(scoped_inventory)
    assert g["facts"]["host"]["effective_media"] == pin(media)
    assert len({r["object"] for r in op["resources"]}) == 2
    assert all(r["lease"] == lease["id"] and r["domain"] == lease["domain"] and r["class"] == op["class"]
               and r["locator"].startswith(p["reservation"]["locator"] + "/") for r in op["resources"])

    times = {k: int(v) for k,v in p["operation_ticks"].items()}
    assert times == {k: int(v) for k, v in fresh["operation_ticks"].items()}
    assert times["intent"] == int(intent["durable_at"]) == int(g["time"]["intent"])
    assert times["intent"] < times["pending"] < times["invoke"] < times["accounted"] < int(g["time"]["paused"])
    assert times["fence"] == int(g["time"]["drainLatest"]) < times["channels_quiescent"]
    assert times["channels_quiescent"] <= times["final_counters"] <= times["sealed"] <= times["released"]
    assert times["sealed"] == int(seal["sealed_at"]) < int(a["start"]) <= int(a["finish"]) < int(g["seal"]["eventLo"])
    assert times["released"] < int(a["start"])
    for observation in g["terminal"]["observations"]:
        assert observation["correlation"] == pin(p["terminal_correlation_attachment"])
    raw_blob = inherited["raw_blob"]
    assert raw_blob(g["frames_to_ready"][0])[32:64].hex() == fresh["channel_nonce_hex"]
    assert raw_blob(g["frames_to_ready"][0])[32:64] != raw_blob(base["frames_to_ready"][0])[32:64]


def verify_graphs(root, summary, graphs, inherited, spec):
    shared = summary["shared"]
    template, capture = inherited["companion"](root, summary)
    base = graphs["base"]
    raw_blob = inherited["raw_blob"]
    assert capture == {k: raw_blob(v) for k, v in base["capture_blobs"].items()}
    fixed = spec["fresh_attempt"]
    nonce = bytes.fromhex(fixed["channel_nonce_hex"])
    assert len(nonce) == 32 and nonce != template[0][32:64]
    fresh_template = [frame[:32] + nonce + frame[64:] for frame in template]
    expected_faults = {
        "wrong-producer": {"producer"}, "wrong-method": {"method"}, "wrong-coverage": {"coverage"},
        "wrong-scope": {"scope"}, "wrong-lease": {"lease"}, "wrong-typed-facts": {"typed_facts"},
        "wrong-observed-order": {"observation_order"}, "receipt-loss": {"observation_loss"},
        "agent-assertion": {"producer"}, "wrong-artifact": {"admitted_bytes"},
        "admitted-plus1": {"admitted_aggregate"}, "role-expiry-equal": {"approver_permission"},
        "role-expiry-plus1": {"approver_permission"}, "use-expired": {"use"},
    }
    assert all(inherited["media_checks"](shared["media"]).values())
    inventory = shared["profile"]["inventory"]
    assert inventory["manager_containment"] == "before_allocation"
    assert inventory["worker_placement"] == "within_reserved_scope_at_birth"
    for name, g in graphs.items():
        fresh = name in (fixed["success_graph"], fixed["denial_graph"])
        inherited["verify_source"](g, fresh_template if fresh else template)
        inherited["check_grant"](g, shared)
        inherited["check_time"](g)
        check_chronology(g, spec, reversed_host=name == "wrong-observed-order")
        faults = inherited["receipt_faults"](g, shared, set(base["facts"]["guest"]))
        faults |= inherited["check_streams"](g, shared)
        faults |= inherited["losing"](inherited["check_authority"](g, g["seal"]["eventHi"]))
        assert faults == expected_faults.get(name, set()), (name, sorted(faults))
        if fresh:
            check_fresh(base, g, fixed, inherited)

    success, denial = (graphs[fixed[k]] for k in ("success_graph", "denial_graph"))
    previous_ids = {r["id"] for r in base["receipts"].values()}
    assert {r["id"] for r in success["receipts"].values()}.isdisjoint(previous_ids)
    assert {r["id"] for r in denial["receipts"].values()} & previous_ids == {base["receipts"]["host"]["id"]}
    restored = deepcopy(denial)
    restored["receipts"]["host"]["id"] = success["receipts"]["host"]["id"]
    assert rebind(restored) == success, "Unrelated difference in the uniqueness pair"


def verify_cases(summary, prior, rows, cases, graphs, inherited, spec):
    inherited["controls_check"](cases, summary, graphs)
    inherited["supplemental_family_checks"](cases, summary, graphs)
    # Case payloads and verdicts retain all fields except the explicitly rebound pins.
    for old in rows:
        current = cases[old["case_id"].removeprefix("B01AR2-")]
        restored = deepcopy(current)
        restored["fixture_sha256"] = old["fixture_sha256"]
        restored["expected_sha256"] = old["expected_sha256"]
        restored["fixture"]["graph_sha256"] = old["fixture"]["graph_sha256"]
        for key in ("original_graph_sha256", "offered_graph_sha256", "matched_success_companion_sha256",
                    "original_volatile_stage_candidate_sha256", "offered_seal_at_boundary"):
            if key in old["fixture"]["controls"]:
                restored["fixture"]["controls"][key] = old["fixture"]["controls"][key]
        for key in ("stored_candidate_sha256", "stored_seal_sha256", "original_candidate_sha256"):
            if key in old["expected"]:
                restored["expected"][key] = old["expected"][key]
        assert restored == old, f"Scenario changed: {old['case_id']}"
    base = graphs["base"]
    for current in cases.values():
        f = current["fixture"]
        g = graphs[f["graph"]]
        offered = f["controls"].get("offered_seal_at_boundary")
        if offered is None:
            continue
        assert offered["candidate"] == pin(g["candidate"])
        assert offered == g["seal"] | {"eventLo": offered["eventLo"], "eventHi": offered["eventHi"]}
        assert int(g["time"]["staged"]) < int(offered["eventLo"]) <= int(offered["eventHi"])
    first = cases["DB-APPROVER-ROLE-COMMIT-FIRST"]
    steps = dict(first["fixture"]["steps"])
    event = first["fixture"]["controls"]["offered_seal_at_boundary"]
    assert steps["stage"] == base["time"]["staged"]
    assert event["eventLo"] == event["eventHi"] == steps["commit"]
    assert steps["stage"] < steps["commit"] < steps["effective_loss"]
    assert all(inherited["check_authority"](base, event["eventHi"]).values())
    assert inherited["losing"](inherited["check_authority"](base, steps["effective_loss"], revoked=["approver"])) == {
        "approver_permission"}
    assert first["expected"]["historical_graph_retained"]
    assert first["expected"]["projection_after"] == summary["persistence"]["complete"]
    assert event["candidate"] == pin(base["candidate"])

    pair = cases["DB-DUPLICATE-RECEIPT"]
    steps = dict(pair["fixture"]["steps"])
    fresh = spec["fresh_attempt"]
    denied = graphs[fresh["denial_graph"]]
    assert steps["commit_and_durably_release_first_attempt"] == fresh["first_lease_release_at"]
    assert steps["reserve_after_release_and_use_fresh_grant"] == denied["time"]["intent"]
    assert steps["attempt_projection_after_graph_validation"] == denied["seal"]["eventHi"]
    assert pair["expected"]["new_attempt_projection"] == summary["persistence"]["zero"]
    assert pair["expected"]["existing_projection"] == summary["persistence"]["complete"]

    assert prior["base"]["authority"] == base["authority"]
    assert summary["recovery_sha256"] == pin(summary["recovery"])
    assert cases["DB-REPLAY-REVOKED-PROTECTED-READ"]["fixture"]["controls"]["permission_only"] == "revoked"
    assert graphs["alternate-same-attempt"]["lease"] == graphs["changed-byte-retry"]["lease"] == base["lease"]
    assert graphs["changed-byte-retry"]["admitted_blobs"]["0"] != base["admitted_blobs"]["0"]


def project_sqlite(root, summary, graphs, cases, spec):
    """Exercise the two corrected cases on a disposable primitive store."""
    helpers = runpy.run_path(str(root / R2 / "probe_sqlite.py"))
    attach, projection, fails_as = (helpers[key] for key in ("attach", "projection", "fails_as"))
    once, complete, zero = graphs["base"], summary["persistence"]["complete"], summary["persistence"]["zero"]
    fresh = spec["fresh_attempt"]
    first = cases["DB-APPROVER-ROLE-COMMIT-FIRST"]
    committed = once | {"seal": first["fixture"]["controls"]["offered_seal_at_boundary"]}
    good, denied = (graphs[fresh[k]] for k in ("success_graph", "denial_graph"))
    previous, attempt = once["lease"]["attempt"], good["lease"]["attempt"]
    prior = bytes.fromhex(summary["recovery"]["block"]["prior_record"]["hex"])
    schema = """
        CREATE TABLE record(attempt TEXT PRIMARY KEY, data BLOB NOT NULL);
        CREATE TABLE seal(attempt TEXT PRIMARY KEY, data BLOB NOT NULL);
        CREATE TABLE receipt(id TEXT PRIMARY KEY, attempt TEXT, data BLOB);
        CREATE TABLE artifact(attempt TEXT, idx TEXT, data BLOB, PRIMARY KEY(attempt,idx));
        CREATE TABLE link(attempt TEXT, baseline TEXT, criterion TEXT, PRIMARY KEY(attempt,baseline,criterion));
        CREATE TABLE admission(attempt TEXT PRIMARY KEY);
        CREATE TABLE history(attempt TEXT PRIMARY KEY, data BLOB);
    """
    with tempfile.TemporaryDirectory(prefix="sg-b01a-r3-sqlite-") as folder:
        for name, initial in (("commit-first", committed), ("receipt-uniqueness", once)):
            db_path = Path(folder) / (name + ".db")
            with closing(sqlite3.connect(db_path, isolation_level=None)) as db, \
                    closing(sqlite3.connect(db_path, isolation_level=None)) as reader:
                db.executescript(schema)
                db.execute("INSERT INTO history VALUES (?,?)", ("prior", prior))
                db.execute("BEGIN")
                attach(db, initial)
                assert projection(reader, previous) == zero
                db.execute("COMMIT")
                assert projection(reader, previous) == complete
                observed = [initial]
                if name == "receipt-uniqueness":
                    fails_as(db, graphs["alternate-same-attempt"], "record.attempt")
                    fails_as(db, denied, "receipt.id")
                    assert projection(reader, attempt) == zero and projection(reader, previous) == complete
                    db.execute("BEGIN")
                    attach(db, good)
                    assert projection(reader, attempt) == zero
                    db.execute("COMMIT")
                    observed.append(good)
            with closing(sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True)) as reopened:
                for graph in observed:
                    key = graph["lease"]["attempt"]
                    assert projection(reopened, key) == complete
                    actual = reopened.execute("SELECT data FROM seal WHERE attempt=?", (key,)).fetchone()[0]
                    assert actual == wire(graph["seal"])
                    actual = reopened.execute("SELECT data FROM record WHERE attempt=?", (key,)).fetchone()[0]
                    assert actual == wire(graph["candidate"])
                assert reopened.execute("SELECT data FROM history WHERE attempt='prior'").fetchone()[0] == prior
                assert reopened.total_changes == 0
    print(f"SQLite {sqlite3.sqlite_version}: commit-first seal retained, receipt.id denial reached, "
          "no losing projection, matched fresh attempt admitted and stable reopen")


def verify(root):
    manifest, packet_pin, manifest_pin = inventory()
    inherited, parent = verify_ancestry(root, manifest)
    spec = read(DIR / "overlay.json")
    data = read(DIR / "bindings.json")
    summary, prior, graphs, rows, cases = resolved(root, parent, spec, inherited["raw_blob"])
    assert binding_map(graphs, cases) == data
    assert manifest["counts"]["supplemental"] == len(cases) == 185 and len(graphs) == 30
    inherited["inherited_ready"](root)
    verify_graphs(root, summary, graphs, inherited, spec)
    verify_cases(summary, prior, rows, cases, graphs, inherited, spec)
    project_sqlite(root, summary, graphs, cases, spec)
    print("Verified R3 host receipts, durable event order and fresh custody across 30 graphs and 185 case bindings")
    print(f"Inventory SHA-256 {packet_pin}")
    print(f"Manifest SHA-256 {manifest_pin}")


if __name__ == "__main__":
    assert __debug__, "Run checks without -O"
    verify(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd())
