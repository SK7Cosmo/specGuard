"""Read-only document checks and inert arithmetic for the R04C author review."""

import hashlib
import re
import struct
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit


root = Path(sys.argv[1]).resolve()
phase = root / "codex-evidence/debug-improve"
adr = root / "docs/adr"
contract_path = adr / "SG-P06-R04C-runner-contract.md"
report_path = phase / "SG-P06-R04C.md"
contract = contract_path.read_text(encoding="utf-8")
report = report_path.read_text(encoding="utf-8")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(relative_path):
    return (root / relative_path).read_text(encoding="utf-8")


def table_ids(document, prefix):
    return re.findall(rf"^\| ({prefix}\d+)(?=[ ·])", document, re.MULTILINE)


def heading_ids(path):
    headings = re.findall(r"^#{1,6} (.+)$", path.read_text(encoding="utf-8"), re.MULTILINE)
    return {
        re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-")
        for title in headings
    }


def check_links(path, lines):
    count = 0
    for url in re.findall(r"\]\(([^()\s]+)\)", lines):
        parts = urlsplit(url)
        if parts.scheme or parts.netloc:
            continue
        resolved = path.parent / unquote(parts.path) if parts.path else path
        assert resolved.is_file(), (path, url)
        if parts.fragment:
            assert unquote(parts.fragment) in heading_ids(resolved), (path, url)
        count += 1
    return count


review = (phase / "SG-P06-R04B.md").read_text(encoding="utf-8")
findings = [f"F{i:02}" for i in range(1, 12)]
assert table_ids(review, "F") == table_ids(report, "F") == findings
for index, finding in enumerate(findings):
    severity = "P1" if index < 9 else "P2"
    original = next(line for line in review.splitlines() if line.startswith(f"| {finding} "))
    disposition = next(line for line in report.splitlines() if line.startswith(f"| {finding} "))
    assert f"| {severity}" in original and f"· {severity}" in disposition, finding
    assert len(disposition.split(" | ")) == 7, finding
print("C1: 11 severity-matched findings with complete disposition columns.")

documents = (contract_path, report_path)
links = sum(check_links(path, path.read_text(encoding="utf-8")) for path in documents)
for relative in ("PLANS.md", "docs/adr/README.md", "codex-evidence/EVIDENCE_INDEX.md"):
    lines = "\n".join(line for line in read(relative).splitlines() if "R04C" in line)
    links += check_links(root / relative, lines)
decision_ids = [f"D-RUN-{i:02}" for i in range(1, 8)]
assert re.findall(r"^## (D-RUN-\d+)", contract, re.MULTILINE) == decision_ids
assert table_ids(report, "D-RUN-") == decision_ids
assert "SG-P06-R04C: P06" in read("codex-evidence/models/LIFECYCLE_REGISTRY.yaml")
print(f"C2: {links} local links/anchors, seven decisions and P06 mapping.")

# These timing examples exercise the proposed inequalities with fabricated clocks.
# Eligibility requires proof of the actual fence in native qualification.
for h0, h1, g0, expiry, guest_start, guest_should_accept in (
    (1000, 1050, 200, 1250, 389, True),   # exclusive bound = 390 ms
    (1000, 1050, 200, 1250, 390, False),  # worst-case host time reaches expiry
    (1000, 1251, 200, 2000, 201, False),  # bracket exceeds the allowed round trip
    (1000, 1050, 200, 1050, 201, False),  # expires by host acknowledgment
    (1000, 1050, 200, 5000, 2189, True), # 2 s host window, less 10 ms error
    (1000, 1050, 200, 5000, 2190, False),
):
    host_bound = min(expiry, h1 + 2000)
    cutoff = min(g0 + 2000, host_bound - (h1 - g0) - 10)
    accepted = 0 <= h1 - h0 <= 250 and h1 < host_bound and g0 <= guest_start < cutoff
    assert accepted == guest_should_accept
    if accepted:
        assert guest_start + (h1 - g0) + 10 < host_bound

# Synthetic traces encode the expected gate order.
for trace, valid in (
    (("consume", "allocate", "start", "revoke"), True),
    (("consume", "revoke", "allocate"), False),
    (("consume", "allocate", "revoke", "start"), False),
    (("consume", "allocate", "start", "start"), False),
    (("allocate", "consume", "start"), False),
    (("consume", "allocate", "restart", "start"), False),
    (("consume", "allocate", "seal", "start"), False),
    (("consume", "allocate", "pending", "start", "revoke"), True),
):
    prerequisites = (trace[:2] == ("consume", "allocate") and trace.count("start") <= 1)
    closed = {"revoke", "restart", "seal"}
    no_action_after_close = all(not closed.intersection(trace[:index])
                                for index, event in enumerate(trace) if event in {"allocate", "start"})
    assert (prerequisites and no_action_after_close) == valid
print("C3: Six synthetic clock cases and eight consume/launch/START order cases.")

assert struct.calcsize(">4sBBHII16s32s32s") == 96
assert re.findall(r"^\| (\d{2}) [A-Z_]+ \|", contract, re.MULTILINE) == [
    f"{i:02}" for i in range(1, 14)
]
mib = 1024 ** 2
entry_count = 20_000
source_data_frames = (512 * mib) // 65536 + entry_count
source_frames = entry_count + source_data_frames + 5  # BIND/BEGIN/END/SYNC/START
entry_wire_max = 96 + 4 + 2 + 1024 + 1 + 1 + 32 + 8 + 32
source_overhead = entry_count * entry_wire_max + source_data_frames * (96 + 12) + 8192
streams = 2 + 16
output_frames = (10 * mib) // 65536 + streams
assert source_frames <= 60_000 and source_overhead <= 32 * mib
assert output_frames + 5 <= 512 and output_frames * (96 + 10) + 2048 <= 128 * 1024
assert 1 + 2.5 + 0.5 == 4 and 0 < 5 < 30 < 600
sg05h = read("docs/adr/SG-05H-runner-provisioning.md")
for old, new in (
    ("600 seconds wall time", "600 s total attempt wall"), ("1 vCPU", "one vCPU"),
    ("2 GiB guest RAM", "2 GiB guest RAM"), ("128 guest workload processes", "128-task"),
    ("2 GiB scratch disk", "2 GiB virtual scratch"), ("10 MiB captured output", "10 MiB captured payload"),
    ("30 seconds teardown", "30 s teardown"), ("one concurrent attempt", "one concurrent attempt"),
):
    assert old in sg05h and new in contract, (old, new)
print("C4: 13 message kinds, header/budget arithmetic and all eight SG-05H targets.")

commit_order = ("collect", "inspect", "drain", "absence", "recheck", "commit")
for trace, admissible in (
    (commit_order, True),
    (("collect", "inspect", "drain", "commit", "absence", "recheck"), False),
    (("collect", "inspect", "absence", "recheck", "commit"), False),
    (("collect", "inspect", "drain", "late-absence", "recovered", "recheck", "commit"), False),
    (("collect", "inspect", "drain", "absence", "orphan", "commit"), False),
    (("collect", "inspect", "drain", "absence", "recheck", "simulated", "commit"), False),
    ((*commit_order, "duplicate-conflict", "commit"), False),
):
    vetoes = {"orphan", "simulated", "duplicate-conflict"}
    observed_complete = all(event in trace for event in commit_order)
    if observed_complete:
        positions = [trace.index(event) for event in commit_order]
        observed_complete = positions == sorted(positions) and not vetoes.intersection(trace)
    assert observed_complete == admissible
print("C5: Seven synthetic collection/admission/recovery orders.")

assert table_ids(contract, "Q") == [f"Q{i:02}" for i in range(1, 12)]
for line in contract.splitlines():
    if re.match(r"^\| Q\d+ ", line):
        assert len(line.split(" | ")) == 6, line
test_plan = read("docs/TEST_PLAN.md")
for case in ("SG-R016-AC01", "SG-R033-AC01", "SG-R034-AC01", "SG-R034-AC02",
             "SG-R035-AC01", "SG-R035-AC02", "SG-R031-AC01", "SG-R036-AC01", "MVP-03"):
    assert f"| {case} |" in test_plan and case in contract, case
assert set(re.findall(r"^\| (D\d{2}) .*?\| OPEN \|",
                      read("docs/adr/SG-03D-m3-mandatory-conditions.md"), re.MULTILINE)) == {
    f"D{i:02}" for i in range(1, 13)
}
assert read("specguard/runner_qemu.py").count('raise RunnerDenied("runner-disabled")') == 3
assert "disabled product runner mutations" in contract and "Hosted Demo stays static" in contract
print("C6: 11 observation rows, six G11 criteria and three related mappings, 12 open gates, disabled adapter.")

for path, expected in (
    (adr / "SG-P06-R04A-runner-contract.md", "303c622434a236b3a6dff62f9c2fc699740701e2154c8028b9fb9ef938fde805"),
    (phase / "SG-P06-R04A.md", "036197746f204898ebe0f198a38e79ed502fd41a4883c1bcef693d236f816d17"),
    (phase / "SG-P06-R04B.md", "10aaf07daa71444948eb25600013efcccb13cf525ddc7a45fdfe52687e8f97c6"),
):
    assert digest(path) == expected and expected in report, path
frozen = re.search(r"^\| SHA-256 \| `([a-f0-9]{64})`", report, re.MULTILINE)
assert frozen and frozen[1] == digest(contract_path)
assert b"\r" not in contract_path.read_bytes()
assert "/docs/adr/SG-P06-R04C-runner-contract.md text eol=lf" in read(".gitattributes")
assert "PR #23 merged R03 and is the Git base for the uncommitted R04A work" in read("PLANS.md")
print("C7: R04C.1 SHA-256/LF pin, three historical hashes and PR provenance.")
