"""Check the Windows notice remediation independently of the package builder."""

import argparse
import hashlib
import json
import zipfile
from pathlib import Path

BASELINE_SHA256 = "a4912f7a6165cedc2fff3c286c28b70b974820328dc43155be4ce0be1200fcf3"
NEW_LICENSES = {
    "licenses/core-js-3.38.1/LICENSE": "51aff0fa92ac49e01ce6ba0fed992b0a34f8afe15203dd5f38c43f9e88b0167b",
    "licenses/whatwg-fetch-3.0.0/LICENSE": "05a4adff1d99954f18ed2ef89d47b4567cdba599635ddbe9393a95b9d48b2643",
    "licenses/object-assign-4.1.1/LICENSE": "6fb9754611c20f6649f68805e8c990e83261f29316e29de9e6cedae607b8634c",
    "licenses/@swc/helpers/LICENSE": "d96eba1f1881334d50ffc144276dfa98e147a415e7c591ecdfcb81680361dc91",
}


def sha256(body):
    return hashlib.sha256(body).hexdigest()


def read_candidate(path):
    digest = sha256(path.read_bytes())
    assert path.with_suffix(".zip.sha256").read_text(encoding="ascii").split() == [digest, path.name]
    prefix = f"{path.stem}/"
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None
        names = archive.namelist()
        assert len(set(name.casefold() for name in names)) == len(names)
        assert all(name.startswith(prefix) for name in names)
        files = {name.removeprefix(prefix): archive.read(name) for name in names}
    manifest = json.loads(files.pop("release-manifest.json"))
    assert manifest.pop("files") == {
        name: {"bytes": len(body), "sha256": sha256(body)} for name, body in files.items()
    }
    return files, manifest, digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    old_files, old_manifest, old_digest = read_candidate(args.baseline)
    new_files, new_manifest, new_digest = read_candidate(args.candidate)

    assert old_digest == BASELINE_SHA256
    assert new_digest != old_digest
    assert old_manifest.pop("packaging_task") == "SG-SUB-08A"
    assert new_manifest.pop("packaging_task") == "SG-SUB-08A.P1"
    assert old_manifest == new_manifest
    assert len(old_files) == 450 and len(new_files) == 454
    assert set(new_files) - set(old_files) == set(NEW_LICENSES)
    assert not set(old_files) - set(new_files)
    changed = [name for name, body in old_files.items() if new_files[name] != body]
    assert changed == ["THIRD-PARTY-NOTICES.md"], changed
    for path, expected in NEW_LICENSES.items():
        assert sha256(new_files[path]) == expected, path
        assert path.removesuffix("LICENSE").encode("ascii") in new_files["THIRD-PARTY-NOTICES.md"]

    print(json.dumps({
        "bytes": args.candidate.stat().st_size,
        "sha256": new_digest,
        "manifest_entries": len(new_files),
        "identity": new_manifest,
        "unchanged_payload_entries": len(old_files) - len(changed),
        "changed_payload_entries": changed,
        "added_license_entries": NEW_LICENSES,
        "removed_entries": [],
    }, indent=2))


if __name__ == "__main__":
    main()
