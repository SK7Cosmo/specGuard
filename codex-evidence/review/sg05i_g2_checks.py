"""Independent synthetic reference checks. Imports no SpecGuard modules."""

import ast
import hashlib
import json
import re
import subprocess
import tempfile
from collections import Counter
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree

import yaml


ROOT = Path(__file__).resolve().parents[2]
PYTHON = b"""from fastapi import APIRouter
router = APIRouter()

@router.get("/raise-name")
def raise_name():
    raise NotImplementedError

@router.get("/raise-call")
def raise_call():
    raise NotImplementedError()

@router.get("/pass")
def empty():
    pass

@router.get("/ellipsis")
def ellipsis():
    ...

@router.get("/marked")
def marked():
    return {"ready": True}  # specguard:sample

@router.get("/unmarked")
def unmarked():
    return {"ready": True}

@router.get("/service")
def service():
    return load_result()  # specguard:sample

def helper():
    pass
"""
REACT = """import React from "react";
const empty = () => {};
const unbound = () => {};
const wired = () => { save(); };
export default function Page() {
  return <><p>café SG-R009 SG-R009-AC01 SG-R009-AC SG-R009x sg-r009</p>
    <button onClick={() => {}}>inline</button>
    <button onClick={empty}>attached</button>
    <button onClick={wired}>wired</button>
    <button>inactive</button></>;
}
""".encode("utf-8")
MARKDOWN = b"## SG-R009\r\nTrace references.\r\n### SG-R009-AC01\r\nRetain exact IDs.  \r\n"
YAML = (
    b"schema_version: 1\r\nrequirements:\r\n  - id: SG-R009\r\n"
    b"    acceptance_criteria:\r\n      - id: SG-R009-AC01\r\n"
    b"        expected: Retain exact IDs.\r\n"
    b"    feature: Static Traceability\r\n    type: functional\r\n"
    b"    description: Trace references.\r\n    priority: P0\r\n"
    b"    verification_method: static_analysis\r\n    sources: []\r\n    depends_on: []\r\n"
)
JUNIT = (
    b'<testsuite tests="4" failures="1" errors="1" skipped="1">'
    b'<testcase name="good"/><testcase name="bad"><failure/></testcase>'
    b'<testcase name="broken"><error/></testcase>'
    b'<testcase name="skip"><skipped/></testcase></testsuite>'
)
# Negative report fixtures are constant bytes. They are never submitted to an XML parser.
FORBIDDEN_XML = (
    b'<!DOCTYPE testsuite SYSTEM "file:///specguard-fixture-sentinel"><testsuite/>',
    b'<!DOCTYPE testsuite SYSTEM "https://specguard-fixture.invalid/"><testsuite/>',
    b'<!DOCTYPE testsuite [<!ENTITY mark "fixture-marker">]><testsuite>&mark;</testsuite>',
)
PINS = {
    "a": {"commit": "f77add7c30c2ddf5028e9d2e6a10d97c794cfb58",
          "tree": "b71a7a98260348c1ecf9da658221afdb5f1cf7c1"},
    "b": {"commit": "591f453d4dd904bac12613db67327ac86686ce81",
          "tree": "662fb6c8fa2a76e0cf8469a89a271fd59fb2cf02"},
    "mixed": {"commit": "070eea28a82846e9d0ce12921947c493325e9b77",
              "tree": "d92c6c8a65bb126119f3ec2d96e7195cf3316502"},
    "unsupported": {"commit": "2e563c937f03b82a536ff91cdafcb578d66d7686",
                    "tree": "81dea10c2a4238943e46ea1b785ff5feeee3b123"},
}


def git_pin(files, workdir, parent=None):
    """Hash only in-memory Git objects and cross-check with Git's object hasher."""
    def oid(kind, content):
        framed = f"{kind} {len(content)}\0".encode() + content
        expected = hashlib.sha1(framed).hexdigest()
        observed = subprocess.check_output(
            ["git", "hash-object", "-t", kind, "--stdin"], input=content, cwd=workdir
        ).decode().strip()
        assert expected == observed
        return bytes.fromhex(expected)

    paths = {}
    for path, content in files.items():
        branch = paths
        *parents, name = path.split("/")
        for directory in parents:
            branch = branch.setdefault(directory, {})
        branch[name] = content

    def tree(branch):
        entries = []
        keys = sorted(branch, key=lambda name: name + ("/" if isinstance(branch[name], dict) else ""))
        for name in keys:
            value = branch[name]
            directory = isinstance(value, dict)
            mode = b"40000" if directory else b"100644"
            child = tree(value) if directory else oid("blob", value)
            entries.append(mode + b" " + name.encode() + b"\0" + child)
        return oid("tree", b"".join(entries))

    root_tree = tree(paths).hex()
    ancestry = f"parent {parent}\n" if parent else ""
    actor = "SpecGuard Fixture <fixture@example.invalid> 0 +0000"
    commit = f"tree {root_tree}\n{ancestry}author {actor}\ncommitter {actor}\n\nG2 fixture\n"
    return {"commit": oid("commit", commit.encode()).hex(), "tree": root_tree}


def check_d02():
    integers = [(n, "accept" if n <= 100 else "reject") for n in (99, 100, 101)]
    decimals = [
        (n, "accept" if Decimal(n) > Decimal("2.50") else "reject")
        for n in ("2.49", "2.50", "2.51")
    ]
    combined = [(n, "accept" if 2 <= n < 4 else "reject") for n in (1, 2, 3, 4, 5)]
    assert integers == [(99, "accept"), (100, "accept"), (101, "reject")]
    assert decimals == [("2.49", "reject"), ("2.50", "reject"), ("2.51", "accept")]
    assert combined == [(1, "reject"), (2, "accept"), (3, "accept"), (4, "reject"), (5, "reject")]
    assert set((False, True)) - {False, True} == set()
    assert not any(4 < n < 5 for n in range(3, 7))
    fields = {
        "tier": {"example": "basic", "domain": ["basic", "plus"], "outside": "gold"},
        "region": {"example": "west", "domain": ["west", "east"], "outside": "south"},
    }
    for field in fields.values():
        assert field["example"] in field["domain"] and field["outside"] not in field["domain"]
        assert not isinstance(1, str)
    return {
        "numeric_rows": integers + decimals + combined,
        "named_field_controls": fields,
        "field_conditions": ["valid", "missing", "wrong-type", "out-of-domain"],
        "withhold": ["optional missing", "full Boolean out-of-domain", "empty domain",
                     "contradiction", "conflicting outcome for identical setup",
                     "undeclared transition", "prose-only failure", "absent failure outcome"],
        "workflow_oracle": {"review/pay/paid": "accepted", "draft/pay/paid": "rejected",
                            "queued/ship/shipped": "rejected", "packed/ship/shipped": "accepted"},
        "documented_failure": {"trigger": "gateway-timeout", "outcome": "retry available"},
        "required_rule_revisions": ["SG-R024-AC01", "SG-R025-AC01", "SG-R026-AC01", "SG-R026-AC02"],
        "revision_negative": "An A-bound rule cannot authorize a B draft",
    }


def check_d06():
    marker = b"SG-R009-AC01"
    assert MARKDOWN[35:47] == marker
    assert YAML[89:101] == marker
    assert MARKDOWN.endswith(b"  \r\n") and YAML.count(b"\r\n") == 13
    assert yaml.safe_load(YAML)["requirements"][0]["acceptance_criteria"] == [
        {"id": "SG-R009-AC01", "expected": "Retain exact IDs."}
    ]
    duplicate = yaml.compose("schema_version: 1\nschema_version: 1\n", Loader=yaml.SafeLoader)
    assert [key.value for key, _ in duplicate.value] == ["schema_version", "schema_version"]
    try:
        b"\xff".decode("utf-8")
    except UnicodeDecodeError:
        pass
    else:
        raise AssertionError("Invalid UTF-8 was accepted")
    observed = {
        c.attrib["name"]: (c[0].tag if len(c) else "passed")
        for c in ElementTree.fromstring(JUNIT)
    }
    assert observed == {"good": "passed", "bad": "failure", "broken": "error", "skip": "skipped"}
    try:
        ElementTree.fromstring(JUNIT[:-1])
    except ElementTree.ParseError:
        pass
    else:
        raise AssertionError("Truncated XML parsed successfully")
    assert all(b"<!DOCTYPE" in raw for raw in FORBIDDEN_XML)
    assert all(
        needle in raw for needle, raw in zip(
            (b"file:///", b"https://", b"<!ENTITY"), FORBIDDEN_XML, strict=True
        )
    )
    return {
        "criterion_byte_slices": {"markdown": [35, 47], "yaml": [89, 101]},
        "fixture_sha256": {name: hashlib.sha256(raw).hexdigest() for name, raw in
                           (("markdown", MARKDOWN), ("yaml", YAML), ("junit", JUNIT))},
        "junit_outcomes": {"good": "passed", "bad": "failed", "broken": "error", "skip": "skipped"},
        "forbidden_fixture_classes": ["local external", "network external", "entity expansion"],
        "reference_negatives": ["invalid UTF-8", "duplicate YAML key shape", "truncated XML"],
    }


def check_d07():
    syntax = ast.parse(PYTHON, filename="api.py")
    by_name = {node.name: node for node in syntax.body if isinstance(node, ast.FunctionDef)}
    line_numbers = {name: item.lineno for name, item in by_name.items()}
    assert line_numbers == {
        "raise_name": 5, "raise_call": 9, "empty": 13, "ellipsis": 17,
        "marked": 21, "unmarked": 25, "service": 29, "helper": 32,
    }
    assert all(by_name[name].decorator_list for name in ("raise_name", "raise_call", "empty", "ellipsis"))
    assert not by_name["helper"].decorator_list
    assert isinstance(by_name["marked"].body[0].value, ast.Dict)
    assert isinstance(by_name["service"].body[0].value, ast.Call)
    assert REACT.splitlines()[5].split(b"</p>")[0].endswith(
        b"SG-R009 SG-R009-AC01 SG-R009-AC SG-R009x sg-r009"
    )
    assert REACT[163:170] == b"SG-R009" and REACT[171:183] == b"SG-R009-AC01"
    assert (b"\n" + REACT)[164:171] == b"SG-R009"
    assert b"onClick={() => {}}>inline" in REACT and b"onClick={empty}>attached" in REACT
    assert b"onClick={wired}>wired" in REACT and b"<button>inactive" in REACT
    assert REACT.count(b"unbound") == 1
    return {
        "source_function_lines": line_numbers,
        "backend_candidates": ["raise_name", "raise_call", "empty", "ellipsis"],
        "marked_literal_candidates": ["marked"],
        "frontend_candidates": ["inline", "attached"],
        "token_byte_slices_a": [[163, 170], [171, 183]],
        "token_byte_slices_b": [[164, 171], [172, 184]],
        "scope_oracle": ["supported", "partial with unsupported notice", "unsupported with diagnostics"],
    }


def check_traceability():
    catalog = yaml.safe_load((ROOT / "docs/REQUIREMENTS.yaml").read_text(encoding="utf-8"))
    plan = (ROOT / "docs/TEST_PLAN.md").read_text(encoding="utf-8")
    matrix = (ROOT / "docs/design/SG-05I-G1-p0-gap-matrix.md").read_text(encoding="utf-8")
    register = (ROOT / "docs/adr/SG-03D-m3-mandatory-conditions.md").read_text(encoding="utf-8")
    p0 = [row for row in catalog["requirements"] if row["priority"] == "P0"]
    catalog_ids = [ac["id"] for row in p0 for ac in row["acceptance_criteria"]]
    plan_ids = re.findall(r"^\| (SG-R\d{3}-AC\d{2}) \|", plan.split("## P0 acceptance cases")[1].split("## P1")[0], re.M)
    matrix_ids = re.findall(r"^\| (SG-R\d{3}-AC\d{2}) \|", matrix, re.M)
    scenarios = [f"MVP-{n:02d}" for n in range(1, 6)]
    for source in (plan, matrix):
        assert re.findall(r"^\| (MVP-\d{2}) \|", source, re.M) == scenarios
    assert len(p0) == 39 and len(catalog_ids) == len(set(catalog_ids)) == 53
    assert Counter(catalog_ids) == Counter(matrix_ids) and plan_ids == matrix_ids
    gates = re.findall(r"^\| (D\d{2}) [^|]+\|.*?\| OPEN \|", register, re.M)
    assert gates == [f"D{n:02d}" for n in range(1, 13)]
    return {"requirements": len(p0), "cases": len(matrix_ids), "scenarios": scenarios, "open_gates": gates}


def inspect_workspace_calls():
    workspace = ast.parse((ROOT / "specguard/workspace.py").read_text(encoding="utf-8"))
    analyzer = ast.parse((ROOT / "specguard/static_analysis.py").read_text(encoding="utf-8"))
    call, = (node for node in ast.walk(workspace) if isinstance(node, ast.Call)
             and isinstance(node.func, ast.Name) and node.func.id == "analyze_staged_snapshot")
    function = next(node for node in analyzer.body if isinstance(node, ast.FunctionDef)
                    and node.name == "analyze_staged_snapshot")
    defaults = dict(zip((arg.arg for arg in function.args.kwonlyargs), function.args.kw_defaults))
    assert not call.keywords and len(call.args) == 1 and ast.literal_eval(defaults["node"]) is None
    ingest, = (node for node in ast.walk(workspace) if isinstance(node, ast.Call)
               and isinstance(node.func, ast.Attribute) and node.func.attr == "import_report")
    assert ast.unparse(ingest.args[0]) == "row.context.baseline"
    assert ast.unparse(next(item.value for item in ingest.keywords if item.arg == "source")) == "source"
    return {"typescript_configured_by_controlled_workspace": False,
            "workspace_report_baseline_argument": "row.context.baseline",
            "workspace_report_source_argument": "source"}


def main():
    rule_expectations = check_d02()
    files = {
        "api.py": PYTHON, "app/page.jsx": REACT, "pages/index.jsx": REACT,
        "test_api.py": b"def test_export():\n    assert 'records' in result\n",
        "tests/page.test.js": b"test('export', () => { expect(result).toHaveProperty('records'); });\n",
        "spec.md": MARKDOWN, "spec.yaml": YAML,
        "rule-expectations.json": json.dumps(rule_expectations, sort_keys=True).encode(),
    }
    with tempfile.TemporaryDirectory(prefix="sg05i-g2-reference-") as scratch:
        first = git_pin(files, scratch)
        moved = git_pin(files | {"app/page.jsx": b"\n" + REACT,
                                 "spec.md": MARKDOWN.replace(b"Retain", b"Preserve")}, scratch, first["commit"])
        mixed = git_pin(files | {"outside.go": b"package fixture\n"}, scratch, first["commit"])
        unsupported = git_pin({"outside.go": b"package fixture\n"}, scratch)
    pins = {"a": first, "b": moved, "mixed": mixed, "unsupported": unsupported}
    assert pins == PINS
    print(json.dumps({"fixture_git_pins": pins, "D02": rule_expectations, "D06": check_d06(),
                      "D07": check_d07(), "source_review": inspect_workspace_calls(),
                      "traceability": check_traceability()}, indent=2))


if __name__ == "__main__":
    main()
