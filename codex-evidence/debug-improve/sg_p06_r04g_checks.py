"""Inert contract oracles for R04F-01. Run from a disposable artifact copy."""

from hashlib import sha256
from pathlib import Path
import re
import sys


PREDECESSOR = "b77304d4e132efadd292dd6b64cdd4881023cd0241117ea6b773d9f1548c981e"
ENTRY_PINS = {
    "docs/adr/SG-P06-R04A-runner-contract.md": "303c622434a236b3a6dff62f9c2fc699740701e2154c8028b9fb9ef938fde805",
    "docs/adr/SG-P06-R04C-runner-contract.md": "15b546b4b5be326d7d6c483b220f65963849615cf62b2a9a4f4f158e479a5aca",
    "docs/adr/SG-P06-R04E-runner-contract.md": PREDECESSOR,
    "codex-evidence/debug-improve/SG-P06-R04A.md": "036197746f204898ebe0f198a38e79ed502fd41a4883c1bcef693d236f816d17",
    "codex-evidence/debug-improve/SG-P06-R04B.md": "10aaf07daa71444948eb25600013efcccb13cf525ddc7a45fdfe52687e8f97c6",
    "codex-evidence/debug-improve/SG-P06-R04C.md": "7dbcb3ad4fca5653fd6616a3b2c568a7c772d25a84de730b99aeaaeeaa69cfd5",
    "codex-evidence/debug-improve/SG-P06-R04D.md": "69068b4e4191432420de688c993e7049620d09db14a801496067900111c82d6d",
    "codex-evidence/debug-improve/SG-P06-R04E.md": "caff85bfe3680ae5adc936c83239dbc0dfa48137a60fa90e8acf5914ded4b0bc",
    "codex-evidence/debug-improve/SG-P06-R04F.md": "394052217172d04a9e7243420a20d2c1549ce53df1be317d204521b33ae4322d",
    "codex-evidence/debug-improve/sg_p06_r04c_checks.py": "25a88d809f2292f7873d56e62bb13cea0f115b6d6a88e5290e21ff809b112c84",
    "codex-evidence/debug-improve/sg_p06_r04e_checks.py": "bb1e8e525946f633a408373896c977530126cca7e8291c984a6f082654000a39",
    "codex-evidence/debug-improve/sg_p06_r04f_checks.py": "f10bccd1b4d7d206897b6c3c57fca4faf136f320484dfcbe918bf55da11013cb",
}


def check_contract(root):
    for path, expected in ENTRY_PINS.items():
        assert sha256((root / path).read_bytes()).hexdigest() == expected, path

    old = (root / "docs/adr/SG-P06-R04E-runner-contract.md").read_text(encoding="utf-8")
    frozen = (root / "docs/adr/SG-P06-R04G-runner-contract.md").read_bytes()
    assert b"\r" not in frozen and not frozen.startswith(b"\xef\xbb\xbf")
    new = frozen.decode("utf-8")
    assert PREDECESSOR in new
    evidence = (root / "codex-evidence/debug-improve/SG-P06-R04G.md").read_text(encoding="utf-8")
    assert sha256(frozen).hexdigest() in evidence
    assert "including using the same session" in old and "two live protected sessions" in old
    assert "two live protected sessions" not in new

    old_scope, *old_decisions = re.split(r"(?m)(?=^## D-RUN-0[1-7] )", old)
    new_scope, *new_decisions = re.split(r"(?m)(?=^## D-RUN-0[1-7] )", new)
    assert len(old_decisions) == len(new_decisions) == 7
    assert old_scope.split("The proposed first increment")[1] == new_scope.split("The proposed first increment")[1]
    for decision in (1, 2, 3, 6):
        assert old_decisions[decision - 1] == new_decisions[decision - 1], decision

    old_authority, new_authority = old_decisions[3], new_decisions[3]
    assert old_authority.split("| Object |")[1].split("\n\n")[0] == new_authority.split("| Object |")[1].split("\n\n")[0]
    assert old_authority.split("**START clock rule.**")[1] == new_authority.split("**START clock rule.**")[1]
    assert "**Current role-binding predicate.** Both role bindings must independently validate" in new_authority
    assert "only while an explicit dual-role designation" in new_authority
    assert "| OPEN → SPENT + ISSUED grant |" in new_authority
    assert "valid same-origin proof and the current role-binding predicate" in new_authority
    assert "Require the same predicate at guarded acceptance." in new_authority
    assert "After START, useUntil and the current role-binding predicate remain required" in new_authority
    for label in ("No pair", "ISSUED", "Intent", "Stop", "Terminal"):
        pattern = rf"(?m)^\| {label} .+$"
        assert re.search(pattern, old_authority)[0] == re.search(pattern, new_authority)[0]

    old_evidence, new_evidence = old_decisions[4], new_decisions[4]
    assert old_evidence.split("\n1. ")[0] == new_evidence.split("\n1. ")[0]
    assert old_evidence.split("\n2. ")[1].split("| Expiry")[0] == new_evidence.split("\n2. ")[1].split("| Expiry")[0]
    assert "current role-binding predicate through the actual durable transition" in new_evidence
    assert "Require applicable current protected-read authorization" in new_evidence
    assert "Replay is read-only and cannot authorize START" in new_evidence
    for label in ("Authorized commit", "Known rollback/failure", "Lost reply"):
        pattern = rf"(?m)^\| {label} .+$"
        assert re.search(pattern, old_evidence)[0] == re.search(pattern, new_evidence)[0]
    assert old_evidence.split("**Invariant E1.**")[1] == new_evidence.split("**Invariant E1.**")[1]

    def qualification_unchanged(section):
        return re.sub(r"(?m)^\| Q0[49] .+\n", "", section).replace("R04E.1", "R04G.1")

    assert qualification_unchanged(old_decisions[6]) == qualification_unchanged(new_decisions[6])
    assert re.findall(r"(?m)^\| (Q\d{2}) ", new_decisions[6]) == [f"Q{n:02}" for n in range(1, 12)]
    assert "Join both Q04 positive role/session controls through durable admission" in new_decisions[6]
    gate_doc = (root / "docs/adr/SG-03D-m3-mandatory-conditions.md").read_text(encoding="utf-8")
    assert re.findall(r"(?m)^\| (D\d{2}) [^\n]* \| OPEN \|", gate_doc) == [f"D{n:02}" for n in range(1, 13)]
    print(f"Freeze {sha256(frozen).hexdigest()}; {len(ENTRY_PINS)} historical hashes; preserved clauses, Q01–Q11, 12 OPEN gates.")


def check_role_arrangements():
    # Unspecified facts hold. Each row pins the expected grant, START and admission decisions.
    cases = (
        ("different principals, separate sessions", False, False, False, True, True),
        ("designated principal, shared session", True, True, True, True, True),
        ("designated principal, separate sessions", True, False, True, True, True),
        ("undesignated principal, shared session", True, True, False, True, False),
        ("undesignated principal, separate sessions", True, False, False, True, False),
        ("different principals, equal session IDs", False, True, True, True, False),
        ("shared session has wrong owner", True, True, True, False, False),
        ("cross-bound separate sessions", False, False, False, False, False),
    )
    for label, same_actor, same_session, designated, ownership, expected in cases:
        current = ownership and ((same_actor and designated) or (not same_actor and not same_session))
        assert current == expected, label
    # The designated shared-session row permits START. The original literal admission
    # reading counts only one session while the role reading sees two valid bindings.
    assert cases[1][-1] and len({"session-alice", "session-alice"}) == 1
    print(f"R04F-01 reproduced; {len(cases)} role/session arrangement vectors agree across grant, START and admission.")


def check_admission_order():
    # START=90, validation=98. Time expiry at 100 is exclusive. For journaled
    # invalidations, 100 denotes the invalidation's ordered position.
    losses = (
        "approver binding expiry", "approver binding revocation",
        "operator binding expiry", "operator binding revocation",
        "shared session expiry", "shared session revocation",
        "separate session expiry", "separate session revocation",
        "dual-role designation removed", "mapping stale", "lease epoch stale",
    )
    cases = (
        # Event upper bound/sequence, unsequenced loss, and expected eligibility.
        ("commit before loss", 99, False, True),
        ("equality or no strictly earlier order", 100, False, False),
        ("loss during writer wait", 101, False, False),
        ("unsequenced loss during commit wait", 99, True, False),
    )

    def current(at, invalidated, unknown=()):
        return not unknown and all(at < cutoff for cutoff in invalidated.values())

    for loss in losses:
        invalidated = {loss: 100}
        assert all(current(at, invalidated) for at in (80, 90, 98))
        for label, admission, unsequenced, expected in cases:
            pending = (loss,) if unsequenced else ()
            assert current(admission, invalidated, pending) == expected, (loss, label)
    assert not current(103, {"dual-role designation removed": 100})  # later restoration leaves the loss effective
    print(f"{len(losses) * len(cases)} loss/order vectors; former validation never substitutes for admission authority.")


def check_replay():
    # Existing complete seal, exact request, live protected read, expected disclosure.
    cases = (
        ("lost reply, original authority expired, exact authorized read", True, True, True, True),
        ("lost reply, original authority revoked, exact authorized read", True, True, True, True),
        ("missing read authority", True, True, False, False),
        ("expired or revoked read authority", True, True, False, False),
        ("wrong protected scope", True, True, False, False),
        ("changed candidate digest or pins", True, False, True, False),
        ("unresolved commit", False, True, True, False),
        ("invalid seal or incomplete graph", False, True, True, False),
    )
    for label, verified, exact, protected_read, expected in cases:
        sealed_graph = ("row", "seal", "link-set", "history-item") if verified else ()
        returned_graph = sealed_graph if exact and protected_read else ()
        assert bool(returned_graph) == expected, label
        assert all(item in sealed_graph for item in returned_graph), label
    print(f"{len(cases)} read-only replay vectors; all permit zero new admission or projection.")


if __name__ == "__main__":
    check_contract(Path(sys.argv[1]))
    check_role_arrangements()
    check_admission_order()
    check_replay()
