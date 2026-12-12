"""Inert R04E.1 assertion models. No repository, backend, sockets or runner code."""

from dataclasses import dataclass, replace
from hashlib import new, sha256
from itertools import permutations
from struct import pack
import unittest


ENTRY_DIGESTS = {
    "sha1": "ab962a119f8d9f33410e7c7384f30c5048be67255be78657fd0111c715efe0f2",
    "sha256": "78fe7174f80b8e1bcb2886955ab532c9eef0e3d7cc083b5afd1723ca9cc13b91",
}
SECOND = 1_000_000_000
MILLISECOND = 1_000_000


def blob_oid(algorithm, data):
    return new(algorithm, b"blob " + str(len(data)).encode("ascii") + b"\0" + data).digest()


@dataclass(frozen=True)
class Leaf:
    path: str
    mode: str
    oid: bytes
    content: bytes
    raw_digest: bytes
    kind: str = "blob"


def leaf(algorithm, path, data, mode="100644"):
    return Leaf(path, mode, blob_oid(algorithm, data), data, sha256(data).digest())


def ready(
    algorithm, approved_tree, observed_tree, approved_leaves, presented, directories=(),
    *, manifest_matches=True,
):
    # The tree identifiers and directory observations are trusted synthetic tokens.
    if not manifest_matches or approved_tree != observed_tree or not approved_leaves:
        return False
    if approved_leaves != presented:
        return False
    paths = [entry.path for entry in presented]
    if paths != sorted(set(paths)):
        return False
    all_prefixes = {}
    implied = set()
    for path in paths:
        parts = path.split("/")
        for index in range(1, len(parts) + 1):
            prefix = "/".join(parts[:index])
            other = all_prefixes.setdefault(prefix.lower(), prefix)
            if other != prefix:
                return False
            if index < len(parts):
                implied.add(prefix)
    return (
        implied == set(directories)
        and not implied.intersection(paths)
        and all(
            item.kind == "blob"
            and item.mode in {"100644", "100755"}
            and item.raw_digest == sha256(item.content).digest()
            and item.oid == blob_oid(algorithm, item.content)
            for item in presented
        )
    )


@dataclass(frozen=True)
class Pairing:
    approver: tuple
    operator: tuple
    mapped_operator: tuple
    epoch: int = 1
    mapping_until: int = 90
    launch_until: int = 80
    use_until: int = 100
    approver_until: int = 95
    operator_until: int = 95
    dual_role: bool = False
    granted: bool = True
    revoked: bool = False
    consumed_here: bool = True

    def allows(self, phase, now, current_epoch=1):
        same_principal = self.approver[0] == self.operator[0]
        same_session = self.approver[1] == self.operator[1]
        if (same_principal and not self.dual_role) or (same_session and not same_principal):
            return False
        return (
            self.operator == self.mapped_operator
            and current_epoch == self.epoch
            and now < min(self.mapping_until, self.approver_until, self.operator_until, self.use_until)
            and (phase == "admit" or now < self.launch_until)
            and self.granted and not self.revoked
            and (phase == "consume") != self.consumed_here
        )


@dataclass
class GrantLifecycle:
    pairing_open: bool = True
    grant: str = "none"
    start: str = "closed"

    def issue(self, *, actor_valid):
        if self.pairing_open and actor_valid:
            self.pairing_open, self.grant = False, "issued"
            return True
        return False

    def consume(self, *, lease_available):
        if self.grant == "issued" and lease_available:
            self.grant, self.start = "consumed", "unused"
            return True
        return False

    def send(self, *, ready_on_same_attempt, authorized):
        if self.start == "unused" and ready_on_same_attempt and authorized:
            self.start = "possibly_sent"
            return True
        return False


def timely_drain(event_bounds, receipt_at, drain_hi, *, counters=True, graceful=True, overrun=False):
    if event_bounds is None:
        return False
    lo, hi = event_bounds
    return (
        0 <= lo <= hi <= receipt_at <= drain_hi
        and drain_hi < min(lo + 15 * SECOND, 600 * SECOND)
        and counters and graceful and not overrun
    )


@dataclass
class Admission:
    """An atomic synthetic event, with no DB or native durability claim."""

    stage: str | None = None
    current: bool = True
    deadline: int = 100
    unknown: bool = False
    stored: str | None = None
    prior: tuple = ("prior-row", "prior-link")

    def commit(self, at, *, rollback=False, lost_reply=False):
        if self.stored or self.unknown or self.stage is None:
            return "denied"
        if not self.current or at >= self.deadline:
            self.stage = None
            return "denied"
        if rollback:
            return "rolled_back"
        self.stored, self.stage = self.stage, None
        return "lost_reply" if lost_reply else "admitted"

    def replay(self, candidate, *, readable=True):
        if not self.unknown and readable and self.stored == candidate:
            return self.stored
        return None

    def counts(self, *, current_baseline=True):
        rows = int(self.stored is not None)
        visible = int(rows and not self.unknown and current_baseline)
        return rows, visible, visible


@dataclass
class Recovery:
    fenced: bool = False
    outstanding: bool = True
    resource: bool = False
    generation: int = 1
    blocked: bool = True
    challenge_open: bool = True

    def observe(self):
        if self.fenced and not self.outstanding and not self.resource:
            return self.generation
        return None

    def recover(self, receipt, *, authorized=True, fresh=True):
        if (
            self.blocked and self.challenge_open and authorized and fresh
            and receipt is not None and receipt == self.observe()
        ):
            self.challenge_open = self.blocked = False
            return True
        return False


class ContractExamples(unittest.TestCase):
    def test_wrong_oid_original_entry_in_both_formats(self):
        for algorithm, expected_entry_digest in ENTRY_DIGESTS.items():
            alpha = leaf(algorithm, "x.txt", b"alpha")
            wrong = replace(alpha, oid=blob_oid(algorithm, b"bravo"))
            # Exact historical ENTRY bytes, including valid raw alpha digest.
            wrong_entry = pack(">IH", 0, 5) + b"x.txt" + bytes((0, len(wrong.oid)))
            wrong_entry += wrong.oid + pack(">Q", 5) + wrong.raw_digest
            self.assertEqual(sha256(wrong_entry).hexdigest(), expected_entry_digest)
            self.assertNotEqual(alpha.oid, wrong.oid)
            self.assertTrue(ready(algorithm, "tree", "tree", [alpha], [alpha]))
            self.assertFalse(ready(algorithm, "tree", "tree", [alpha], [wrong]))
            self.assertFalse(ready(algorithm, "tree", "tree", [wrong], [wrong]))
            print(
                f"\n{algorithm}: alpha={alpha.oid.hex()} bravo={wrong.oid.hex()} "
                f"ENTRY={expected_entry_digest} valid=READY wrong=DENIED",
                flush=True,
            )

    def test_source_membership_and_complete_published_map(self):
        for algorithm in ENTRY_DIGESTS:
            first = leaf(algorithm, "d/a.txt", b"")
            second = leaf(algorithm, "d/b.txt", b"alpha", "100755")
            selected = [first, second]
            self.assertTrue(ready(algorithm, "tree", "tree", selected, selected, ("d",)))
            failures = {
                "missing": [first],
                "extra": selected + [leaf(algorithm, "d/c.txt", b"x")],
                "duplicate": [first, first],
                "order": list(reversed(selected)),
                "mode": [first, replace(second, mode="100644")],
                "type": [first, replace(second, kind="tree")],
                "substitute": [first, leaf(algorithm, second.path, b"bravo", second.mode)],
                "wrong-digest": [first, replace(second, raw_digest=b"\0" * 32)],
            }
            for reason, presented in failures.items():
                with self.subTest(algorithm=algorithm, reason=reason):
                    self.assertFalse(ready(algorithm, "tree", "tree", selected, presented, ("d",)))
            self.assertFalse(ready(algorithm, "tree", "other", selected, selected, ("d",)))
            self.assertFalse(ready(algorithm, "tree", "tree", selected, selected, ("d", "empty")))
            self.assertFalse(
                ready(algorithm, "tree", "tree", selected, selected, ("d",), manifest_matches=False)
            )
            for bad_path in ("D/b.txt", "d/a.txt/b.txt"):
                invalid = sorted([first, replace(second, path=bad_path)], key=lambda item: item.path)
                self.assertFalse(ready(algorithm, "tree", "tree", invalid, invalid, ("d",)))

    def test_distinct_actors_roles_epochs_and_expiry(self):
        pair = Pairing(("alice", "session-a"), ("bob", "session-b"), ("bob", "session-b"))
        self.assertTrue(pair.allows("start", 79))
        self.assertFalse(pair.allows("start", 80))
        self.assertTrue(pair.allows("admit", 80))
        self.assertFalse(pair.allows("admit", 90))
        self.assertFalse(pair.allows("attach", 79, current_epoch=2))
        self.assertFalse(pair.allows("consume", 79))
        self.assertTrue(replace(pair, consumed_here=False).allows("consume", 79))
        for denied in (
            replace(pair, mapped_operator=("bob", "another-session")),
            replace(pair, approver=("alice", "session-b")),
            replace(pair, granted=False),
            replace(pair, revoked=True),
            replace(pair, approver_until=79),
            replace(pair, operator_until=79),
        ):
            self.assertFalse(denied.allows("start", 79))
        shared = replace(pair, approver=pair.operator)
        self.assertFalse(shared.allows("start", 79))
        self.assertTrue(replace(shared, dual_role=True).allows("start", 79))

    def test_pair_consume_and_uncertain_start_are_single_use(self):
        lifecycle = GrantLifecycle()
        self.assertFalse(lifecycle.issue(actor_valid=False))
        self.assertTrue(lifecycle.issue(actor_valid=True))
        self.assertFalse(lifecycle.issue(actor_valid=True))
        self.assertFalse(lifecycle.consume(lease_available=False))
        self.assertTrue(lifecycle.consume(lease_available=True))
        self.assertFalse(lifecycle.consume(lease_available=True))
        self.assertFalse(lifecycle.send(ready_on_same_attempt=False, authorized=True))
        self.assertFalse(lifecycle.send(ready_on_same_attempt=True, authorized=False))
        self.assertTrue(lifecycle.send(ready_on_same_attempt=True, authorized=True))
        self.assertFalse(lifecycle.send(ready_on_same_attempt=True, authorized=True))

    def test_terminal_original_and_boundary(self):
        guest_event = 11_000 * MILLISECOND
        occurrence = guest_event + 500 * MILLISECOND
        receipt_at = 12_000 * MILLISECOND
        finish = 26_750 * MILLISECOND
        self.assertEqual((finish - occurrence, finish - receipt_at), (15_250_000_000, 14_750_000_000))
        bounds = occurrence, occurrence
        self.assertFalse(timely_drain(bounds, receipt_at, finish))
        deadline = occurrence + 15 * SECOND
        self.assertTrue(timely_drain(bounds, receipt_at, deadline - 1))
        self.assertFalse(timely_drain(bounds, receipt_at, deadline))
        self.assertFalse(timely_drain(bounds, receipt_at, deadline + 1))
        self.assertFalse(timely_drain(bounds, deadline, deadline))
        self.assertFalse(timely_drain(None, receipt_at, deadline - 1))
        self.assertFalse(timely_drain((occurrence, receipt_at + 1), receipt_at, deadline - 1))
        self.assertFalse(timely_drain((occurrence + 1, occurrence), receipt_at, deadline - 1))
        self.assertFalse(timely_drain((occurrence - 2, occurrence + 2), receipt_at, deadline - 1))
        print("\nterminal: occurrence elapsed=15.250s receipt elapsed=14.750s verdict=OVERRUN")

    def test_finality_and_overrun_dominate_normal_result(self):
        bounds = SECOND, SECOND
        self.assertTrue(timely_drain(bounds, SECOND, 2 * SECOND))
        self.assertFalse(timely_drain(bounds, SECOND, 2 * SECOND, counters=False))
        self.assertFalse(timely_drain(bounds, SECOND, 2 * SECOND, graceful=False))
        self.assertFalse(timely_drain(bounds, SECOND, 2 * SECOND, overrun=True))
        last = 599 * SECOND
        self.assertFalse(timely_drain((last, last), last, 600 * SECOND))

    def test_expiry_during_commit_wait_original(self):
        for event_at, expected in ((99, "admitted"), (100, "denied"), (101, "denied")):
            store = Admission()
            self.assertLess(98, store.deadline)
            store.stage = "candidate"  # freshness observed at 98, before a wait
            self.assertEqual(store.counts(), (0, 0, 0))
            self.assertEqual(store.commit(event_at), expected)
            counts = (1, 1, 1) if expected == "admitted" else (0, 0, 0)
            self.assertEqual(store.counts(), counts)
            self.assertEqual(store.prior, ("prior-row", "prior-link"))
        print("\nadmission: freshness=98ms expiry=100ms publication-attempt=101ms rows/links/exports=0/0/0")

    def test_admission_bounded_authority_interleavings(self):
        # Relative order of commit and four distinct effective invalidations.
        for order in permutations(("commit", "cancel", "revoke", "baseline", "session-loss")):
            store = Admission(stage="candidate")
            for at, event in enumerate(order):
                if event == "commit":
                    outcome = store.commit(at)
                else:
                    store.current = False
            self.assertEqual(outcome, "admitted" if order[0] == "commit" else "denied", order)
            expected = (1, 1, 1) if order[0] == "commit" else (0, 0, 0)
            self.assertEqual(store.counts(), expected, order)
            self.assertEqual(store.prior, ("prior-row", "prior-link"))
        print("\nadmission: 120 orders, 24 durable historical commits, 96 denials")

    def test_rollback_lost_reply_conflict_and_reopen(self):
        store = Admission(stage="candidate")
        self.assertEqual(store.commit(97, rollback=True), "rolled_back")
        self.assertEqual(store.counts(), (0, 0, 0))
        self.assertEqual(store.commit(99, lost_reply=True), "lost_reply")
        self.assertEqual(store.counts(), (1, 1, 1))
        # Simulated reopen retains durable state and drops volatile state.
        reopened = replace(store, current=False, stage=None)
        self.assertEqual(reopened.replay("candidate"), "candidate")
        self.assertIsNone(reopened.replay("different"))
        self.assertIsNone(reopened.replay("candidate", readable=False))
        self.assertEqual(reopened.commit(101), "denied")
        self.assertEqual(reopened.counts(), (1, 1, 1))
        self.assertEqual(reopened.counts(current_baseline=False), (1, 0, 0))
        unresolved = Admission(stage="candidate", unknown=True)
        self.assertIsNone(unresolved.replay("candidate"))
        self.assertEqual(unresolved.commit(99), "denied")
        failed = Admission(stage="candidate")
        self.assertEqual(failed.commit(98, rollback=True), "rolled_back")
        self.assertEqual(failed.commit(101), "denied")
        self.assertEqual(failed.counts(), (0, 0, 0))
        self.assertEqual(failed.prior, reopened.prior)

    def test_delayed_allocation_original_across_restart(self):
        state = Recovery()  # op issued at 1 ms
        state.fenced = True  # stop at 2 ms
        self.assertFalse(state.resource)  # bare census sees empty at 3 ms
        self.assertIsNone(state.observe())
        self.assertFalse(state.recover(None))
        restarted = replace(state, generation=2, challenge_open=False)
        self.assertTrue(restarted.blocked)
        restarted.resource, restarted.outstanding = True, False  # completion at 4 ms
        self.assertIsNone(restarted.observe())
        restarted.resource = False
        fresh = restarted.observe()
        self.assertFalse(restarted.recover(fresh))  # prior challenge invalidated
        restarted.challenge_open = True
        self.assertFalse(restarted.recover(fresh, fresh=False))  # census before new challenge
        self.assertFalse(restarted.recover(1))  # stale generation
        self.assertFalse(restarted.recover(fresh, authorized=False))
        self.assertTrue(restarted.recover(restarted.observe()))
        self.assertFalse(restarted.challenge_open)
        self.assertFalse(restarted.recover(fresh))
        print("\nrecovery: issue=1ms fence=2ms census=3ms completion=4ms blocked until fresh sealed absence")

    def test_positive_seal_is_required_even_with_empty_inventory(self):
        waiting = Recovery(fenced=True)
        self.assertIsNone(waiting.observe())
        sealed = replace(waiting, outstanding=False)
        self.assertTrue(sealed.recover(sealed.observe()))
        unsealed_epoch = replace(waiting, outstanding=False, fenced=False)
        self.assertIsNone(unsealed_epoch.observe())

    def test_cross_contract_preconditions(self):
        valid_source = leaf("sha256", "x.txt", b"alpha")
        for readiness, drain, quiescent, live in (
            (False, True, True, True),
            (True, False, True, True),
            (True, True, False, True),
            (True, True, True, False),
            (True, True, True, True),
        ):
            shown = [valid_source] if readiness else []
            source_ok = ready("sha256", "tree", "tree", [valid_source], shown)
            drain_ok = timely_drain((SECOND, SECOND), SECOND, 2 * SECOND, counters=drain)
            absence = Recovery(fenced=True, outstanding=not quiescent).observe()
            staged = "candidate" if source_ok and drain_ok and absence else None
            store = Admission(stage=staged, current=live)
            admitted = store.commit(99) == "admitted"
            self.assertEqual(admitted, readiness and drain and quiescent and live)


if __name__ == "__main__":
    unittest.main(verbosity=2)
