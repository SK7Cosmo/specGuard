"""Run the preserved SQL oracles on the inspected v3 statement set."""

import hashlib
import re
import subprocess
import sys
import tempfile
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[2]
    fixture = root / "codex-evidence/review/sg05h_sqlite.py"
    expected = "1810846e1798872e6d36720251047b3747947c23f2622ef6cd552ded0743edb3"
    data = fixture.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("Unexpected historical fixture")
    source = data.decode()
    pins = {
        "storage.py": "a5db2515be5b2f80f51437d635f2a91ff1e6ea7a4ca6a56b308009f2a7b81615",
        "runner_store.py": "8641481ea469259d89366255a883d353449b5a4ddd89afe79854d95508e811ae",
    }
    for name, digest in pins.items():
        source = re.sub(
            r'("' + re.escape(name) + r'", ")[a-f0-9]{64}', r"\g<1>" + digest, source
        )
    source = source.replace(
        "ROOT = Path(__file__).resolve().parents[2]", f"ROOT = Path({str(root)!r})"
    )
    start = source.index("ddl = ast.literal_eval")
    end = source.index("def sql(", start)
    source = (
        source[:start]
        + """ddl = {}
for node in storage.body:
    if isinstance(node, ast.Assign) and node.targets[0].id in ("_RUNNER_SCHEMA_V2", "_RUNNER_ADDITIONS"):
        ddl.update(ast.literal_eval(node.value))


"""
        + source[end:]
    )
    for args in ("21, 21", "sampled, sampled", "clock[0], clock[0]"):
        source = source.replace(f'("one", {args})', f'("one", DIGEST, {args})')
    with tempfile.TemporaryDirectory() as tmp:
        script = Path(tmp) / "sg05h_raw_v3.py"
        script.write_text(source, encoding="utf-8")
        return subprocess.run(
            [sys.executable, "-I", "-S", "-B", str(script), "-v"],
            timeout=60,
            check=False,
        ).returncode


if __name__ == "__main__":
    raise SystemExit(main())
