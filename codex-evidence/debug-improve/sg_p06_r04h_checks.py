"""Check frozen bytes and clause preservation without running SpecGuard."""

from hashlib import sha256
from pathlib import Path
import re
import sys


ADR_PINS = {
    "A": "303c622434a236b3a6dff62f9c2fc699740701e2154c8028b9fb9ef938fde805",
    "C": "15b546b4b5be326d7d6c483b220f65963849615cf62b2a9a4f4f158e479a5aca",
    "E": "b77304d4e132efadd292dd6b64cdd4881023cd0241117ea6b773d9f1548c981e",
    "G": "8b6b0b32f3ada1d4e047c36c3a431e3000e2955432e8f26898b1d734ea522c5e",
}
EVIDENCE_PINS = {
    "SG-P06-R04A.md": "036197746f204898ebe0f198a38e79ed502fd41a4883c1bcef693d236f816d17",
    "SG-P06-R04B.md": "10aaf07daa71444948eb25600013efcccb13cf525ddc7a45fdfe52687e8f97c6",
    "SG-P06-R04C.md": "7dbcb3ad4fca5653fd6616a3b2c568a7c772d25a84de730b99aeaaeeaa69cfd5",
    "SG-P06-R04D.md": "69068b4e4191432420de688c993e7049620d09db14a801496067900111c82d6d",
    "SG-P06-R04E.md": "caff85bfe3680ae5adc936c83239dbc0dfa48137a60fa90e8acf5914ded4b0bc",
    "SG-P06-R04F.md": "394052217172d04a9e7243420a20d2c1549ce53df1be317d204521b33ae4322d",
    "SG-P06-R04G.md": "a055517ef1e56541cfcfb24dbaccc03a74d493ba12ff3d7169e5dc56c24180f0",
    "sg_p06_r04c_checks.py": "25a88d809f2292f7873d56e62bb13cea0f115b6d6a88e5290e21ff809b112c84",
    "sg_p06_r04e_checks.py": "bb1e8e525946f633a408373896c977530126cca7e8291c984a6f082654000a39",
    "sg_p06_r04f_checks.py": "f10bccd1b4d7d206897b6c3c57fca4faf136f320484dfcbe918bf55da11013cb",
    "sg_p06_r04g_checks.py": "e15de74bc83558bf4a7383e1eaccd46eed0ac0ec031496fa58126e66d592d3fb",
}


def verified_bytes(path, pin):
    raw = path.read_bytes()
    assert sha256(raw).hexdigest() == pin, path
    return raw


def numbered_sections(text):
    return re.split(r"(?m)(?=^## D-RUN-0[1-7] — )", text)


def without_rows(text, labels):
    return "".join(
        line for line in text.splitlines(keepends=True) if not line.startswith(labels)
    )


def check(root):
    contracts = {
        revision: verified_bytes(root / "docs/adr" / f"SG-P06-R04{revision}-runner-contract.md", pin)
        for revision, pin in ADR_PINS.items()
    }
    for name, pin in EVIDENCE_PINS.items():
        verified_bytes(root / "codex-evidence/debug-improve" / name, pin)
    for revision in ("C", "E", "G"):
        raw = contracts[revision]
        assert b"\r" not in raw and not raw.startswith(b"\xef\xbb\xbf"), revision
    print(f"Verified {len(contracts) + len(EVIDENCE_PINS)} exact SHA-256 pins.")

    previous, current = (
        numbered_sections(contracts[revision].decode("utf-8")) for revision in ("E", "G")
    )
    assert len(previous) == len(current) == 8
    assert ADR_PINS["C"] in previous[0]
    assert all(ADR_PINS[revision] in current[0] for revision in ("C", "E"))
    assert previous[0].partition("The proposed first increment")[2] == current[0].partition(
        "The proposed first increment"
    )[2]
    for number in (1, 2, 3, 6):
        assert previous[number] == current[number], number

    assert "including using the same session" in previous[4]
    assert "exact used grant and two live protected sessions" in previous[5]
    assert "two live protected sessions" not in current[5]
    assert current[4].count("**Current role-binding predicate.**") == 1
    assert "valid same-origin proof and the current role-binding predicate" in current[4]
    assert "Require the same predicate at guarded acceptance." in current[4]
    assert "D-RUN-04's current role-binding predicate through the actual durable transition" in current[5]
    assert previous[4].partition("**START clock rule.**")[2] == current[4].partition(
        "**START clock rule.**"
    )[2]
    revised_rows = ("1. The same lease", "| Expiry,", "| Verified commit")
    assert without_rows(previous[5], revised_rows) == without_rows(current[5], revised_rows)

    revised_qualification_rows = ("| Q04 ", "| Q09 ")
    assert without_rows(previous[7], revised_qualification_rows).replace(
        "R04E.1", "R04G.1"
    ) == without_rows(current[7], revised_qualification_rows)
    assert re.findall(r"(?m)^\| (Q\d{2}) ", current[7]) == [f"Q{num:02}" for num in range(1, 12)]
    gates = (root / "docs/adr/SG-03D-m3-mandatory-conditions.md").read_text(encoding="utf-8")
    assert re.findall(r"(?m)^\| (D\d{2}) [^\n]* \| OPEN \|", gates) == [
        f"D{num:02}" for num in range(1, 13)
    ]
    print("Verified predecessor conflict text, unified references, preserved clauses, Q01–Q11 and D01–D12 OPEN.")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
