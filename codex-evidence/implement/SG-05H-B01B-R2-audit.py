"""Reproduce the R2 review's byte checks and decisive fixture contradictions."""

import csv
import hashlib
import json
import struct
import subprocess
import sys
from collections import Counter
from functools import cache
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
EVIDENCE = ROOT / "codex-evidence" / "implement"
ORIGINAL = EVIDENCE / "SG-05H-B01A"
R1 = EVIDENCE / "SG-05H-B01A-R1"
R2 = EVIDENCE / "SG-05H-B01A-R2"
CONTRACT = "8b6b0b32f3ada1d4e047c36c3a431e3000e2955432e8f26898b1d734ea522c5e"
INVENTORY = "6d09b328a318d79d4df1fddb87adfcbba0216936223b42635c0d87a0a04a4bc7"
MANIFEST = "5a572d7774dcd9133270b11a6fd1ae86335b698e8005c8862d1860588c570deb"
COMMIT = "d34217c99489d3de6606865f98b79b8385c21107"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def no_duplicates(pairs):
    result = dict(pairs)
    assert len(result) == len(pairs)
    return result


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=no_duplicates)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def pin(value):
    return sha(canonical(value))


def check_inventory(directory):
    observed = {}
    for line in (directory / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, filename = line.split(None, 1)
        assert filename not in observed and Path(filename).name == filename
        assert sha((directory / filename).read_bytes()) == digest, filename
        observed[filename] = digest
    assert set(observed) == {p.name for p in directory.iterdir() if p.is_file()} - {"SHA256SUMS"}
    observed.pop("MANIFEST.json")
    assert observed == read(directory / "MANIFEST.json")["files"]
    return len(observed) + 1


def check_pins():
    manifest = read(R2 / "MANIFEST.json")
    assert sha((R2 / "MANIFEST.json").read_bytes()) == MANIFEST
    assert sha((R2 / "SHA256SUMS").read_bytes()) == INVENTORY
    assert manifest["baseline"]["git_commit"] == COMMIT
    assert sha((ROOT / "docs/adr/SG-P06-R04G-runner-contract.md").read_bytes()) == CONTRACT
    for attachment in manifest["effective_attachments"]:
        path, digest = attachment["path"], attachment["sha256"]
        raw = (ROOT / path).read_bytes()
        if "encoding" in attachment:
            blob = subprocess.check_output(["git", "cat-file", "blob", f"{COMMIT}:{path}"], cwd=ROOT)
            assert raw.replace(b"\r\n", b"\n") == blob
            raw = blob
        assert sha(raw) == digest, path
    counts = [check_inventory(d) for d in (ORIGINAL, R1, R2)]
    print(f"Owner pins, {len(manifest['effective_attachments'])} external pins, raw inventory members {counts}")
    return manifest


def frame(raw):
    magic, version, kind, flags, length, seq, context = struct.unpack("!4sBBHII80s", raw[:96])
    assert (magic, version, flags, length) == (b"SGRP", 2, 0, len(raw) - 96)
    return kind, seq, context, raw[96:]


def entry(body):
    ordinal, path_length = struct.unpack("!IH", body[:6])
    field = 6 + path_length
    mode, oid_length = body[field:field + 2]
    end = field + 2 + oid_length
    assert len(body) == end + 40 and mode in (0, 1)
    return ordinal, body[6:field], mode, body[field + 2:end], int.from_bytes(body[end:end+8]), body[end+8:]


def git_id(fmt, kind, raw):
    return hashlib.new(fmt, f"{kind} {len(raw)}".encode() + b"\0" + raw).digest()


def git_leaves(bind, context, materialize):
    fmt = bind["gitFormat"]
    width = {"sha1": 20, "sha256": 32}[fmt]
    objects = {}
    for row in context["git_inventory"]:
        body, kind = materialize(row["bytes_sha256"]), row["kind"]
        oid = bytes.fromhex(row["git_oid"])
        assert git_id(fmt, kind, body) == oid
        objects[oid] = (kind, body)
    kind, commit = objects[bytes.fromhex(bind["commit"])]
    root_tree = bytes.fromhex(bind["tree"])
    assert kind == "commit" and commit.splitlines()[0] == b"tree " + root_tree.hex().encode()

    def traverse(oid, prefix=b""):
        kind, body = objects[oid]
        assert kind == "tree" and body
        while body:
            metadata, packed = body.split(b"\0", 1)
            mode, name = metadata.split(b" ")
            child, body = packed[:width], packed[width:]
            path = prefix + name
            if mode == b"40000":
                yield from traverse(child, path + b"/")
            else:
                assert mode in (b"100644", b"100755") and objects[child][0] == "blob"
                yield path, int(mode == b"100755"), child, objects[child][1]

    return sorted(traverse(root_tree))


def wire_source(decoded):
    bodies, data = [], {}
    for kind, _, _, body in decoded:
        if kind == 4:
            bodies.append(body)
        elif kind == 5:
            ordinal, offset = struct.unpack("!IQ", body[:12])
            prior = data.get(ordinal, b"")
            assert offset == len(prior)
            data[ordinal] = prior + body[12:]
    return bodies, data


def check_codec():
    catalog = {row["sha256"]: row for row in read(ORIGINAL / "bytes.json")}
    assert len(catalog) == 2099

    @cache
    def materialize(digest):
        record = catalog[digest]
        if "hex" in record:
            raw = bytes.fromhex(record["hex"])
        elif "repeat" in record:
            raw = bytes.fromhex(record["repeat"]) * int(record["count"])
        else:
            raw = b"".join(map(materialize, record["concat"]))
        assert len(raw) == int(record["size"]) and sha(raw) == digest
        return raw

    for digest in catalog:
        materialize(digest)
    positives, denials = read(ORIGINAL / "positives.json"), read(ORIGINAL / "denials.json")
    expected = {row["case_id"]: row for row in read(ORIGINAL / "expected-results.json")}
    assert (len(positives), len(denials), len(expected)) == (27, 200, 227)
    for row in positives + denials:
        verdict = expected[row["case_id"]]
        assert row["fixture_sha256"] == pin(row["fixture"])
        assert row["expected_result_sha256"] == verdict["sha256"] == pin(verdict["result"])
    captures = {}
    for row in (r for r in positives if r["case_id"].endswith(("-SHA1-TRANSCRIPT", "-SHA256-TRANSCRIPT"))):
        context = row["fixture"]["fixture_context"]
        events = [e for e in row["fixture"]["events"] if "raw_bytes_sha256" in e]
        decoded = [frame(materialize(e["raw_bytes_sha256"])) for e in events]
        counters = Counter()
        for event, (kind, seq, header, _) in zip(events, decoded, strict=True):
            direction = event["direction"]
            assert seq == counters[direction] and header == decoded[0][2]
            counters[direction] += 1
        bind = json.loads(decoded[0][3])
        assert decoded[0][3] == canonical(bind) and sha(decoded[0][3]) == context["approved_manifest_sha256"]
        assert decoded[0][2][48:].hex() == context["approved_manifest_sha256"]
        assert decoded[1][3].hex() == context["agent_sha256"]
        bodies, data = wire_source(decoded)
        leaves = git_leaves(bind, context, materialize)
        assert decoded[2][3] == struct.pack("!IQ", len(leaves), sum(len(b) for _, _, _, b in leaves))
        for index, (body, (path, mode, oid, blob)) in enumerate(zip(bodies, leaves, strict=True)):
            assert entry(body) == (index, path, mode, oid, len(blob), hashlib.sha256(blob).digest())
            assert data.get(index, b"") == blob
        source = sha(b"".join(bodies))
        assert {body.hex() for kind, _, _, body in decoded if kind in {6, 7}} == {source} == {bind["source"]}
        assert context["read_only_map"]["leaves"] == [path.hex() for path, *_ in leaves]
        print(f"{bind['gitFormat']} recursive membership and READY: {source}")
        if bind["gitFormat"] == "sha1":
            for kind, _, _, body in decoded:
                if kind == 12:
                    index, offset = struct.unpack("!HQ", body[:10])
                    prior = captures.get(str(index), b"")
                    assert offset == len(prior)
                    captures[str(index)] = prior + body[10:]
                if kind == 13:
                    assert struct.unpack("!BBH", body[:4]) == (0, 0, 4)
                    for index, present, size, digest in struct.iter_unpack("!HBQ32s", body[4:]):
                        if present:
                            value = captures.setdefault(str(index), b"")
                            assert (size, digest.hex()) == (len(value), sha(value))
                        else:
                            assert str(index) not in captures and size == 0 and digest == bytes(32)
    assert set(captures) == {"0", "1", "3"} and len(captures["3"]) == 10
    corrected = read(R1 / "codec-corrections.json")
    assert {row["supersedes"] for row in corrected} == {
        "B01A-D-ENTRY-WRONG-GIT-OID", "B01A-D-PATH-CASEFOLD-DIRECTORY"
    }
    for row in corrected:
        fixture, result = row["fixture"], row["expected"]
        assert (pin(fixture), pin(result)) == (row["fixture_sha256"], row["expected_sha256"])
        decoded = []
        for event in fixture["frames"]:
            raw = bytes.fromhex(event["wire_hex"])
            assert sha(raw) == event["wire_sha256"] and sum(event["delivery_sizes"]) == len(raw)
            decoded.append(frame(raw))
        bind = json.loads(decoded[0][3])
        assert sha(decoded[0][3]) == fixture["approved_manifest_sha256"]
        assert decoded[1][3].hex() == fixture["agent_sha256"]
        expected_context = bytes.fromhex(fixture["attempt_id"] + fixture["nonce"] + fixture["approved_manifest_sha256"])
        counts = Counter()
        for (kind, seq, context, body), event in zip(decoded, fixture["frames"], strict=True):
            assert context == expected_context and seq == counts[event["direction"]]
            counts[event["direction"]] += 1
        bodies, data = wire_source(decoded)
        entries = [entry(body) for body in bodies]
        assert sha(b"".join(bodies)) == bind["source"] == decoded[-1][3].hex()
        assert decoded[2][3] == struct.pack("!IQ", len(entries), sum(item[4] for item in entries))
        for ordinal, _, _, _, size, digest in entries:
            blob = data.get(ordinal, b"")
            assert len(blob) == size and hashlib.sha256(blob).digest() == digest
        paths = [item[1] for item in entries]
        assert sorted(set(paths)) == paths and len({p.lower() for p in paths}) == 3
        wrong_git = [n for n, _, _, oid, _, _ in entries if oid != git_id("sha1", "blob", data.get(n, b""))]
        denial = result["denial_event_index"]
        assert fixture["frames"][denial]["delivery"] == "deny_at_boundary"
        assert all(x == 0 for x in result["side_effects"].values())
        assert all(e["delivery"] == "not_delivered_after_denial" for e in fixture["frames"][denial+1:])
        if result["isolated_predicate"] == "git_oid":
            assert wrong_git == [1] and denial == 5 and decoded[denial][0] == 5
        else:
            assert not wrong_git and paths == [b"A.txt", b"Dir/a.txt", b"dir/z.txt"]
            assert denial == 6 and decoded[denial][0] == 4
        print(f"{row['case_id']}: isolated frame {denial}")
    print("Original 227 pairs, 2,099 byte objects and two overlay pairs verified")
    return captures


def bytes_of(recipe):
    if "hex" in recipe:
        raw = bytes.fromhex(recipe["hex"])
    else:
        unit = bytes.fromhex(recipe["repeat_hex"])
        assert len(unit) == 1 and 0 < recipe["repeat_count"] < 10_485_760
        raw = unit * recipe["repeat_count"] + bytes.fromhex(recipe["suffix_hex"])
    assert sha(raw) == recipe["sha256"] and len(raw) == recipe["length"]
    return raw


def check_supplement(manifest, captures):
    summary, variants = read(R2 / "synthetic-baseline.json"), read(R2 / "joined-variants.json")
    base = summary["graph"]
    assert pin(base) == summary["graph_sha256"]
    graphs = {"base": base}
    for name, spec in variants.items():
        assert spec["replace"].keys() <= base.keys()
        graphs[name] = base | spec["replace"]
        assert pin(graphs[name]) == spec["sha256"]
    assert {k: bytes_of(v) for k, v in base["capture_blobs"].items()} == captures
    bad_receipts = {"wrong-producer": ("host", "producer"), "wrong-method": ("absence", "method"),
                    "wrong-coverage": ("guest", "coverage"), "agent-assertion": ("assertion", "producer")}
    for name, g in graphs.items():
        frames = [frame(bytes_of(x)) for x in g["frames_to_ready"]]
        bind, candidate, seal = g["bind"], g["candidate"], g["seal"]
        source = sha(b"".join(wire_source(frames)[0]))
        assert source == bind["source"] == frames[-1][3].hex() == g["facts"]["host"]["source"]
        assert pin(bind) == g["scope"]["manifest"] == frames[0][2][48:].hex()
        assert seal["candidate"] == pin(candidate)
        capture, admitted = (sum(len(bytes_of(x)) for x in g[key].values()) for key in ("capture_blobs", "admitted_blobs"))
        assert capture < 10_485_760
        assert admitted <= 10_485_760 or name == "admitted-plus1"
        if name.startswith("admitted-"):
            assert (capture, admitted) == ((12, 10_485_760) if name.endswith("equal") else (13, 10_485_761))
        trust_faults = set()
        for kind, receipt in g["receipts"].items():
            assert pin(g["facts"][kind]) == receipt["facts"] and candidate["receipts"][kind] == pin(receipt)
            for field, expected in summary["shared"]["profile"]["observer_methods"][kind].items():
                if receipt[field] != expected:
                    trust_faults.add((kind, field))
        assert trust_faults == ({bad_receipts[name]} if name in bad_receipts else set()), (name, trust_faults)
    rows, prior_ids = {}, set()
    for name in manifest["supplemental_case_files"]:
        prior_ids.update(x["case_id"] for x in read(R1 / name))
        for row in read(R2 / name):
            key = row["case_id"]
            assert key not in rows
            rows[key] = row
            fixture = row["fixture"]
            assert (pin(fixture), pin(row["expected"])) == (row["fixture_sha256"], row["expected_sha256"])
            assert fixture["graph_sha256"] == pin(graphs[fixture["graph"]])
    parents = [r["supersedes"] for r in rows.values() if "supersedes" in r]
    assert len(rows) == 185 and len(graphs) == 30 and len(parents) == len(prior_ids) == 175 and set(parents) == prior_ids
    companion_pin = rows["B01AR2-DB-DUPLICATE-RECEIPT"]["fixture"]["controls"]["matched_success_companion_sha256"]
    used = {r["fixture"]["graph_sha256"] for r in rows.values()} | {companion_pin}
    assert used == {pin(g) for g in graphs.values()}
    assert all(r["fixture"]["positive_or_reference_case"] in rows for r in rows.values() if "supersedes" not in r)
    with (R2 / "traceability.csv").open(encoding="utf-8", newline="") as handle:
        trace = list(csv.DictReader(handle))
    assert len(trace) == len({row["clause_id"] for row in trace}) == 19
    for key, row in rows.items():
        assert set(row["clauses"]) == {t["clause_id"] for t in trace if key in t["case_ids"].split()}
    with (R2 / "findings.csv").open(encoding="utf-8", newline="") as handle:
        findings = list(csv.DictReader(handle))
    assert {r["R1_finding"] for r in findings} == set("1234567")
    assert all(set(r["R2_case_ids"].split()) <= rows.keys() for r in findings)
    print("185 pairs, 175 exact supersedes links, 30 graphs, 19 clause rows, seven finding rows")
    check_boundaries(summary, rows, graphs)
    return rows, graphs


def check_boundaries(summary, rows, graphs):
    base = graphs["base"]
    t = {k: int(v) for k, v in base["time"].items()}
    h0, h1, g0 = (t[k] for k in ("sync_before_write", "sync_ack_validated", "guest_validated_sync"))
    assert h1 - h0 == 10_000_000
    horizon = min(h1 + 2_000_000_000, t["attemptDeadline"], int(base["authority"]["grant"]["launchUntil"]))
    cutoff = min(g0 + 2_000_000_000, horizon - (h1 - g0) - 10_000_000)
    late_start = graphs["start-minus1"]["time"]
    assert int(late_start["guest_accept"]) == cutoff - 1 < int(late_start["first_execution"])
    for label, delta in (("EQUAL", 0), ("PLUS1", 1)):
        case = rows[f"B01AR2-START-CUTOFF-{label}"]
        assert int(case["fixture"]["controls"]["guest_accept_probe"]) == cutoff + delta
        assert case["expected"]["START_accepted"] == 0
    rtt = rows["B01AR2-START-RTT-OVER"]["fixture"]["controls"]
    assert int(rtt["h1"]) - int(rtt["h0"]) == 250_000_001 and not rtt["start_frame_sent_before_gate"]
    late_drain = {k: int(v) for k, v in graphs["drain-minus1"]["time"].items()}
    assert late_drain["drainLatest"] == late_drain["terminalLo"] + 15_000_000_000 - 1
    assert late_drain["drainLatest"] < late_drain["producer_sealed"] < late_drain["absence_complete"] < late_drain["durable"]
    late_fault = rows["B01AR2-TIME-STOP-TIGHTENS"]
    ctrl = late_fault["fixture"]["controls"]
    force_cutoff = min(int(ctrl["earlier_fault_occurrence_lower_bound"]), int(ctrl["known_stop"])) + 5_000_000_000
    assert force_cutoff == 111_000_000_000 < int(ctrl["actual_force"]) and late_fault["expected"]["durably_blocked"]

    for name in ("base", "dual-shared", "dual-two"):
        g = graphs[name]
        grant, actions = g["authority"]["grant"], g["authority_actions"]
        assert actions[0]["actor"] == actions[2]["actor"] == actions[3]["actor"] == grant["operator"]["actor"]
        assert actions[1]["actor"] == grant["approver"] and actions[1]["authn"] != actions[0]["authn"]
        assert (g["seal"]["approver"], g["seal"]["operator"]) == (grant["approver"], grant["operator"])
    early, late = (graphs[n] for n in ("use-win", "use-expired"))
    grant = early["authority"]["grant"]
    assert grant == late["authority"]["grant"] and int(grant["launchUntil"]) <= int(grant["useUntil"])
    assert int(early["seal"]["eventHi"]) < int(grant["useUntil"]) < int(late["seal"]["eventHi"])
    for suffix in ("", "-OPERATOR"):
        case = rows[f"B01AR2-AUTH-RECHECK-START{suffix}"]
        steps = dict(case["fixture"]["steps"])
        assert int(steps["possible_start_send"]) < int(steps["effective_permission_loss"]) < int(steps["guarded_acceptance"])
        assert case["expected"]["workload_released"] == case["expected"]["resends"] == 0

    shared = summary["shared"]
    media = shared["media"]
    signed = bytes.fromhex(media["manifest_bytes_hex"])
    assert signed == canonical(media["manifest"]) and media["authentication"]["verified"]
    assert sha(signed) == media["authentication"]["signed_bytes_sha256"] == shared["profile"]["media_manifest"]
    assert media["manifest"]["signer"] == media["authentication"]["signer"] == media["effective"]["signer"]
    assert media["manifest"]["graph"] == media["effective"]["graph"]
    assert bytes_of(media["manifest"]["image"]) == bytes_of(media["effective"]["base"]["object"])
    assert media["effective"]["base"]["held"] == media["effective"]["base"]["attached"]
    assert media["effective"]["boot"]["id"] != media["effective"]["scratch"]["id"]
    invocation = shared["invocation"]
    assert pin(invocation) == base["bind"]["invocation"] == base["facts"]["guest"]["invocation"]
    for label, field in (("INVOCATION-PIN", "argv_hex"), ("DEPENDENCY-IDENTITY", "dependencies"),
                         ("EXECUTABLE-IDENTITY", "program")):
        proposed = rows["B01AR2-CONFINEMENT-" + label]["fixture"]["controls"]["observed_invocation"]
        assert {key for key in invocation if invocation[key] != proposed[key]} == {field}
    guest = base["facts"]["guest"]
    invalid = graphs["wrong-typed-facts"]
    assert set(guest) - set(invalid["facts"]["guest"]) == {"writers"}
    assert invalid["receipts"]["guest"]["producer"] == base["receipts"]["guest"]["producer"]
    assert graphs["agent-assertion"]["facts"]["assertion"] == base["facts"]["assertion"]
    assert graphs["changed-byte-retry"]["candidate"] != base["candidate"]
    read_case = rows["B01AR2-DB-REPLAY-REVOKED-PROTECTED-READ"]
    read_control, reader = read_case["fixture"]["controls"], base["authority"]["protected_reader"]
    assert read_control["reader_scope"] == reader["scope"] == base["scope"]
    assert read_control["reader_session"] == reader["actor"]["session"] and read_control["permission_only"] == "revoked"
    assert int(reader["expiresAt"]) > int(dict(read_case["fixture"]["steps"])["process_exact_replay"])

    recovery = summary["recovery"]
    assert pin(recovery) == summary["recovery_sha256"]
    ch, absence, clear = [recovery[k] for k in ("challenge", "absence", "clear_event")]
    assert recovery["current_domain"] != recovery["block"]["old_domain"]
    assert recovery["resolution"]["terminal_state"] == "sealed_empty" and recovery["resolution"]["callback_channel_closed"]
    assert pin(recovery["producer_seal"]) == absence["producerSealDigest"]
    assert (pin(ch), pin(absence)) == (clear["challenge"], clear["absence"])
    assert int(ch["issuedAt"]) < int(absence["start"]) < int(absence["finish"]) < int(clear["hi"]) < int(ch["expiresAt"])
    assert recovery["clear_effect"]["prior_outcome"] == recovery["block"]["prior_outcome"] == "incomplete"
    assert sha(bytes_of(recovery["block"]["prior_record"])) == recovery["clear_effect"]["prior_record_sha256"]
    for suffix, key in (("DOMAIN", "current_domain"), ("FENCE", "current_generation")):
        case = rows["B01AR2-RECOVERY-STALE-CLEAR-" + suffix]
        steps = dict(case["fixture"]["steps"])
        change = case["fixture"]["controls"]["change_after_fresh_absence"]
        assert set(change) == {key} and change[key] != recovery[key]
        assert int(steps["finish_census"]) < int(steps["apply_current_custody_change"]) < int(steps["attempt_durable_clear"])
        assert case["expected"]["clears"] == 0 and not case["expected"]["challenge_consumed"]
    print("Cross-checked exact authority actions, START/drain/force clocks, media, invocation, receipt and recovery controls")


def reproduce_blocks(rows, graphs):
    base = graphs["base"]
    host = base["receipts"]["host"]
    clock = base["facts"]["host"]["clock"]
    ticks = [int(x) for x in (host["observedThrough"], clock["staged"], clock["durable"])]
    assert ticks[0] < ticks[1] < ticks[2] and clock["durable"] == base["seal"]["eventHi"]
    earlier_commit = rows["B01AR2-DB-APPROVER-ROLE-COMMIT-FIRST"]["fixture"]["controls"]["offered_seal_at_boundary"]
    assert earlier_commit["candidate"] == base["seal"]["candidate"] and earlier_commit["eventHi"] != clock["durable"]
    print("BLOCK: host receipt closes at %d yet its clock includes stage %d and durable %d" % tuple(ticks))
    print(f"Same candidate's commit-first control uses seal event {earlier_commit['eventHi']}")

    for name in ("second-attempt-duplicate-receipt", "second-attempt-unique"):
        other = graphs[name]
        assert int(other["lease"]["epoch"]) > int(base["lease"]["epoch"])
        assert other["lease"]["attempt"] != base["lease"]["attempt"]
        a, b = base["producer"], other["producer"]
        assert a["seal"]["producerEpoch"] == b["seal"]["producerEpoch"] == b["planned_epoch"] == "12"
        assert a["intents"][0]["op"] == b["intents"][0]["op"]
        print(f"BLOCK: {name}, lease epoch {other['lease']['epoch']}, reuses producer epoch 12 and op {b['intents'][0]['op']}")


if __name__ == "__main__":
    assert __debug__
    manifest = check_pins()
    rows, graphs = check_supplement(manifest, check_codec())
    reproduce_blocks(rows, graphs)
