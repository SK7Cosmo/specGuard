"""Synthetic Runner V2 authority and admission validation.

All identities, observations and ticks are supplied by the test-local controller.
This module does not open product stores, launch workloads or authenticate native receipts.
"""

import json
from copy import deepcopy
from dataclasses import dataclass, field

from .runner_v2 import drain_deadline, guest_cutoff
from .runner_v2_wire import MAX_STREAM, MAX_U64, ProtocolDenied, canonical, is_hex, require, sha


NS = 10**9
KINDS = ("host", "guest", "absence", "inspection", "assertion")
COUNTERS = frozenset({"cpu_throttle", "memory_denial", "oom", "pids_denial", "quota_denial", "scratch_full",
                      "staging_full", "transport_loss", "truncation"})
INVENTORY_CLASSES = frozenset({"endpoints", "fds", "guest_scope", "kvm_vhost", "namespaces_mounts", "processes",
                              "scopes", "storage", "threads"})
SCOPE = frozenset("contract decision profile policy candidate proof fixture case oracle manifest audit baseline".split())
RECEIPT = frozenset("schema id kind attempt lease scope producer build method observedFrom observedThrough coverage lost facts".split())
CANDIDATE = frozenset("schema scope lease grant attempt receipts streams exitCode outcome provenance".split())
SEAL = frozenset("schema attempt lease candidate grant approver operator policy baseline journalSequence eventLo eventHi".split())
STREAM_FACT = frozenset("index bytes digest transform disposition".split())
RECEIPT_FACTS = {
    "host": frozenset("argv argv_hex authority_order bind clock counters cwd drain environment executable host_boot image "
                      "intent invocation membership profile ready source sync_ack_guest_boottime transport".split()),
    "guest": frozenset("exit_code first_execution guest_boot invocation mount profile result_inventory source start stop "
                       "terminal transport writers".split()),
    "absence": frozenset("attempt coverage currentDomain finish inventoryClassMapDigest lease lost observer producer "
                         "producerSealDigest remaining start".split()),
    "inspection": frozenset("coverage decisions detector ordered_originals policy volatile_derivative_join".split()),
    "assertion": frozenset("actual artifacts case criterion depends_on expected oracle rationale revision supports_derivative".split()),
}


def pin(value):
    return sha(canonical(value)).hex()


def uint(value):
    require(type(value) is str and 1 <= len(value) <= 20 and value.isascii() and value.isdecimal()
            and (value == "0" or not value.startswith("0")), "unsigned-value")
    number = int(value)
    require(number <= MAX_U64, "unsigned-range")
    return number


def blob(recipe, *, cap=MAX_STREAM):
    """Verify exact synthetic bytes and enforce the cap before materializing a recipe."""
    size = recipe.get("length")
    require(type(size) is int and 0 <= size <= cap, "fixture-byte-size")
    try:
        if set(recipe) == {"hex", "length", "sha256"}:
            require(len(recipe["hex"]) == 2 * size, "fixture-byte-size")
            raw = bytes.fromhex(recipe["hex"])
        else:
            require(set(recipe) == {"length", "repeat_hex", "repeat_count", "suffix_hex", "sha256"},
                    "fixture-byte-shape")
            unit = bytes.fromhex(recipe["repeat_hex"])
            count = recipe["repeat_count"]
            require(type(count) is int and len(unit) == 1 and 0 <= count <= size
                    and len(recipe["suffix_hex"]) == 2 * (size - count), "fixture-byte-size")
            raw = unit * count + bytes.fromhex(recipe["suffix_hex"])
    except (ValueError, TypeError):
        raise ProtocolDenied("fixture-byte-shape") from None
    require(len(raw) == size and sha(raw).hex() == recipe["sha256"], "fixture-byte-digest")
    return raw


def bounded(value, keys, limit, schema):
    require(type(value) is dict and value.keys() == keys and value.get("schema") == schema, "record-schema")
    raw = canonical(value)
    require(len(raw) <= limit, "record-size")
    return raw


def canonical_record(raw, keys, schema):
    require(type(raw) is bytes and 0 < len(raw) <= 4096, "record-size")
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError):
        raise ProtocolDenied("record-schema") from None
    require(bounded(parsed, keys, 4096, schema) == raw, "record-canonical")
    return parsed


def live_session(session, actor, domain, at):
    return (session is not None and session["owner"] == actor["principal"] and session["domain"] == domain
            and session["revoked"] is False and at < uint(session["expiry"]))


class FixtureAuthority:
    """One serial order for fake BOOTTIME, authority changes and irreversible fixture events."""

    def __init__(self, graph, store):
        self.store = store
        self.lock = store.order
        self.state = deepcopy(graph["authority"])
        self.scope = deepcopy(graph["scope"])
        self.lease = deepcopy(graph["lease"])
        self.domain = deepcopy(self.lease["domain"])
        self.deadline = uint(graph["time"]["attemptDeadline"])
        self.now = 0
        self.loss_at = None
        self.pending = False
        self.opened_pairs = set()
        self.spent_pairs = set()
        self.consumed_grants = {}
        self.active_lease = None
        self._journal_event = None

    def advance(self, at):
        require(type(at) is int and self.now <= at <= MAX_U64, "clock-order")
        self.now = at

    def change(self, at, update, *, invalidates):
        with self.lock:
            self.advance(at)
            update(self.state)
            if invalidates and self.loss_at is None:
                self.loss_at = at

    def revoke(self, role, at):
        self.change(at, lambda state: state["permissions"][role].update(revoked=True), invalidates=True)

    def fence(self, at, *, pending=False):
        with self.lock:
            self.advance(at)
            self.pending = pending
            if self.loss_at is None:
                self.loss_at = at

    def session(self, actor, at):
        session = self.state["sessions"].get(actor["session"])
        refresh = self.state.get("session_refresh")
        if session and refresh and refresh["id"] == actor["session"] and uint(refresh["at"]) <= at:
            require(uint(refresh["at"]) < uint(session["expiry"]) == uint(refresh["prior_expiry"]), "session-refresh")
            session = session | {"expiry": refresh["new_expiry"]}
        return session

    def role(self, label, actor, at):
        require(live_session(self.session(actor, at), actor, self.domain, at), "authority-session")
        current = self.state["permissions"][label]
        require(current["principal"] == actor["principal"] and current["scope"] == self.scope
                and current["revoked"] is False and at < uint(current["expiresAt"]), "authority-permission")

    def operator(self, operator, at):
        self.role("operator", operator["actor"], at)
        current = self.state["map"]
        require(current["principal"] == operator["actor"]["principal"] and current["uid"] == operator["uid"]
                and current["epoch"] == operator["mapEpoch"] and current["revoked"] is False
                and "operator" in current["roles"] and at < uint(current["exclusive_expiry"]), "authority-mapping")

    def guard(self, grant, lease, at, *, launch=False):
        self.advance(at)
        self.store.work_guard(self.domain)
        require(not self.pending, "authority-fenced")
        require(grant["scope"] == self.scope and grant["domain"] == self.domain, "authority-scope")
        require(lease == self.lease and lease["grant"] == grant["id"] and lease["domain"] == self.domain,
                "authority-lease")
        require(at < min(self.deadline, uint(grant["useUntil"])) and (not launch or at < uint(grant["launchUntil"])),
                "authority-expired")
        approver, operator = grant["approver"], grant["operator"]
        require(self.state["authorized_broker"] is True and self.state["attested_peer_uid"] == operator["uid"],
                "authority-peer")
        self.role("approver", approver, at)
        self.operator(operator, at)
        actor = operator["actor"]
        if actor["principal"] == approver["principal"]:
            designation = self.state["dual_role_designation"]
            require(designation is not None and designation["principal"] == actor["principal"]
                    and designation["scope"] == self.scope and at < uint(designation["expiresAt"]), "authority-dual-role")
        else:
            require(actor["session"] != approver["session"], "authority-session-alias")
        require(self.loss_at is None, "authority-fenced")

    def custody_guard(self, grant, lease, intent):
        binding = canonical(grant), intent
        require(self.active_lease == lease and self.consumed_grants.get(grant["id"]) == binding
                and self.store.active_binding(grant["id"]) == binding,
                "authority-custody")

    def release(self, at):
        with self.lock:
            self.advance(at)
            require(self.active_lease is not None, "authority-custody")
            self.store.release(self.active_lease)
            self.active_lease = None

    def observe_journal_event(self, stage, sequence, lower, upper):
        """Record the test controller's proposed event independently of the offered seal."""
        with self.lock:
            grant = json.loads(stage.grant)
            lease = json.loads(stage.intent)["lease"]
            self._journal_event = canonical({
                "schema": "sg.runner.admission.v2", "attempt": stage.attempt, "lease": lease,
                "candidate": sha(stage.candidate).hex(), "grant": sha(stage.grant).hex(),
                "approver": grant["approver"], "operator": grant["operator"], "policy": grant["scope"]["policy"],
                "baseline": grant["scope"]["baseline"], "journalSequence": str(sequence),
                "eventLo": str(lower), "eventHi": str(upper),
            })

    def authenticate_event(self, raw):
        require(raw == self._journal_event, "admission-journal")

    def read_guard(self, scope, at):
        self.advance(at)
        reader = self.state.get("protected_reader")
        require(reader is not None and scope == reader["scope"] and reader["domain"] == self.domain
                and reader["permission"] == "approved" and reader["revoked"] is False
                and at < uint(reader["expiresAt"]) and live_session(self.session(reader["actor"], at), reader["actor"],
                                                                   self.domain, at), "protected-read")


PAIR = frozenset("schema id operator scope domain issuedAt expiresAt".split())
GRANT = frozenset("schema id pair approver operator scope domain issuedAt launchUntil useUntil".split())


class FixtureAttempt:
    """One pair/grant/lease, scoped launch boundary and one possible START send."""

    def __init__(self, authority):
        self.authority = authority
        self.pair = self.grant = self.lease = None
        self.intent = None
        self.source = None
        self.unpaused_at = None
        self.state = "idle"
        self._g0 = self.cutoff = None
        self.possible_sends = self.accepted_starts = self.first_executions = 0
        self.start_intents = self.paused_allocations = self.unpauses = 0
        self.media_graphs = self.collections = 0

    def open_pair(self, form, at, *, uid):
        a = self.authority
        with a.lock:
            a.advance(at)
            a.store.work_guard(a.domain)
            require(self.state == "idle" and not a.pending and a.loss_at is None, "pair-state")
            pair = canonical_record(form, PAIR, "sg.runner.pair.v2")
            operator = pair["operator"]
            require(pair["scope"] == a.scope and pair["domain"] == a.domain and uint(pair["issuedAt"]) == at
                    and uid == operator["uid"] == a.state["attested_peer_uid"] and a.state["authorized_broker"] is True,
                    "pair-binding")
            a.operator(operator, at)
            expiry = min(at + 300 * NS, uint(a.session(operator["actor"], at)["expiry"]),
                         uint(a.state["map"]["exclusive_expiry"]), uint(a.state["proof_end"]))
            require(at < expiry == uint(pair["expiresAt"]), "pair-expiry")
            require(pair["id"] not in a.opened_pairs, "pair-replay")
            a.opened_pairs.add(pair["id"])
            self.pair = pair
            self.state = "open"

    def confirm(self, form, at, *, actor, same_origin):
        a = self.authority
        with a.lock:
            a.advance(at)
            require(self.state == "open" and same_origin is True and at < uint(self.pair["expiresAt"]), "pair-confirm")
            grant = canonical_record(form, GRANT, "sg.runner.grant.v2")
            operator = self.pair["operator"]
            require(grant["approver"] == actor and grant["pair"] == self.pair["id"] and grant["operator"] == operator
                    and uint(grant["issuedAt"]) == at, "grant-binding")
            a.guard(grant, a.lease, at, launch=True)
            use = uint(a.state["proof_end"])
            launch = min(at + 300 * NS, uint(a.session(actor, at)["expiry"]),
                         uint(a.session(operator["actor"], at)["expiry"]), uint(a.state["map"]["exclusive_expiry"]), use)
            require(at < launch == uint(grant["launchUntil"]) and use == uint(grant["useUntil"]), "grant-expiry")
            require(self.pair["id"] not in a.spent_pairs, "pair-replay")
            a.spent_pairs.add(self.pair["id"])
            self.grant = grant
            self.state = "issued"

    def consume(self, lease, at, *, uid, intent, lease_available):
        a = self.authority
        with a.lock:
            require(self.state == "issued" and lease_available is True and a.active_lease is None, "lease-contention")
            require(uid == self.grant["operator"]["uid"] == a.state["attested_peer_uid"] and intent["lease"] == lease
                    and intent["grant_sha256"] == pin(self.grant) and uint(intent["durable_at"]) == at, "lease-intent")
            a.guard(self.grant, lease, at, launch=True)
            require(self.grant["id"] not in a.consumed_grants, "grant-replay")
            self.intent = canonical(intent)
            grant_bytes = canonical(self.grant)
            a.store.consume(self.grant["id"], grant_bytes, self.intent, a.domain)
            a.active_lease = self.lease = deepcopy(lease)
            a.consumed_grants[self.grant["id"]] = grant_bytes, self.intent
            self.state = "intent"

    def guarded(self, previous, after, at, *, preflight=None):
        a = self.authority
        with a.lock:
            require(self.state == previous, "lifecycle-order")
            try:
                a.custody_guard(self.grant, self.lease, self.intent)
                a.guard(self.grant, self.lease, at, launch=True)
                if preflight is not None:
                    preflight()
            except ProtocolDenied:
                self.state = "stopped"
                a.fence(at)
                raise
            self.state = after

    def paused(self, at, shared, media, *, caller=None, covering_intent=True):
        def preflight():
            require(caller is None or caller == shared["profile"]["inventory"]["supervisor"], "host-actor")
            require(covering_intent is True and self.intent is not None, "host-allocation-intent")
            check_deadline("paused", uint(json.loads(self.intent)["durable_at"]), at)
            validate_media(media["manifest"], bytes.fromhex(media["manifest_bytes_hex"]), media["authentication"],
                           media["effective"], shared["media"]["manifest"]["signer"])

        with self.authority.lock:
            self.guarded("intent", "paused", at, preflight=preflight)
            self.media_graphs += 1
            self.paused_allocations += 1

    def unpause(self, at, approved, observed):
        def preflight():
            validate_host_inventory(approved, observed, self.lease, covering_intent=self.intent is not None)

        with self.authority.lock:
            self.guarded("paused", "booted", at, preflight=preflight)
            self.unpaused_at = at
            self.unpauses += 1

    def receive_source(self, at, protocol, transcript, invocation, approved_guest, observed_guest, *, hello_at):
        with self.authority.lock:
            require(self.state == "booted" and self.source is None, "lifecycle-order")
            try:
                self.authority.custody_guard(self.grant, self.lease, self.intent)
                self.authority.guard(self.grant, self.lease, at, launch=True)
                check_deadline("hello", self.unpaused_at, hello_at)
                check_deadline("ready", hello_at, at)
                require(protocol.source_state == "unready" and protocol.binding.attempt.hex() == self.lease["attempt"]
                        and protocol.binding.manifest.hex() == self.grant["scope"]["manifest"], "ready-binding")
                validate_invocation(invocation, protocol.pins["invocation"])
                validate_guest_confinement(approved_guest, observed_guest)
                for direction, raw in transcript:
                    require(tuple(frame.encode() for frame in protocol.feed(direction, raw)) == (raw,), "ready-transcript")
                require(protocol.source_state == "ready", "ready-pin")
            except ProtocolDenied:
                self.state = "stopped"
                self.authority.fence(at)
                raise
            self.source = protocol

    def _require_ready_source(self):
        require(self.source is not None and self.source.source_state == "ready", "ready-pin")

    def start_intent(self, at):
        with self.authority.lock:
            require(self.source is not None, "ready-pin")
            self.guarded("booted", "start_intent", at, preflight=self._require_ready_source)
            self.start_intents += 1

    def send(self, at, *, h0, h1, g0, same_boot, error):
        a = self.authority
        with a.lock:
            require(self.state == "start_intent" and self.possible_sends == 0, "start-single-use")
            try:
                require(same_boot is True and 0 <= error <= 10_000_000 and h0 <= h1 <= at, "start-clock")
                a.custody_guard(self.grant, self.lease, self.intent)
                a.guard(self.grant, self.lease, at, launch=True)
                self._require_ready_source()
                expiries = [uint(a.state["map"]["exclusive_expiry"]), uint(self.grant["launchUntil"])]
                for actor, role in ((self.grant["operator"]["actor"], "operator"), (self.grant["approver"], "approver")):
                    expiries.extend((uint(a.session(actor, at)["expiry"]), uint(a.state["permissions"][role]["expiresAt"])))
                designation = a.state["dual_role_designation"]
                if designation is not None:
                    expiries.append(uint(designation["expiresAt"]))
                self.cutoff = guest_cutoff(h0, h1, g0, min(expiries), a.deadline)
                self._g0 = g0
            except ProtocolDenied:
                self.state = "stopped"
                a.fence(at)
                raise
            self.state = "possible_start"
            self.possible_sends += 1

    def accept(self, at, *, guest_tick, shutdown, ordered):
        a = self.authority
        with a.lock:
            if (self.state != "possible_start" or shutdown is not True or ordered is not True
                    or not self._g0 <= guest_tick < self.cutoff):
                self.state = "stopped"
                a.fence(at)
                raise ProtocolDenied("start-guard")
            self.guarded("possible_start", "accepted", at, preflight=self._require_ready_source)
            self.accepted_starts += 1

    def execute(self, at):
        self.guarded("accepted", "executed", at, preflight=self._require_ready_source)
        self.first_executions += 1

    def collect(self, approved, observed):
        with self.authority.lock:
            require(self.state == "executed", "collection-order")
            validate_guest_confinement(approved, observed)
            self.collections += 1


def validate_guest_confinement(approved, observed):
    require(observed == approved and observed["approved_fixture_imports_only"] is True
            and observed["artifact_link_count"] == 1 and observed["effective_caps"] == []
            and observed["network_interfaces"] == 0 and observed["no_new_privs"] is True
            and observed["observer_workload_access"] is False and observed["source"] == "exact_readonly_noexec"
            and observed["scratch"] == "attempt_local_nodev_nosuid_noexec"
            and observed["writer_inventory"] == "closed_before_artifact_collection"
            and 0 < uint(observed["workload_uid"]) < 2**32 - 1 and 0 < uint(observed["workload_gid"]) < 2**32 - 1,
            "guest-confinement")


SETUP_WINDOWS = {"paused": 30 * NS, "hello": 60 * NS, "ready": 120 * NS, "overall": 600 * NS}


def check_deadline(kind, origin, event):
    window = SETUP_WINDOWS[kind]
    require(0 <= origin <= event < origin + window <= MAX_U64, "lifecycle-deadline")


def inspect_raw(raw, detector):
    require(type(raw) is bytes and len(raw) <= MAX_STREAM, "inspection-aggregate")
    try:
        verdict = detector(raw)
    except Exception:  # Detector messages may contain inspected bytes.
        verdict = None
    require(verdict is True, "inspection-withheld")


def teardown_window(origins, *, remaining, forced_at, absence_at):
    origin = min(origins)
    require(0 <= origin <= MAX_U64 - 30 * NS, "teardown-clock")
    require(not remaining or forced_at is not None and origin <= forced_at <= origin + 5 * NS, "teardown-force")
    require(origin <= absence_at < origin + 30 * NS, "teardown-absence")
    return origin


def heartbeat_stop(last_verified, recognized_at):
    require(0 <= last_verified <= recognized_at <= last_verified + 2 * NS <= MAX_U64, "heartbeat-overrun")
    return last_verified


class ProducerCustody:
    """Synthetic operation ownership across invocation, fencing and late completion."""

    def __init__(self, lease, epoch, generation, scope):
        self.lease = deepcopy(lease)
        self.epoch = epoch
        self.generation = generation
        self.scope = deepcopy(scope)
        self.operations = {}
        self.live_resources = {}
        self.fenced_at = None
        self.sealed_at = None

    def reserve(self, op, at, *, durable_intent):
        require(self.fenced_at is None and durable_intent is True and op["op"] not in self.operations
                and op["lease"] == self.lease and op["producerEpoch"] == self.epoch and op["state"] == "intended"
                and op["reservation"] == pin(self.scope) and op["class"] == self.scope["class"], "producer-reservation")
        self.operations[op["op"]] = deepcopy(op), at

    def invoke(self, identity, at):
        op, recorded = self.operations.get(identity, ({}, at))
        require(self.fenced_at is None and op.get("state") == "intended" and recorded < at, "producer-invocation")
        op["state"] = "pending"

    def fence(self, at):
        if self.fenced_at is None:
            self.fenced_at = at

    def resolve(self, identity, *, resources, channels_closed, no_future_effect):
        op, _ = self.operations.get(identity, ({}, None))
        require(self.fenced_at is not None and self.sealed_at is None and op.get("state") in ("intended", "pending")
                and channels_closed is True and no_future_effect is True, "producer-unresolved")
        for item in resources:
            require(item["domain"] == self.lease["domain"] and item["lease"] == self.lease["id"]
                    and item["class"] == op["class"] and item["locator"].startswith(self.scope["locator"] + "/")
                    and item["lineage"], "producer-resource")
        adopted = {item["object"]: deepcopy(item) for item in resources}
        require(len(adopted) == len(resources) and not self.live_resources.keys() & adopted.keys(), "producer-resource")
        self.live_resources.update(adopted)
        op["state"] = "accounted" if resources else "sealed_empty"
        op["resources"] = deepcopy(resources)

    def destroy(self, item):
        require(self.fenced_at is not None and self.live_resources.get(item["object"]) == item, "producer-resource")
        del self.live_resources[item["object"]]

    def seal(self, at, *, quiescent):
        require(self.fenced_at is not None and self.sealed_at is None and self.fenced_at <= at and quiescent is True
                and all(op["state"] in ("accounted", "sealed_empty") for op, _ in self.operations.values()),
                "producer-unresolved")
        self.sealed_at = at

    def census(self, at, remaining, *, current_generation, independently_covered):
        require(self.sealed_at is not None and self.sealed_at < at and independently_covered is True
                and current_generation == self.generation and set(remaining) == INVENTORY_CLASSES
                and not self.live_resources and all(value == 0 for value in remaining.values()), "producer-absence")


RECOVERY = frozenset("schema id blockedAttempt reason priorLease currentDomain recoveryOperator fencingGeneration issuedAt expiresAt".split())


def validate_recovery(observation, block, current):
    """Recheck sealed absence and recovery role at the simulated durable clear."""
    require(type(current) is dict and {"at", "domain", "generation", "challenge", "session", "map", "allow", "peer_uid"}
            <= current.keys(), "recovery-current-authority")
    at = current["at"]
    current_domain, current_generation = current["domain"], current["generation"]
    challenge, event, absence, seal = (observation[key] for key in ("challenge", "clear_event", "absence", "producer_seal"))
    bounded(challenge, RECOVERY, 4096, "sg.runner.recovery.v2")
    require(challenge == current["challenge"] and challenge["blockedAttempt"] == block["attempt"]
            and challenge["priorLease"] == block["prior_lease"] and challenge["currentDomain"] == current_domain
            and seal["currentDomain"] == current_domain and uint(challenge["fencingGeneration"]) == current_generation
            and current_generation > uint(block["old_generation"]), "recovery-challenge")
    resolved = observation["resolution"]
    require(all(resolved[key] is True for key in ("callback_channel_closed", "existing_pending_at_crash", "old_epoch_fenced",
                "no_late_create_or_expose_possible")) and resolved["verified_in_domain"] == current_domain
            and resolved["independent_observer"] == seal["observer"] and any(op["op"] == resolved["journaled_op"]
                and op["state"] == resolved["terminal_state"] for op in seal["operations"]), "recovery-resolution")
    validate_producer_seal({"seal": seal, "absence": absence, "fence_generation": str(current_generation),
                            "planned_epoch": block["old_epoch"], "intents": seal["operations"]},
                           block["prior_lease"], domain=current_domain)
    require(event["clears_attempt"] == block["attempt"] and event["absence"] == pin(absence)
            and event["challenge"] == pin(challenge) and uint(event["journal_sequence"]) > 0, "recovery-event")
    operator = challenge["recoveryOperator"]
    actor, session, mapping, permit = operator["actor"], current["session"], current["map"], current["allow"]
    require(session is not None and session["id"] == actor["session"] and live_session(session, actor, current_domain, at)
            and mapping is not None and str(current["peer_uid"]) == operator["uid"] == mapping["uid"]
            and mapping["epoch"] == operator["mapEpoch"]
            and mapping["principal"] == actor["principal"] and "recovery" in mapping["roles"] and mapping["revoked"] is False,
            "recovery-operator")
    require(permit is not None and permit.get("revoked", False) is False
            and permit["attempt"] == block["attempt"] and permit["operator"] == operator and permit["domain"] == current_domain
            and permit["role"] == "recovery" and permit["action"] == "clear_exact_block", "recovery-permission")
    issue = uint(challenge["issuedAt"])
    expiry = min(issue + 30 * NS, uint(permit["exclusive_end"]), uint(mapping["expiry"]), uint(session["expiry"]))
    require(uint(permit["from"]) <= issue and expiry == uint(challenge["expiresAt"])
            and issue < uint(absence["start"]) <= uint(absence["finish"]) <= uint(event["lo"]) <= at == uint(event["hi"]) < expiry,
            "recovery-deadline")
    epoch = uint(current_domain["authorityEpoch"]) + 1
    require(epoch <= MAX_U64, "recovery-epoch")
    return {"authorityEpoch": str(epoch), "block_cleared": True, "challenge_consumed": challenge["id"],
            "new_grant_required": True, "old_grants_invalid": True, "prior_outcome": block["prior_outcome"],
            "prior_record_sha256": sha(blob(block["prior_record"])).hex(),
            "recoveryOperator": deepcopy(operator), "currentDomain": deepcopy(current_domain),
            "journalSequence": event["journal_sequence"], "eventLo": event["lo"], "eventHi": event["hi"],
            "absence": event["absence"]}


def validate_host_inventory(approved, observed, lease, *, covering_intent):
    require(covering_intent is True and observed == approved | {"lease_epoch": lease["epoch"]}, "host-inventory")
    require(observed["manager_containment"] == "before_allocation"
            and observed["worker_placement"] == "within_reserved_scope_at_birth"
            and observed["inventory_coverage"] == "complete" and observed["egress"] == "denied"
            and observed["live_graph_equals_profile"] is True and observed["extra_objects"] == []
            and len({observed[name] for name in ("supervisor", "observer", "worker", "service_manager")}) == 4,
            "host-confinement")


def validate_media(manifest, signed_bytes, auth, effective, trusted_signer):
    require(canonical(manifest) == signed_bytes and auth["verified"] is True
            and auth["signed_bytes_sha256"] == sha(signed_bytes).hex(), "media-authentication")
    require(auth["signer"] == trusted_signer == manifest["signer"] == effective["signer"], "media-signer")
    base, boot, scratch = (effective[key] for key in ("base", "boot", "scratch"))
    require(base["held"] == base["attached"] and base["readonly"] is True and manifest["readonly"] is True
            and base["writable_aliases"] == 0 and base["verity"] == manifest["verity"], "media-base-custody")
    raw = blob(base["object"])
    require(raw == blob(manifest["image"]) and base["virtual_bytes"] == manifest["virtual_bytes"] == len(raw)
            and scratch["virtual_bytes"] == 2 * 1024**3, "media-base-bytes-or-size")
    require(effective["graph"] == manifest["graph"] and boot["fresh"] is True and scratch["fresh"] is True
            and len({base["held"], boot["id"], scratch["id"]}) == 3, "media-graph")
    charges = boot["charge"], scratch["charge"], effective["runtime_charge"]
    require(all(type(used) is int and 0 <= used <= ceiling for used, ceiling in zip(
        charges, (1024**3, 5 * 1024**3 // 2, 1024**3 // 2), strict=True))
        and effective["other_charge"] == 0 and sum(charges) <= 4 * 1024**3, "media-physical-charge")
    require(all(effective[k]["quota_scope"] == manifest["quota_scopes"][k] for k in ("boot", "scratch")), "media-quota")


def validate_invocation(observed, approved_pin):
    require(pin(observed) == approved_pin, "invocation-pin")
    for item in (observed["program"], observed["configuration"], *observed["dependencies"]):
        require(item["path"].startswith("/fixture/") and ".." not in item["path"].split("/"), "invocation-path")
        blob(item["object"])
    argv = tuple(bytes.fromhex(arg) for arg in observed["argv_hex"])
    require(argv and argv[0] == observed["program"]["path"].encode("ascii") and observed["cwd"] == "/fixture"
            and all(b"\0" not in arg for arg in argv), "invocation-arguments")
    return argv


def validate_producer_seal(producer, lease, *, domain=None):
    seal, absence = producer["seal"], producer["absence"]
    require(seal["lease"] == absence["lease"] == lease and absence["attempt"] == lease["attempt"]
            and absence["currentDomain"] == (domain or lease["domain"]), "producer-domain")
    require(seal["fencingGeneration"] == producer["fence_generation"]
            and seal["producerEpoch"] == producer["planned_epoch"] and seal["lost"] == absence["lost"] == "0"
            and seal["all_create_expose_channels_closed"] is True and seal["operations"] == producer["intents"],
            "producer-unresolved")
    seen_ops, seen_objects = set(), set()
    for op in seal["operations"]:
        require(op["op"] not in seen_ops and op["state"] in ("accounted", "sealed_empty") and op["lease"] == lease
                and op["producerEpoch"] == seal["producerEpoch"] and op["producer"] in seal["last_sequence"],
                "producer-operation")
        seen_ops.add(op["op"])
        require(op["state"] != "sealed_empty" or not op["resources"], "producer-operation")
        for item in op["resources"]:
            require(item["lease"] == lease["id"] and item["domain"] == lease["domain"]
                    and item["class"] == op["class"] and item["object"] not in seen_objects
                    and item["lineage"], "producer-resource")
            seen_objects.add(item["object"])
    require(absence["producerSealDigest"] == pin(seal) and set(absence["remaining"]) == INVENTORY_CLASSES
            and all(type(count) is int and count == 0 for count in absence["remaining"].values())
            and uint(seal["sealed_at"]) < uint(absence["start"]) <= uint(absence["finish"]), "producer-absence")


def validate_resource_bindings(graph, shared):
    producer, lease, intent, time = (graph[key] for key in ("producer", "lease", "intent", "time"))
    profile = shared["profile"]
    media = producer.get("effective_media", shared["media"])
    inventory = producer.get("effective_inventory", profile["inventory"])
    validate_host_inventory(profile["inventory"], inventory, lease, covering_intent=intent["lease"] == lease)
    validate_media(media["manifest"], bytes.fromhex(media["manifest_bytes_hex"]), media["authentication"], media["effective"],
                   shared["media"]["manifest"]["signer"])
    reservation = producer.get("reservation")
    if reservation is None:
        return
    op, = producer["intents"]
    host = graph["facts"]["host"]
    require(intent["producerEpoch"] == producer["planned_epoch"] == op["producerEpoch"]
            and intent["fencingGeneration"] == producer["fence_generation"] and intent["allocationOp"] == op["op"]
            and intent["reservation"] == op["reservation"] == pin(reservation) and op["class"] == reservation["class"]
            and intent["namespace"] == reservation["namespace"] and lease["attempt"] in intent["namespace"]
            and host["effective_inventory"] == pin(inventory) and host["effective_media"] == pin(media), "resource-reservation")
    resources = op["resources"]
    require(op["state"] == "accounted" and len(resources) == 2
            and all(item["locator"].startswith(reservation["locator"] + "/") and item["object"] == item["lineage"]
                    for item in resources)
            and [item["object"] for item in resources] == [media["effective"][key]["id"] for key in ("boot", "scratch")],
            "resource-lineage")
    ticks = {key: uint(value) for key, value in producer["operation_ticks"].items()}
    require(ticks["intent"] == uint(intent["durable_at"]) == uint(time["intent"])
            < ticks["pending"] < ticks["invoke"] < ticks["accounted"] < uint(time["paused"])
            and ticks["fence"] == uint(time["drainLatest"]) < ticks["channels_quiescent"]
            <= ticks["final_counters"] <= ticks["sealed"] == uint(time["producer_sealed"])
            <= ticks["released"] < uint(producer["absence"]["start"]), "resource-chronology")
    correlation = producer["terminal_correlation_attachment"]
    require(correlation["attempt"] == lease["attempt"] and correlation["boot"] == lease["domain"]["boot"]
            and all(row["correlation"] == pin(correlation) and row["guestBoot"] == correlation["guestBoot"]
                    and row["scope"] == correlation["scope"] and uint(row["receivedAt"]) <= uint(correlation["through"])
                    for row in graph["terminal"]["observations"]), "resource-terminal-correlation")


def validate_terminal(terminal, transport, lease, first_execution, deadline):
    require(all(terminal[key] is True for key in ("armed_before_release", "correlation_covers_event", "eof_and_local_drain",
                "fenced_permanently", "graceful_peer_shutdown", "same_scope", "writer_closed"))
            and terminal["trailing_or_unread_bytes"] == 0, "terminal-finality")
    points = terminal["observations"]
    require(len(points) >= 2 and points[0]["event"] == "populated" and points[1]["event"] == "permanent_empty",
            "terminal-observation")
    populated, empty = points[:2]
    latest = uint(terminal["latest_completion"])
    for index, point in enumerate(points, 1):
        require(point["attempt"] == lease["attempt"] and point["hostBoot"] == lease["domain"]["boot"]
                and point["lost"] == "0" and uint(point["sequence"]) == index
                and all(point[k] == populated[k] for k in ("guestBoot", "scope", "producer", "method", "correlation"))
                and first_execution <= uint(point["eventLo"]) <= uint(point["eventHi"]) <= uint(point["receivedAt"]) <= latest,
                "terminal-attribution")
    require(uint(populated["eventLo"]) == first_execution and uint(populated["receivedAt"]) < uint(empty["eventLo"])
            and transport == empty["guestBoot"], "terminal-correlation")
    require(set(terminal["initial_counters"]) == COUNTERS and all(v == 0 for v in terminal["initial_counters"].values())
            and terminal["final_guest_counters"] == "same_complete_initial_counters_at_drain"
            and terminal["final_host_counters"] == "same_complete_initial_counters_at_quiescence", "terminal-counters")
    drain_deadline(uint(empty["eventLo"]), deadline, latest)


def inspect_blobs(graph, shared, detector, capture_chunks, metadata):
    candidate, facts = graph["candidate"], graph["facts"]
    required = {"0", "1"} | {str(item["index"]) for item in shared["invocation"]["artifacts"] if item["required"]}
    width = 2 + len(shared["invocation"]["artifacts"])
    policy = shared["policy"]
    require(callable(detector) and getattr(detector, "policy_pin", None) == pin(policy["detector"]), "inspection-detector")
    for raw in metadata:
        inspect_raw(raw, detector)
    inspect_raw(canonical(facts["guest"]), detector)
    captured, admitted = [], []
    for key, rows, sink in (("capture_blobs", facts["guest"]["result_inventory"], captured),
                            ("admitted_blobs", candidate["streams"], admitted)):
        offered = graph[key]
        require(len(rows) == width <= 18 and required <= offered.keys() <= {str(i) for i in range(width)},
                "inspection-required-output")
        total = 0
        for index, row in enumerate(rows):
            label = str(index)
            require(row.keys() == STREAM_FACT and row["index"] == label, "inspection-stream")
            size = uint(row["bytes"])
            total += size
            require(total <= MAX_STREAM, "inspection-aggregate")
            if label in offered:
                chunks = capture_chunks.get(label) if key == "capture_blobs" else None
                if chunks is not None:
                    require(all(type(chunk) is bytes for chunk in chunks)
                            and sum(map(len, chunks)) <= MAX_STREAM, "inspection-aggregate")
                    supplied = b"".join(chunks)
                    inspect_raw(supplied, detector)
                raw = blob(offered[label], cap=size)
                if chunks is not None:
                    require(raw == supplied, "inspection-byte-binding")
                require(len(raw) == size and sha(raw).hex() == row["digest"], "inspection-byte-binding")
                require(row["disposition"] == "exact" and row["transform"] is None
                        or key == "admitted_blobs" and row["disposition"] == "derivative", "inspection-disposition")
                if chunks is None:
                    inspect_raw(raw, detector)
                sink.append((label, raw))
            else:
                require(row["disposition"] == "absent" and size == 0 and row["digest"] is row["transform"] is None,
                        "inspection-absent")
    inspection = facts["inspection"]
    require(inspection["coverage"] == "clear" and inspection["policy"] == pin(policy)
            and inspection["detector"] == pin(policy["detector"]) and inspection["decisions"] == candidate["streams"],
            "inspection-policy")
    derivatives = [row for row in candidate["streams"] if row["disposition"] == "derivative"]
    if not derivatives:
        require(captured == admitted and inspection["volatile_derivative_join"] is None, "inspection-exact")
    else:
        require(len(derivatives) == 1 and facts["assertion"]["supports_derivative"] is True, "inspection-derivative")
        row, = derivatives
        index = row["index"]
        originals, outputs = dict(captured), dict(admitted)
        original, output = originals.pop(index), outputs.pop(index)
        transform = row["transform"]
        require(originals == outputs and inspection["volatile_derivative_join"] == {
            "input": sha(original).hex(), "output": sha(output).hex(), "transform": transform,
            "retain_original_digest": False}, "inspection-derivative")
        transforms = policy["transform"]
        if transform == pin(transforms["strip_angles"]):
            exact = original.replace(b"<", b"").replace(b">", b"")
        else:
            repetitions = transforms["repeat_first"]["repeat"]
            require(transform == pin(transforms["repeat_first"]) and 0 <= repetitions <= MAX_STREAM - len(original),
                    "inspection-transform")
            exact = original[:1] * repetitions + original
        require(exact == output, "inspection-transform")
    return tuple(admitted)


@dataclass(frozen=True, slots=True)
class StagedAdmission:
    attempt: str
    candidate: bytes = field(repr=False)
    grant: bytes = field(repr=False)
    intent: bytes = field(repr=False)
    receipts: tuple[tuple[str, bytes], ...] = field(repr=False)
    artifacts: tuple[tuple[str, bytes], ...] = field(repr=False)
    links: tuple[tuple[str, str], ...]
    staged_at: int


def prepare_admission(graph, shared, detector, *, capture_chunks=None, metadata=()):
    try:
        return _prepare_admission(graph, shared, detector, capture_chunks or {}, metadata)
    except (KeyError, TypeError, IndexError, UnicodeError, OverflowError):
        raise ProtocolDenied("fixture-graph-shape") from None


def _prepare_admission(graph, shared, detector, capture_chunks, metadata):
    """Validate the complete synthetic joins and retain only inspected projection bytes."""
    scope, lease, time = (graph[key] for key in ("scope", "lease", "time"))
    candidate, receipts, facts = (graph[key] for key in ("candidate", "receipts", "facts"))
    require(scope.keys() == SCOPE and all(is_hex(value, 32 if key == "audit" else 64) for key, value in scope.items()),
            "scope-shape")
    require(all(scope[key] == pin(shared[key]) for key in ("baseline", "profile", "policy", "case", "fixture", "oracle", "candidate"))
            and scope["manifest"] == pin(graph["bind"]) and scope["decision"] == pin(graph["decision"])
            and scope["proof"] == pin(graph["proof"]) == graph["bind"]["proof"], "scope-pins")
    grant = graph["authority"]["grant"]
    require(candidate["scope"] == grant["scope"] == scope and candidate["attempt"] == lease["attempt"]
            and candidate["lease"] == graph["intent"]["lease"] == lease and lease["grant"] == grant["id"]
            and candidate["grant"] == graph["intent"]["grant_sha256"] == pin(grant)
            and candidate["provenance"] == "proof_only", "candidate-bindings")
    raw_candidate = bounded(candidate, CANDIDATE, 16_384, "sg.runner.evidence.v2")
    seal = graph["producer"]["seal"]
    absence = graph["producer"]["absence"]
    validate_resource_bindings(graph, shared)
    validate_producer_seal(graph["producer"], lease)
    require(seal["sealed_at"] == time["producer_sealed"] and absence["finish"] == time["absence_complete"]
            and facts["absence"] == absence, "terminal-absence")
    deadline = uint(time["attemptDeadline"])
    staged_at, drain, absent = map(uint, (time["staged"], time["drainLatest"], time["absence_complete"]))
    validate_terminal(graph["terminal"], facts["guest"]["guest_boot"], lease, uint(time["first_execution"]), deadline)
    require(deadline == uint(time["intent"]) + 600 * NS and drain < uint(seal["sealed_at"]) < absent <= staged_at < deadline
            and drain == uint(graph["terminal"]["latest_completion"]) and absent < uint(time["teardownOrigin"]) + 30 * NS,
            "lifecycle-order")
    require(facts["guest"]["terminal"] == graph["terminal"]["observations"][1], "terminal-receipt")
    argv = validate_invocation(shared["invocation"], graph["bind"]["invocation"])
    host, guest = facts["host"], facts["guest"]
    require(host["argv_hex"] == [arg.hex() for arg in argv] and host["argv"] == [arg.decode("ascii") for arg in argv]
            and host["cwd"] == shared["invocation"]["cwd"] and host["environment"] == shared["invocation"]["environment"]
            and host["executable"] == shared["invocation"]["program"]["object"]["sha256"]
            and host["intent"] == pin(graph["intent"]) and host["host_boot"] == lease["domain"]["boot"]
            and host["bind"] == scope["manifest"] and host["transport"] == guest["transport"]
            and host["image"] == shared["profile"]["media_manifest"] == pin(shared["media"]["manifest"])
            and host["invocation"] == guest["invocation"] == graph["bind"]["invocation"]
            and host["source"] == guest["source"] == graph["bind"]["source"]
            and host["profile"] == guest["profile"] == scope["profile"], "receipt-runtime-bindings")
    require((host["drain"], host["authority_order"], host["ready"], host["membership"], host["counters"]) ==
            ("verified", "valid", "matched", "complete", "initial_final_complete_clear")
            and (guest["mount"], guest["stop"], guest["writers"]) == ("read_only_exact", "normal_clear", "closed"),
            "receipt-runtime-outcome")
    require(guest["start"] == time["guest_accept"] and guest["first_execution"] == time["first_execution"]
            and host["sync_ack_guest_boottime"] == time["guest_validated_sync"], "receipt-runtime-order")
    require(candidate["exitCode"] == guest["exit_code"] and uint(candidate["exitCode"]) <= 255
            and candidate["outcome"] == ("normal_zero" if candidate["exitCode"] == "0" else "normal_nonzero"),
            "candidate-outcome")
    require(set(receipts) == set(facts) == set(candidate["receipts"]) == set(KINDS), "receipt-inventory")
    receipt_rows = []
    for kind in KINDS:
        receipt, payload = receipts[kind], facts[kind]
        try:
            raw = bounded(receipt, RECEIPT, 4096, "sg.runner.receipt.v2")
            trust = shared["profile"]["observer_methods"][kind]
            require(all(receipt[key] == trust[key] for key in ("producer", "method", "coverage")), "receipt-trust")
            from_tick, through = map(uint, (receipt["observedFrom"], receipt["observedThrough"]))
            require(uint(time["intent"]) <= from_tick <= through <= staged_at and receipt["lost"] == "0", "receipt-order")
            require(receipt["kind"] == kind and is_hex(receipt["id"], 32) and receipt["attempt"] == lease["attempt"]
                    and receipt["lease"] == lease and receipt["scope"] == scope and receipt["build"] == scope["candidate"]
                    and receipt["facts"] == pin(payload) and candidate["receipts"][kind] == sha(raw).hex(), "receipt-bindings")
            keys = RECEIPT_FACTS[kind]
            if kind == "host" and "effective_inventory" in payload:
                keys = keys | {"effective_inventory", "effective_media"}
            require(payload.keys() == keys, "receipt-fact-schema")
            if kind == "host":
                require(bool(payload["clock"]) and all(t == time[key] and from_tick <= uint(t) <= through
                                                      for key, t in payload["clock"].items()), "receipt-host-clock")
        except (KeyError, TypeError):
            raise ProtocolDenied("receipt-schema") from None
        receipt_rows.append((receipt["id"], raw))
    require(len({identity for identity, _ in receipt_rows}) == len(KINDS), "receipt-identity")
    assertion = facts["assertion"]
    require(assertion["case"] == scope["case"] and assertion["oracle"] == scope["oracle"]
            and assertion["expected"] == assertion["actual"] == candidate["outcome"]
            and assertion["depends_on"] == [sha(raw).hex() for _, raw in receipt_rows[:-1]]
            and assertion["artifacts"] == [row["digest"] for row in candidate["streams"]]
            and graph["links"] == [{"baseline": scope["baseline"], "criterion": assertion["criterion"]}], "assertion-bindings")
    artifacts = inspect_blobs(graph, shared, detector, capture_chunks, metadata)
    return StagedAdmission(lease["attempt"], raw_candidate, canonical(grant), canonical(graph["intent"]), tuple(receipt_rows), artifacts,
                           ((scope["baseline"], assertion["criterion"]),), staged_at)
