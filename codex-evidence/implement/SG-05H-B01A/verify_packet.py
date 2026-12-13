"""Verify the SG-05H-B01A evidence packet without importing SpecGuard."""

import csv
import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def embedded_digest(value):
    return digest(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii"))


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"Duplicate JSON key {key}")
        result[key] = value
    return result


def load_json(name):
    return json.loads((ROOT / name).read_bytes(), object_pairs_hook=unique_object)


def index(rows, field):
    result = {row[field]: row for row in rows}
    require(len(result) == len(rows), f"Duplicate {field}")
    return result


def verified_inventory():
    manifest_raw = (ROOT / "MANIFEST.json").read_bytes()
    inventory_raw = (ROOT / "SHA256SUMS").read_bytes()
    manifest = load_json("MANIFEST.json")
    inventory = {}
    for line in inventory_raw.decode("ascii").splitlines():
        match = re.fullmatch(r"([a-f0-9]{64})  ([A-Za-z0-9_.-]+)", line)
        require(match is not None, f"Malformed inventory row {line}")
        sha256, name = match.groups()
        require(name not in ("SHA256SUMS", ".", "..") and name not in inventory, f"Invalid inventory name {name}")
        inventory[name] = sha256
    require(set(inventory) | {"SHA256SUMS"} == {p.name for p in ROOT.iterdir()}, "Unlisted or missing packet path")
    require(manifest["files"] | {"MANIFEST.json": digest(manifest_raw)} == inventory, "Manifest and inventory differ")
    for name, expected in inventory.items():
        require(digest((ROOT / name).read_bytes()) == expected, f"File digest mismatch {name}")
    return manifest, digest(manifest_raw), digest(inventory_raw)


def verify_cases(manifest):
    positive = load_json("positives.json")
    denial = load_json("denials.json")
    cases = index(positive + denial, "case_id")
    results = index(load_json("expected-results.json"), "case_id")
    objects = index(load_json("bytes.json"), "sha256")
    require(cases.keys() == results.keys(), "Expected results do not match case IDs")
    require(manifest["counts"] == {"positive": len(positive), "denial": len(denial), "byte_objects": len(objects)},
            "Manifest counts differ")

    resolving = set()

    @lru_cache(maxsize=None)
    def materialize(sha256):
        require(sha256 not in resolving, f"Cyclic byte recipe {sha256}")
        resolving.add(sha256)
        item = objects[sha256]
        encoding = set(item) - {"sha256", "size"}
        if encoding == {"hex"}:
            raw = bytes.fromhex(item["hex"])
        elif encoding == {"concat"}:
            raw = b"".join(materialize(child) for child in item["concat"])
        elif encoding == {"repeat", "count"}:
            unit = bytes.fromhex(item["repeat"])
            require(len(unit) == 1 and item["count"] > 0, f"Malformed repeat {sha256}")
            raw = unit * item["count"]
        else:
            raise ValueError(f"Unknown byte encoding {sha256}")
        resolving.remove(sha256)
        require(len(raw) == item["size"] and digest(raw) == sha256, f"Byte object mismatch {sha256}")
        return raw

    def verify_byte_refs(value):
        # Byte references carry explicit names. Semantic digests such as the
        # declared protocol digest or the source digest can be fixture inputs
        # even when no item with that identity is intended to exist.
        if isinstance(value, dict):
            for key, child in value.items():
                if key.endswith("bytes_sha256") or key == "inspected_stream_sha256":
                    materialize(child)
                else:
                    verify_byte_refs(child)
        elif isinstance(value, list):
            for item in value:
                verify_byte_refs(item)

    for sha256 in objects:
        materialize(sha256)

    clauses = {}
    with (ROOT / "traceability.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            key = row["clause_id"]
            require(key not in clauses and row["source"] in ("R04G.1", "R04C.1"), f"Invalid clause {key}")
            require(1 <= int(row["start_line"]) <= int(row["end_line"]), f"Invalid clause lines {key}")
            clauses[key] = set(row["case_ids"].split())

    positive_ids = {row["case_id"] for row in positive}
    for case_id, case in cases.items():
        fixture = case["fixture"]
        result = results[case_id]["result"]
        is_positive = case_id in positive_ids
        require(re.fullmatch(rf"B01A-{'P' if is_positive else 'D'}-[A-Z0-9-]+", case_id) is not None,
                f"Invalid case ID {case_id}")
        require(case["rationale"] and case["clauses"], f"Missing derivation for {case_id}")
        require(set(case["clauses"]) == {key for key, ids in clauses.items() if case_id in ids},
                f"Trace mismatch for {case_id}")
        require(set(case["clauses"]) <= clauses.keys(), f"Unknown clause for {case_id}")
        require(embedded_digest(fixture) == case["fixture_sha256"], f"Fixture digest mismatch {case_id}")
        require(embedded_digest(result) == case["expected_result_sha256"] == results[case_id]["sha256"],
                f"Result digest mismatch {case_id}")
        require((result["disposition"] == "accept_at_named_boundary") == is_positive, f"Polarity mismatch {case_id}")
        require(all(result.get(key) for key in ("side_effects", "diagnostic_expectation", "disclosure_expectation")),
                f"Missing effect, diagnostic or disclosure expectation {case_id}")
        if not is_positive:
            require(result["wire_rejection_bytes"] is None and result["rejected_bytes_discarded"],
                    f"Unexpected wire error or retained rejection {case_id}")

        if "prefix" in fixture:
            prefix = fixture["prefix"]
            parent = cases[prefix["case_id"]]["fixture"]
            require(prefix["case_id"] in positive_ids and "prefix" not in parent
                    and 0 <= prefix["event_count"] <= len(parent["events"]), f"Invalid prefix for {case_id}")
        verify_byte_refs(fixture)
        verify_byte_refs(result)
        for event in fixture["events"]:
            if "synthetic_event" in event:
                require(set(event) == {"synthetic_event"} and event["synthetic_event"], f"Invalid event {case_id}")
            else:
                require(event["direction"] in ("host", "agent"), f"Invalid direction {case_id}")
                sizes = event["deliver_sizes"]
                require(all(type(size) is int and size > 0 for size in sizes)
                        and sum(sizes) == len(materialize(event["raw_bytes_sha256"])), f"Invalid fragments {case_id}")

    require(all(ids <= cases.keys() for ids in clauses.values()), "Trace includes an unknown case")


if __name__ == "__main__":
    manifests, manifest_sha256, packet_sha256 = verified_inventory()
    verify_cases(manifests)
    print(f"Validated {manifests['counts']}")
    print(f"Manifest SHA-256 {manifest_sha256}")
    print(f"Packet SHA-256 {packet_sha256}")

