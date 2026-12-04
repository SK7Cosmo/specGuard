"""Check the frozen G8 evidence joins and separately built static profiles."""

import argparse
import csv
import json
import re
from collections import Counter
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "codex-evidence"
IMPLEMENT = EVIDENCE / "implement"
REVIEW_CONTRACT = EVIDENCE / "implement/SG-05I-G8F-handoff-contract.json"
CASE_RESULTS = "SG-05I-G8-case-results.csv"
RESULT_COLUMNS = ["id", "build_observation", "replay", "actual_or_remaining"]
# Reviewed separately from the candidate input. See SG-05I-G8C and SG-05I-G8F2.
REVIEWED_CONTRACT_SHA256 = (
    "45ecaa3c7100c9c89b8955baf4ecbf8b6cea9290c0aaae0a077ad15108141b7e"
)
REVIEWED_RESULTS_SHA256 = (
    "13c63b1718104349f173cb500193264667a0626771cbdc3b740738553d98f7aa"
)


def read_rows(name):
    with (IMPLEMENT / name).open(encoding="utf-8", newline="") as source:
        reader = csv.DictReader(source)
        if name == CASE_RESULTS:
            assert reader.fieldnames == RESULT_COLUMNS, "Unexpected result columns."
        return list(reader)


def normalized_digest(path):
    return sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def verify_updates(updates, results):
    receipts = {}
    for case_id, update in updates.items():
        row = results[case_id]
        assert row["replay"] == update["replay"], case_id
        filename = update.get("receipt")
        if filename:
            if filename not in receipts:
                source = IMPLEMENT / filename
                assert source.is_file(), filename
                assert normalized_digest(source) == update["receipt_sha256"], filename
                receipts[filename] = json.loads(source.read_bytes())
            assert case_id in receipts[filename]["candidate_case_ids"], case_id


def verify_manifest():
    if not __debug__:
        raise RuntimeError("Handoff verification requires enabled assertions.")
    contract_bytes = REVIEW_CONTRACT.read_bytes()
    assert sha256(contract_bytes).hexdigest() == REVIEWED_CONTRACT_SHA256, (
        "Handoff contract differs from the independently reviewed contract."
    )
    contract = json.loads(contract_bytes)
    assert contract["schema_version"] == 1
    for filename, expected in contract["original_input_sha256"].items():
        source = ROOT / filename
        assert normalized_digest(source) == expected, filename
    for filename, expected in contract["independent_review_bytes_sha256"].items():
        assert sha256((ROOT / filename).read_bytes()).hexdigest() == expected, filename
    for filename, expected in contract["candidate_sha256"].items():
        # The preserved contract pins the historical G8F verifier. This verifier
        # is the trust root for that contract and is reviewed separately.
        if ROOT / filename == Path(__file__).resolve():
            continue
        assert normalized_digest(ROOT / filename) == expected, filename

    frozen = json.loads((IMPLEMENT / "SG-05I-G8-fixture-oracles.json").read_bytes())
    assert frozen["offline_scenarios"] == contract["offline_scenarios"], (
        "Offline scenario oracle differs from the reviewed expectation."
    )
    for filename, expected in frozen["text_sha256"].items():
        expected = contract["candidate_sha256"].get(filename, expected)
        assert normalized_digest(ROOT / filename) == expected, filename
    g7_name = "SG-05I-G7-fixture-manifest.csv"
    g7_key = f"codex-evidence/implement/{g7_name}"
    assert (
        normalized_digest(IMPLEMENT / g7_name)
        == contract["original_input_sha256"][g7_key]
    )

    g7 = read_rows(g7_name)
    results = read_rows(CASE_RESULTS)
    ids = [row["id"] for row in results]
    assert len(set(ids)) == 58 and ids == [row["id"] for row in g7]
    local_ids = {row["id"] for row in g7 if row["tracks"] == "local"}
    partial = set(contract["reviewed_partial_criteria"])
    updates = contract["evidence_updates"]
    assert partial <= local_ids and updates.keys() <= local_ids
    promoted = {case_id for case_id, update in updates.items() if "receipt" in update}
    assert promoted <= partial
    retained = [
        [row["id"], row["replay"]] for row in results if row["id"] not in updates
    ]
    assert (
        sha256(json.dumps(retained, separators=(",", ":")).encode()).hexdigest()
        == contract["retained_replay_sha256"]
    ), "A preserved case points at different evidence."
    local = Counter()
    external = Counter()
    for case, result in zip(g7, results, strict=True):
        assert case["status"] == "pending", case["id"]
        assert result["replay"] and result["actual_or_remaining"], result["id"]
        for replay in result["replay"].split("; "):
            filename, _, function = replay.partition("::")
            source = ROOT / filename
            assert source.is_file(), replay
            if function:
                assert f"def {function}(" in source.read_text(encoding="utf-8"), replay
        category = "scenario" if case["id"].startswith("MVP-") else "criterion"
        if case["tracks"] == "local":
            disposition = "partial" if case["id"] in partial - promoted else "observed"
            assert result["build_observation"] == disposition, case["id"]
            local[(category, disposition)] += 1
        else:
            assert result["build_observation"] == "external-blocked", case["id"]
            external[(case["tracks"], category)] += 1
    assert sum(n for (kind, _), n in local.items() if kind == "criterion") == 40
    assert sum(n for (kind, _), n in local.items() if kind == "scenario") == 3
    assert external == {
        ("local https", "criterion"): 7,
        ("local https", "scenario"): 1,
        ("runner", "criterion"): 6,
        ("runner", "scenario"): 1,
    }
    verify_updates(updates, {row["id"]: row for row in results})
    # This column is a published result or remaining obligation, not free text
    # commentary. Bind its exact reviewed value alongside status and provenance.
    authoritative = json.dumps(results, sort_keys=True, separators=(",", ":"))
    assert (
        sha256(authoritative.encode("ascii")).hexdigest() == REVIEWED_RESULTS_SHA256
    ), "Published result or remaining obligation differs from the reviewed matrix."
    print(
        f"58 unchanged case identities. Local observations {dict(local)}. External obligations {dict(external)}."
    )


class StaticResources(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paths = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "script" and "src" in attrs:
            self.paths.append(attrs["src"])
        if tag == "link" and attrs.get("rel") in {"preload", "stylesheet"}:
            self.paths.append(attrs["href"])


def fixture_identifiers(value):
    if isinstance(value, dict):
        for item in value.values():
            yield from fixture_identifiers(item)
    elif isinstance(value, list):
        for item in value:
            yield from fixture_identifiers(item)
    elif isinstance(value, str) and re.fullmatch(
        r"(?:operator-)?(?:[0-9a-f]{32}|[0-9a-f]{40}|[0-9a-f]{64})", value
    ):
        yield value.encode("ascii")


def verify_exports():
    canonical = (EVIDENCE / "models/MODEL_METRICS.json").read_bytes()
    assert (
        ROOT / "frontend/public/analytics/model-metrics.json"
    ).read_bytes() == canonical
    with (EVIDENCE / "models/MODEL_USAGE.csv").open(
        encoding="utf-8", newline=""
    ) as source:
        private = {
            row[key].encode("utf-8")
            for row in csv.DictReader(source)
            for key in ("session_id", "execution_id")
            if len(row[key]) > 10
        }
    contract = json.loads(REVIEW_CONTRACT.read_bytes())
    receipts = {
        update["receipt"]
        for update in contract["evidence_updates"].values()
        if "receipt" in update
    }
    for receipt in receipts:
        private.update(
            fixture_identifiers(json.loads((IMPLEMENT / receipt).read_bytes()))
        )
    protected = (
        b"/api/v1/session",
        b"/api/v1/workflow",
        b"x-specguard-bootstrap",
        b"sg_session_",
        b"groq_api_key",
        b"qemu-system",
    )
    for profile in ("out", "out-controlled", "out-hosted"):
        root = ROOT / "frontend" / profile
        files = sorted(path for path in root.rglob("*") if path.is_file())
        index = (root / "index.html").read_text(encoding="utf-8")
        resources = StaticResources()
        resources.feed(index)
        assert resources.paths, profile
        for resource in resources.paths:
            url = urlsplit(resource)
            assert (
                not url.scheme
                and not url.netloc
                and url.path.startswith("/_next/static/")
            ), resource
            assert (root / url.path.removeprefix("/")).is_file(), resource
        assert (root / "analytics/model-metrics.json").read_bytes() == canonical, (
            profile
        )
        emitted = [path.read_bytes() for path in files]
        if profile == "out":
            assert all(
                any(marker in body.lower() for body in emitted)
                for marker in protected[:3]
            )
        if profile == "out-hosted":
            assert "Hosted Demo" in index and "Codex development activity" in index
            assert list(root.rglob("*.json")) == [root / "analytics/model-metrics.json"]
            for file, body in zip(files, emitted, strict=True):
                assert file.suffix in {".css", ".html", ".js", ".json"}, file.name
                assert not any(marker in body.lower() for marker in protected), (
                    file.name
                )
                assert not any(marker in body for marker in private), file.name
        print(
            f"{profile}: {len(files)} files, {len(set(resources.paths))} resolved index resources."
        )
    print(
        f"Hosted Demo: zero matches for {len(private) + len(protected)} protected markers."
    )
    print(f"Synchronized metrics SHA-256 {sha256(canonical).hexdigest()}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exports", action="store_true")
    args = parser.parse_args()
    verify_manifest()
    if args.exports:
        verify_exports()


if __name__ == "__main__":
    main()
