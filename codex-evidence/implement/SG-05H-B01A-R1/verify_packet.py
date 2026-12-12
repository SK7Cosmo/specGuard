"""Check frozen oracle data without importing or executing any runner code."""

import csv
import hashlib
import json
import re
import struct
import sys
from collections import Counter
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    # The frozen record examples contain only ASCII, bounded integers and JSON scalars.
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def unique(pairs):
    require(len(dict(pairs)) == len(pairs), "Duplicate JSON member")
    return dict(pairs)


def load(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def inventory(directory):
    raw = (directory / "SHA256SUMS").read_bytes()
    inventory_rows = [re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9_.-]+)", line)
                      for line in raw.decode("ascii").splitlines()]
    require(all(inventory_rows), "Bad inventory syntax")
    pins = {match[2]: match[1] for match in inventory_rows}
    require(len(pins) == len(inventory_rows)
            and set(pins) | {"SHA256SUMS"} == {p.name for p in directory.iterdir()},
            "Missing, unexpected or duplicate packet file")
    for name, expected in pins.items():
        require(name not in {".", "..", "SHA256SUMS"}, f"Invalid name {name}")
        payload = (directory / name).read_bytes()
        payload.decode("utf-8")
        require(payload.endswith(b"\n") and b"\r" not in payload and not payload.startswith(b"\xef\xbb\xbf"),
                f"Unexpected encoding {name}")
        require(digest(payload) == expected, f"Digest mismatch {name}")
    manifest = load(directory / "MANIFEST.json")
    require(pins == manifest["files"] | {"MANIFEST.json": pins["MANIFEST.json"]}, "Manifest file pins differ")
    return manifest, pins["MANIFEST.json"], digest(raw)


def check_case_pin(case):
    case_id = case["case_id"]
    for key in ("fixture", "expected"):
        require(case[f"{key}_sha256"] == digest(canonical(case[key])), f"{case_id}: changed {key}")


def entry(body):
    ordinal, length = struct.unpack_from("!IH", body)
    path = body[6:6 + length]
    mode, width = body[6 + length:8 + length]
    oid_end = 8 + length + width
    oid = body[8 + length:oid_end]
    raw_size = struct.unpack_from("!Q", body, oid_end)[0]
    raw_digest = body[oid_end + 8:]
    components = path.split(b"/")
    require(0 < length <= 1024 and len(path) == length and len(components) <= 32
            and all(re.fullmatch(rb"[A-Za-z0-9_.-]{1,128}", part) and part.lower() not in {b".", b"..", b".git"}
                    for part in components), "Invalid standalone path")
    require(mode in {0, 1} and width == 20 and len(oid) == 20 and any(oid)
            and raw_size <= 16 * 1024 * 1024 and len(raw_digest) == 32, "Invalid ENTRY tuple")
    return ordinal, path, mode, oid, raw_size, raw_digest


def check_guest_case(case, companion):
    fixture = case["fixture"]
    expected = case["expected"]
    require(fixture["boundary"] == expected["boundary"] == "guest_source_only"
            and fixture["trust_scope"] == "guest_trusts_commit_and_tree_no_host_membership_check",
            "Invalid guest-only boundary")
    frames = fixture["frames"]
    require(len(frames) == len(companion) == 9, "Wrong offered transcript length")
    changes = [0, 1, 0, 0, 0, 0, 0, 0, 0]
    kinds = [1, 2, 3, 4, 4, 5, 4, 5, 6]
    seqs = [0, 0, 1, 2, 3, 4, 5, 6, 7]
    manifest_hash = bytes.fromhex(fixture["approved_manifest_sha256"])
    context_bytes = bytes.fromhex(fixture["attempt_id"] + fixture["nonce"])
    bodies = []
    stop = expected["denial_event_index"]
    for index, (frame, from_agent, kind, seq) in enumerate(zip(frames, changes, kinds, seqs)):
        wire = bytes.fromhex(frame["wire_hex"])
        body = wire[96:]
        bodies.append(body)
        require(frame["direction"] == ("agent" if from_agent else "host"), "Direction mismatch")
        require(wire[:8] == b"SGRP\x02" + bytes([kind]) + b"\x00\x00"
                and struct.unpack_from("!II", wire, 8) == (len(body), seq)
                and wire[16:64] == context_bytes and wire[64:96] == manifest_hash, "Bad wire binding")
        require(digest(wire) == frame["wire_sha256"] and frame["delivery_sizes"] == [len(wire)], "Bad frame bytes")
        delivery = ("not_delivered_after_denial" if index > stop else "deny_at_boundary" if index == stop
                    else "observe" if from_agent else "deliver")
        require(frame["delivery"] == delivery, "Denial prefix and withheld tail disagree")
    bind = json.loads(bodies[0], object_pairs_hook=unique)
    entry_bodies = [bodies[i] for i in (3, 4, 6)]
    source_sha = digest(b"".join(entry_bodies))
    require(canonical(bind) == bodies[0] and digest(bodies[0]) == manifest_hash.hex()
            and bind["gitFormat"] == "sha1" and bind["source"] == bodies[8].hex() == source_sha
            and bodies[1].hex() == fixture["agent_sha256"], "Bad BIND/HELLO/SOURCE_END")
    require(all(bind[name] == expected_pin for name, expected_pin in fixture["approved_manifest_pins"].items()),
            "Manifest pin mismatch")
    valid_bind = json.loads(companion[0][96:])
    require(bind | {"source": valid_bind["source"]} == valid_bind, "Changed a companion manifest field other than source")

    entries = [entry(body) for body in entry_bodies]
    paths = [fields[1] for fields in entries]
    require(paths == sorted(set(paths)) and len(paths) == 3
            and not any(b.startswith(a + b"/") for a in paths for b in paths)
            and len({p.lower() for p in paths}) == len(paths), "Order, duplicate, prefix or full-path alias")
    content = {0: b""}
    for data in (bodies[5], bodies[7]):
        ordinal, offset = struct.unpack_from("!IQ", data)
        require(ordinal not in content and offset == 0 and len(data) > 12, "Bad DATA geometry")
        content[ordinal] = data[12:]
    require(struct.unpack("!IQ", bodies[2]) == (3, sum(map(len, content.values()))), "Count or length mismatch")
    bad_oids = []
    for expected_ordinal, (ordinal, _, _, oid, length, raw_digest) in enumerate(entries):
        data = content[ordinal]
        require(ordinal == expected_ordinal and len(data) == length and digest(data) == raw_digest.hex(),
                "An earlier ordinal, length or raw digest predicate fails")
        git_oid = hashlib.sha1(b"blob " + str(length).encode("ascii") + b"\0" + data).digest()
        if oid != git_oid:
            bad_oids.append(ordinal)
    aliases = set()
    folded = {}
    for path in paths:
        components = path.split(b"/")
        for depth in range(1, len(components)):
            prefix = b"/".join(components[:depth])
            prior = folded.setdefault(prefix.lower(), prefix)
            if prefix != prior:
                aliases.add((prior, prefix))

    companion_entries = [entry(companion[i][96:]) for i in (3, 4, 6)]
    actual_diff = {(i, field) for i, old in enumerate(companion_entries)
                   for field, value in enumerate(old) if value != entries[i][field]}
    require(all(bodies[i] == companion[i][96:] for i in (1, 2, 5, 7)), "Unrelated body changed")
    if expected["isolated_predicate"] == "git_oid":
        require((bad_oids, aliases, actual_diff, stop) == ([1], set(), {(1, 3)}, 5),
                "Git OID case is not discriminating at complete DATA")
    elif expected["isolated_predicate"] == "component_casefold":
        require((bad_oids, aliases, actual_diff, stop) == ([], {(b"Dir", b"dir")}, {(1, 1)}, 6),
                "Alias case is not discriminating at the second directory spelling")
    else:
        raise ValueError("Unexpected denial predicate")
    require(expected["accepted_prefix_events"] == stop and expected["disposition"] == "terminate_attempt"
            and expected["wire_rejection_bytes"] is None and expected["rejected_bytes_discarded"]
            and expected["diagnostic_expectation"] == "sanitized_reason_only"
            and all(expected["side_effects"][key] == 0 for key in (
                "ready_frames", "accepted_starts", "start_frames_sent", "new_publications")),
            "Missing refusal and zero effect expectations")
    print(f"{case['case_id']}: frames and isolated predicate checked at event {stop}")


def check_graph(baseline):
    base = baseline["base"]
    require(baseline["base_sha256"] == digest(canonical(base)), "Baseline digest mismatch")
    staged = base["stage"]
    expected = {"pair": base["authority"]["pair"], "grant": base["authority"]["grant"],
                "lease": base["lease"], "candidate": staged["candidate"], "admission_seal": staged["seal"],
                "recovery_challenge": base["recovery"]["challenge"]}
    for kind, receipt in base["receipts"].items():
        expected[f"receipt_{kind}"] = receipt
        require(receipt["facts"] == digest(canonical(base["fact_payloads"][kind]))
                and staged["candidate"]["receipts"][kind] == digest(canonical(receipt))
                and all(receipt[key] == value for key, value in base["trust"][kind].items())
                and receipt["scope"] == base["scope"] and receipt["lease"] == base["lease"]
                and receipt["attempt"] == base["lease"]["attempt"] and receipt["lost"] == "0"
                and int(receipt["observedFrom"]) <= int(receipt["observedThrough"]),
                f"Unjoined receipt {kind}")
    require(set(expected) == set(baseline["canonical_records"]), "Incomplete canonical records")
    for name, value in expected.items():
        binding = baseline["canonical_records"][name]
        record = canonical(value)
        limit = 16384 if name == "candidate" else 4096
        require(0 < len(record) <= limit and record.hex() == binding["canonical_utf8_hex"]
                and digest(record) == binding["sha256"], f"Record binding failed {name}")
    require(staged["seal"]["candidate"] == digest(canonical(staged["candidate"]))
            and staged["seal"]["attempt"] == staged["candidate"]["attempt"]
            and staged["seal"]["grant"] == staged["candidate"]["grant"] == digest(canonical(expected["grant"]))
            and staged["seal"]["lease"] == staged["candidate"]["lease"] == base["lease"]
            and staged["seal"]["baseline"] == base["scope"]["baseline"]
            and staged["seal"]["approver"] == expected["grant"]["approver"]
            and staged["seal"]["operator"] == expected["grant"]["operator"], "Invalid seal references")
    for item in staged["candidate"]["streams"]:
        raw_hex = staged["artifacts_hex"].get(item["index"])
        if item["disposition"] == "absent":
            require(raw_hex is None and item["bytes"] == "0" and item["digest"] is None, "Absent artifact")
        else:
            raw = bytes.fromhex(raw_hex)
            require(len(raw) == int(item["bytes"]) and digest(raw) == item["digest"], "Changed artifact bytes")


def verify(directory, ancestry):
    manifest, manifest_sha, packet_sha = inventory(directory)
    original = ancestry / manifest["parent"]["path"]
    _, original_sha, original_packet = inventory(original)
    require(original_sha == manifest["parent"]["manifest_sha256"]
            and original_packet == manifest["parent"]["inventory_sha256"], "Original packet changed")
    for binding in manifest["external_pins"].values():
        source = ancestry / binding["path"]
        if binding.get("representation") == "Git blob, checkout CRLF normalized":
            payload = source.read_bytes().replace(b"\r\n", b"\n")
        else:
            payload = source.read_bytes()
        require(digest(payload) == binding["sha256"], f"Frozen source changed: {source.name}")
    positives = {row["case_id"]: row for row in load(original / "positives.json")}
    superseded = {row["case_id"] for row in load(original / "denials.json")}
    expected_replaced = set(manifest["parent"]["superseded_denial_ids"])
    corrections = load(directory / "codec-corrections.json")
    require(len(corrections) == 2 and {row["supersedes"] for row in corrections} == expected_replaced
            and expected_replaced <= superseded, "Wrong overlay replacement set")
    require(manifest["counts"]["effective_codec_positive"] == len(positives)
            and manifest["counts"]["effective_codec_denial"] == len(superseded), "Effective codec count mismatch")
    catalog = {item["sha256"]: item for item in load(original / "bytes.json")}
    for case in corrections:
        paired = case["positive_companion"]
        parent = positives[paired["case_id"]]
        require(all(parent[key] == paired[key] for key in ("fixture_sha256", "expected_result_sha256")),
                "Positive companion binding mismatch")
        events = parent["fixture"]["events"][:10]
        wire = [bytes.fromhex(catalog[event["raw_bytes_sha256"]]["hex"]) for event in events]
        require(wire[9][5] == 7 and wire[9][96:].hex() == json.loads(wire[0][96:])["source"],
                "Positive companion does not have matching READY")
        check_guest_case(case, wire[:9])

    baseline = load(directory / "synthetic-baseline.json")
    check_graph(baseline)
    source = baseline["base"]["source_reference"]
    require(all(positives[source["case_id"]][key] == source[key] for key in
                ("fixture_sha256", "expected_result_sha256")), "Source reference drift")
    supplemental = []
    for file in manifest["supplemental_case_files"]:
        supplemental.extend(load(directory / file))
    counts = dict(Counter(case["component"] for case in supplemental))
    require(counts == manifest["counts"]["supplemental_by_component"], "Supplemental counts differ")
    cases = {case["case_id"]: case for case in corrections + supplemental}
    require(len(cases) == len(corrections) + len(supplemental), "Duplicate case id")
    with (directory / "traceability.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    clause_cases = {row["clause_id"]: set(row["case_ids"].split()) for row in rows}
    require(len(rows) == len(clause_cases) and all(ids and ids <= cases.keys() for ids in clause_cases.values()),
            "Duplicate, empty or dangling traceability row")
    for row in rows:
        binding = manifest["external_pins"][row["source"]]
        lines = (ancestry / binding["path"]).read_text(encoding="utf-8").splitlines()
        require(0 < int(row["first_line"]) <= int(row["last_line"]) <= len(lines), "Bad contract line range")
    for case_id, case in cases.items():
        require(set(case["clauses"]) == {key for key, ids in clause_cases.items() if case_id in ids},
                f"Traceability mismatch {case_id}")
        check_case_pin(case)
        require(case.get("expected") and case.get("rationale"), f"Missing expectation or rationale {case_id}")
        if case in supplemental:
            require(case["fixture"]["baseline_sha256"] == baseline["base_sha256"], f"Baseline drift {case_id}")
    print(f"Verified {len(corrections)} corrections and {len(supplemental)} supplemental cases, "
          f"{len(rows)} mapped contract clauses and {len(baseline['canonical_records'])} closed-record examples")
    print(f"Manifest SHA-256 {manifest_sha}")
    print(f"Packet SHA-256 {packet_sha}")


if __name__ == "__main__":
    verify(Path(__file__).resolve().parent, Path(sys.argv[1]).resolve() if len(sys.argv) == 2 else Path.cwd())

