"""Assemble the approved Local Engineering export as a Windows release ZIP."""

import argparse
import hashlib
import io
import json
import subprocess
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "release" / "windows"
SOURCE = "020595845de1eedf382e44678ba479716a1fe119"
VERSION = "0.1.0"
SAMPLE = "codex-evidence/implement/SG-SUB-04C"
ANALYTICS = "4cc83fb6a675bf6347f2b7066456e0064c1a387595a9b49859561255b51a8f8c"
SAMPLE_FILES = {
    "loan-api.bundle": "acddd9e4ecea7035ba3f35a8b30cf709dbd4018f8874483ec2691c180b89e891",
    "loan-api-specification.md": "b7466bc2f406e1ba82585b42de3f13146816f3f01532acaa57b4c66dbf0942ee",
}
POLYFILL = "frontend/out/_next/static/chunks/polyfills-42372ed130431b0a.js"
POLYFILL_SHA256 = "0973c1d64c88adc8e3c950410cb58b288f72118d5965b78049438deb8f2f9683"
# These packages are embedded in the Next.js 16.4.6 nomodule polyfill.
POLYFILL_LICENSES = {
    "core-js-3.38.1": "51aff0fa92ac49e01ce6ba0fed992b0a34f8afe15203dd5f38c43f9e88b0167b",
    "whatwg-fetch-3.0.0": "05a4adff1d99954f18ed2ef89d47b4567cdba599635ddbe9393a95b9d48b2643",
    "object-assign-4.1.1": "6fb9754611c20f6649f68805e8c990e83261f29316e29de9e6cedae607b8634c",
}


def digest(body):
    return hashlib.sha256(body).hexdigest()


def sources():
    prefixes = ("specguard", "scripts/__init__.py", "scripts/prepare_sample_audit.py",
                "pyproject.toml", "uv.lock", "frontend/package.json",
                "frontend/package-lock.json", *(f"{SAMPLE}/{name}" for name in SAMPLE_FILES))
    archive = subprocess.check_output(["git", "archive", SOURCE, *prefixes], cwd=ROOT)
    with tarfile.open(fileobj=io.BytesIO(archive)) as tree:
        return {file.name: tree.extractfile(file).read() for file in tree if file.isfile()}


def build_payload(built):
    files = sources()
    for name, expected in SAMPLE_FILES.items():
        body = files.pop(f"{SAMPLE}/{name}")
        if digest(body) != expected:
            raise ValueError(f"Unexpected bytes for {name}")
        files[f"samples/{name}"] = body
    for lock in ("frontend/package-lock.json", "specguard/_static/package-lock.json"):
        if (built / lock).read_bytes() != files[lock]:
            raise ValueError(f"Build directory has a different {lock}")
    for name in ("Setup.ps1", "Launch.ps1", "Common.ps1", "release_support.py",
                 "QUICKSTART.md", "THIRD-PARTY-NOTICES.md"):
        files[name] = (TEMPLATES / name).read_bytes()
    out = built / "frontend" / "out"
    for path in sorted(out.rglob("*")):
        relative = path.relative_to(out).as_posix()
        if path.is_file() and (relative.startswith("_next/static/") or relative in {
            "index.html", "development-analytics.html", "favicon.ico", "analytics/model-metrics.json"
        }):
            files[f"frontend/out/{relative}"] = path.read_bytes()
    for name in ("index.html", "development-analytics.html"):
        body = files[f"frontend/out/{name}"]
        if not body or b"/_next/static/" not in body:
            raise ValueError(f"Missing bundled assets in {name}")
    if digest(files["frontend/out/analytics/model-metrics.json"]) != ANALYTICS:
        raise ValueError("Expected the approved analytics snapshot")
    if POLYFILL not in files or digest(files[POLYFILL]) != POLYFILL_SHA256:
        raise ValueError("Expected the reviewed Next.js polyfill. Verify its contents and license inventory.")
    for package, expected in POLYFILL_LICENSES.items():
        name = f"licenses/{package}/LICENSE"
        body = (TEMPLATES / name).read_bytes()
        if digest(body) != expected:
            raise ValueError(f"Expected the exact upstream license bytes for {package}")
        files[name] = body

    parser_root = "specguard/_static"
    lock = json.loads(files[f"{parser_root}/package-lock.json"])
    for package, metadata in lock["packages"].items():
        if not package:
            continue
        root = built / parser_root / package
        installed = json.loads((root / "package.json").read_bytes())
        if installed["version"] != metadata["version"]:
            raise ValueError(f"Unexpected locked parser version for {package}")
        for path in sorted(root.rglob("*")):
            if path.is_file() and path.suffix != ".map":
                files[path.relative_to(built).as_posix()] = path.read_bytes()

    frontend_deps = built / "frontend" / "node_modules"
    for name, version, license_file in (
        ("next", "16.4.6", "license.md"), ("react", "19.3.1", "LICENSE"),
        ("react-dom", "19.3.1", "LICENSE"), ("@swc/helpers", "0.5.23", "LICENSE"),
    ):
        root = frontend_deps / name
        if json.loads((root / "package.json").read_bytes())["version"] != version:
            raise ValueError(f"Unexpected built frontend dependency: {name}")
        files[f"licenses/{name}/{license_file}"] = (root / license_file).read_bytes()
    next_root = frontend_deps / "next"
    for path in sorted((next_root / "dist" / "compiled").rglob("*")):
        if path.is_file() and path.name.lower().startswith(("license", "notice", "copying")):
            files[f"licenses/next/{path.relative_to(next_root).as_posix()}"] = path.read_bytes()
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("built_source", type=Path, help="clean pinned source with locked installs and Local export")
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    files = build_payload(args.built_source)
    manifest = {
        "version": VERSION,
        "tag_recommendation": f"v{VERSION}",
        "platform": "Windows x64",
        "application_source_commit": SOURCE,
        "packaging_task": "SG-SUB-08A.P1",
        "frontend_profile": "local",
        "analytics_sha256": ANALYTICS,
        "samples": {
            "order_export": {"commit": "40ba8c18d9167b4b1bec4656aa80cc0afb20cbff",
                             "report_origin": "authored fixture"},
            "loan_api": {"commit": "3c04a45b9afe098b45c3ca04a758270be8013997",
                         "tree": "fc20624f3555aeccc17b4f3d395618b9ecf89709",
                         "lock_sha256": "20207ea3ba231bb5b0c0aeb5055e4dc17339670ebccf3bdffdf82e3e0b11ab18",
                         "input_sha256": SAMPLE_FILES},
        },
        "files": {name: {"bytes": len(body), "sha256": digest(body)}
                  for name, body in sorted(files.items())},
    }
    files["release-manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    args.destination.mkdir(parents=True, exist_ok=True)
    stem = f"SpecGuard-{VERSION}-windows-x64"
    output = args.destination / f"{stem}.zip"
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, body in sorted(files.items()):
            member = zipfile.ZipInfo(f"{stem}/{name}", date_time=(2026, 12, 17, 0, 0, 0))
            archive.writestr(member, body, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    checksum = f"{digest(output.read_bytes())}  {output.name}\n"
    output.with_suffix(".zip.sha256").write_text(checksum, encoding="ascii", newline="\n")
    print(f"{output} ({output.stat().st_size} bytes)\n{checksum}", end="")


if __name__ == "__main__":
    main()
