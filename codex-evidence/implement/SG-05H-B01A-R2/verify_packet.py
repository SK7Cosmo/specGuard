"""Verify inert R2 oracle joins and discriminating controls with standard-library data checks."""

import csv
import hashlib
import json
import re
import struct
import sys
from copy import deepcopy
from pathlib import Path


DIR = Path(__file__).resolve().parent
KINDS = ("host", "guest", "absence", "inspection", "assertion")
CAP = 10 * 1024**2


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def serial(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def pin(value):
    return sha(serial(value))


def unique(pairs):
    result = dict(pairs)
    assert len(result) == len(pairs), "Duplicate JSON member"
    return result


def load(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def raw_blob(value):
    if "hex" in value:
        data = bytes.fromhex(value["hex"])
    else:
        unit = bytes.fromhex(value["repeat_hex"])
        assert len(unit) == 1 and 0 < value["repeat_count"] < CAP
        data = unit * value["repeat_count"] + bytes.fromhex(value["suffix_hex"])
    assert len(data) == value["length"] and sha(data) == value["sha256"], "Invalid byte attachment"
    return data


def checked_inventory(directory):
    entries = (directory / "SHA256SUMS").read_bytes()
    assert entries.endswith(b"\n") and b"\r" not in entries
    pins = {}
    for line in entries.decode("ascii").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9_.-]+)", line)
        assert match, line
        digest, name = match.groups()
        assert name not in {".", "..", "SHA256SUMS"} and name not in pins
        data = (directory / name).read_bytes()
        data.decode("utf-8")
        assert b"\r" not in data and data.endswith(b"\n") and not data.startswith(b"\xef\xbb\xbf")
        assert sha(data) == digest, f"Changed raw packet member {name}"
        pins[name] = digest
    assert set(pins) | {"SHA256SUMS"} == {p.name for p in directory.iterdir()}
    manifest = load(directory / "MANIFEST.json")
    assert pins == manifest["files"] | {"MANIFEST.json": pins["MANIFEST.json"]}
    return manifest, (sha(entries), pins["MANIFEST.json"])


def verify_inventory(root):
    manifest, identity = checked_inventory(DIR)
    for attachment in manifest["effective_attachments"]:
        path = root / attachment["path"]
        raw = path.read_bytes()
        if attachment.get("encoding") == "merged Git blob checkout CRLF normalized":
            raw = raw.replace(b"\r\n", b"\n")
        assert sha(raw) == attachment["sha256"], f"Attachment drift: {path.name}"
    for name in manifest["preserved_packets"]:
        checked_inventory(root / name)
    return manifest, identity


def companion(root, summary):
    directory = root / "codex-evidence/implement/SG-05H-B01A"
    case_ref = summary["source_companion"]
    row = next(r for r in load(directory / "positives.json") if r["case_id"] == case_ref["case_id"])
    for k in ("fixture_sha256", "expected_result_sha256"):
        assert row[k] == case_ref[k]
    catalog = {r["sha256"]: r for r in load(directory / "bytes.json")}
    frames = [bytes.fromhex(catalog[event["raw_bytes_sha256"]]["hex"])
              for event in row["fixture"]["events"] if "raw_bytes_sha256" in event]
    bodies = [frame[96:] for frame in frames]
    result = bodies[-1]
    assert struct.unpack("!BBH", result[:4]) == (0, 0, 4)
    decoded = list(struct.iter_unpack("!HBQ32s", result[4:]))
    streams = {}
    for body, frame in zip(bodies, frames):
        if frame[5] == 12:
            i, offset = struct.unpack("!HQ", body[:10])
            prior = streams.get(i, b"")
            assert offset == len(prior)
            streams[i] = prior + body[10:]
    for i, present, length, digest in decoded:
        if present:
            raw = streams.setdefault(i, b"")
            assert len(raw) == length and sha(raw) == digest.hex()
        else:
            assert i not in streams and length == 0 and digest == b"\0" * 32
    assert set(streams) == {0, 1, 3} and len(streams[3]) == 10
    return frames[:10], {str(i): raw for i, raw in streams.items()}


def verify_source(g, template):
    body = []
    sequence = (0, 0, 1, 2, 3, 4, 5, 6, 7, 1)
    kind = (1, 2, 3, 4, 4, 5, 4, 5, 6, 7)
    context = bytes.fromhex(g["lease"]["attempt"]) + template[0][32:64] + bytes.fromhex(pin(g["bind"]))
    for attachment, seq, tag in zip(g["frames_to_ready"], sequence, kind, strict=True):
        frame = raw_blob(attachment)
        assert frame[:8] == b"SGRP\x02" + bytes([tag, 0, 0])
        assert struct.unpack("!II", frame[8:16]) == (len(frame) - 96, seq)
        assert frame[16:96] == context
        body.append(frame[96:])
    assert body[0] == serial(g["bind"]) and body[1:] == [x[96:] for x in template[1:]]
    source = sha(body[3] + body[4] + body[6])
    assert source == g["bind"]["source"] == body[8].hex() == body[9].hex()
    assert g["facts"]["host"]["source"] == g["facts"]["guest"]["source"] == source
    assert g["facts"]["host"]["bind"] == pin(g["bind"])
    assert json.loads(template[0][96:])["source"] == source


def media_checks(media):
    declared, eff, auth = media["manifest"], media["effective"], media["authentication"]
    held = eff["base"]
    actual = raw_blob(held["object"])
    expected = raw_blob(declared["image"])
    return {
        "authentication": auth["verified"] and auth["signed_bytes_sha256"] == pin(declared)
                          and bytes.fromhex(media["manifest_bytes_hex"]) == serial(declared),
        "signer": auth["signer"] == declared["signer"] == eff["signer"],
        "base_bytes": actual == expected,
        "held_identity": held["held"] == held["attached"],
        "protected_base": held["readonly"] == declared["readonly"] and held["readonly"]
                          and held["verity"] == declared["verity"] and held["writable_aliases"] == 0,
        "graph": eff["graph"] == declared["graph"],
        "fresh": eff["boot"]["fresh"] and eff["scratch"]["fresh"],
        "distinct": eff["boot"]["id"] != eff["scratch"]["id"],
        "virtual": held["virtual_bytes"] == declared["virtual_bytes"] == len(expected)
                   and eff["scratch"]["virtual_bytes"] == 2 * 1024**3,
        "physical": eff["boot"]["charge"] <= 1024**3 and eff["scratch"]["charge"] <= 2684354560
                    and eff["runtime_charge"] <= 536870912 and eff["other_charge"] == 0
                    and sum((eff["boot"]["charge"], eff["scratch"]["charge"], eff["runtime_charge"])) <= 4 * 1024**3,
        "quota": all(eff[k]["quota_scope"] == declared["quota_scopes"][k] for k in ("boot", "scratch")),
    }


def check_authority(g, at, *, launch=False, revoked=()):
    at = int(at)
    a, scope, lease = g["authority"], g["scope"], g["lease"]
    grant, mapping = a["grant"], a["map"]
    actor = grant["operator"]["actor"]
    approver = grant["approver"]
    report = {}
    for role, identity in (("approver", approver), ("operator", actor)):
        session = a["sessions"][identity["session"]]
        expiry = session["expiry"]
        refresh = a.get("session_refresh")
        if refresh and refresh["id"] == identity["session"] and int(refresh["at"]) <= at:
            assert int(refresh["at"]) < int(expiry) == int(refresh["prior_expiry"])
            expiry = refresh["new_expiry"]
        report[role + "_session"] = (session["owner"] == identity["principal"] and
                                    session["domain"] == lease["domain"] and not session["revoked"] and at < int(expiry))
        permission = a["permissions"][role]
        report[role + "_permission"] = (permission["scope"] == scope and permission["principal"] == identity["principal"]
                                       and at < int(permission["expiresAt"]) and not permission["revoked"] and role not in revoked)
    if actor["principal"] == approver["principal"]:
        designation = a["dual_role_designation"]
        report["role_arrangement"] = (designation is not None and designation["scope"] == scope and
                                      designation["principal"] == actor["principal"] and at < int(designation["expiresAt"]))
    else:
        report["role_arrangement"] = actor["session"] != approver["session"]
    report["map"] = (mapping["principal"] == actor["principal"] and mapping["uid"] == grant["operator"]["uid"] and
                     mapping["epoch"] == grant["operator"]["mapEpoch"] and "operator" in mapping["roles"]
                     and not mapping["revoked"] and at < int(mapping["exclusive_expiry"]))
    report["use"] = at < int(grant["useUntil"])
    if launch:
        report["launch"] = at < int(grant["launchUntil"])
    return report


def check_grant(g, shared):
    a, scope, lease = g["authority"], g["scope"], g["lease"]
    grant, pair, bind = a["grant"], a["pair"], g["bind"]
    for key in ("baseline", "profile", "policy", "case", "fixture", "oracle", "candidate"):
        assert scope[key] == pin(shared[key])
    assert scope["manifest"] == pin(bind) and scope["decision"] == pin(g["decision"])
    assert g["decision"]["manifest"] == scope["manifest"]
    assert scope["proof"] == pin(g["proof"]) == bind["proof"] == g["decision"]["proof"]
    assert shared["profile"]["invocation"] == bind["invocation"] == pin(shared["invocation"])
    assert g["proof"]["invocation"] == bind["invocation"]
    assert shared["profile"]["media_manifest"] == g["facts"]["host"]["image"] == pin(shared["media"]["manifest"])
    assert g["facts"]["host"]["invocation"] == g["facts"]["guest"]["invocation"] == bind["invocation"]
    assert g["facts"]["host"]["executable"] == shared["invocation"]["program"]["object"]["sha256"]
    assert pair["scope"] == grant["scope"] == scope and pair["domain"] == grant["domain"] == lease["domain"]
    assert pair["operator"] == grant["operator"] and pair["id"] == grant["pair"] and grant["id"] == lease["grant"]
    assert grant["useUntil"] == a["proof_end"] == g["proof"]["window_end_exclusive"]
    op = grant["operator"]["actor"]["session"]
    ap = grant["approver"]["session"]
    map_exp = int(a["map"]["exclusive_expiry"])
    assert int(pair["expiresAt"]) == min(int(pair["issuedAt"]) + 300 * 10**9, int(a["sessions"][op]["expiry"]),
                                         map_exp, int(grant["useUntil"]))
    assert int(grant["launchUntil"]) == min(int(grant["issuedAt"]) + 300 * 10**9, int(a["sessions"][op]["expiry"]),
                  int(a["sessions"][ap]["expiry"]), map_exp, int(grant["useUntil"]))
    assert int(g["proof"]["window_start"]) <= int(pair["issuedAt"]) < int(grant["issuedAt"]) < int(pair["expiresAt"])
    assert int(grant["issuedAt"]) < int(grant["launchUntil"]) and int(grant["issuedAt"]) < int(g["time"]["intent"])
    assert [(row["action"], row["authn"], row["actor"]) for row in g["authority_actions"]] == [
        ("open_pair", "kernel_attested_local_operator", grant["operator"]["actor"]),
        ("approve_pair", "protected_same_origin_approver", grant["approver"]),
        ("deliver_grant", "kernel_attested_local_operator", grant["operator"]["actor"]),
        ("consume", "kernel_attested_local_operator", grant["operator"]["actor"])]
    assert all(check_authority(g, grant["issuedAt"], launch=True).values())
    assert g["intent"]["lease"] == lease and g["intent"]["grant_sha256"] == pin(grant)
    assert g["candidate"]["grant"] == g["seal"]["grant"] == pin(grant)
    assert g["seal"]["approver"] == grant["approver"] and g["seal"]["operator"] == grant["operator"]
    assert g["intent"]["durable_at"] == g["time"]["intent"] and g["facts"]["host"]["intent"] == pin(g["intent"])


def start_limit(g):
    t, a = g["time"], g["authority"]
    h0, h1, g0 = (int(t[k]) for k in ("sync_before_write","sync_ack_validated","guest_validated_sync"))
    assert h0 <= g0 <= h1 and h1 - h0 <= 250_000_000
    expiry = [int(a["map"]["exclusive_expiry"])] + [int(x["expiry"]) for x in a["sessions"].values()]
    expiry += [int(x["expiresAt"]) for x in a["permissions"].values()]
    if a["dual_role_designation"]:
        expiry.append(int(a["dual_role_designation"]["expiresAt"]))
    horizon = min(h1 + 2 * 10**9, int(t["attemptDeadline"]), int(a["grant"]["launchUntil"]), *expiry)
    return min(g0 + 2 * 10**9, horizon - (h1-g0) - 10_000_000)


def check_time(g):
    t = {k: int(v) for k,v in g["time"].items()}
    order = ("intent","paused","unpause","hello","ready","start_intent","sync_before_write","guest_validated_sync",
             "sync_ack_validated","start_send","host_write_shutdown","guest_accept","first_execution","terminalLo",
             "terminalHi","terminalReceived","drainLatest","producer_sealed","absence_complete","staged","durable")
    events = [t[k] for k in order]
    assert all(x < y for x,y in zip(events, events[1:])), order
    assert t["paused"]-t["intent"] < 30*10**9 and t["hello"]-t["unpause"] < 60*10**9
    assert t["ready"]-t["hello"] < 120*10**9 and t["attemptDeadline"] == t["intent"] + 600*10**9
    assert t["guest_accept"] < start_limit(g) and all(check_authority(g, t["guest_accept"], launch=True).values())
    assert t["drainLatest"] < min(t["terminalLo"]+15*10**9,t["attemptDeadline"])
    assert t["teardownOrigin"]==t["drainLatest"] and t["absence_complete"] < t["teardownOrigin"]+30*10**9
    assert t["durable"] < t["attemptDeadline"]
    populated, empty = g["terminal"]["observations"]
    assert int(populated["eventLo"]) == t["first_execution"] and int(empty["eventLo"]) == t["terminalLo"]
    assert populated["event"] == "populated" and empty["event"] == "permanent_empty"
    for point in (populated, empty):
        assert point["attempt"] == g["lease"]["attempt"] and point["lost"] == "0"
        assert int(point["eventLo"]) <= int(point["eventHi"]) <= int(point["receivedAt"]) < t["drainLatest"]
    assert g["producer"]["absence"]["producerSealDigest"] == pin(g["producer"]["seal"])
    assert t["producer_sealed"] < int(g["producer"]["absence"]["start"]) < t["absence_complete"]
    assert g["seal"]["eventHi"] == g["time"]["durable"] and int(g["seal"]["eventLo"]) <= t["durable"]

def receipt_faults(g, shared, positive_guest_keys):
    scope, lease, c, seal = (g[k] for k in ("scope", "lease", "candidate", "seal"))
    receipts, facts = g["receipts"], g["facts"]
    assert set(receipts) == set(facts) == set(KINDS)
    assert len({r["id"] for r in receipts.values()}) == 5
    result = set()
    for kind, r in receipts.items():
        assert r["kind"] == kind and r["schema"] == "sg.runner.receipt.v2"
        assert set(r) == set("schema id kind attempt lease scope producer build method observedFrom observedThrough coverage lost facts".split())
        assert r["facts"] == pin(facts[kind]), (kind, "typed payload digest")
        assert c["receipts"][kind] == pin(r), (kind, "enclosing graph digest")
        assert r["attempt"] == lease["attempt"] and r["build"] == scope["candidate"]
        assert 0 < len(serial(r)) <= 4096
        expected = shared["profile"]["observer_methods"][kind]
        result.update(k for k in ("producer","method","coverage") if r[k] != expected[k])
        if r["scope"] != scope:
            result.add("scope")
        if r["lease"] != lease:
            result.add("lease")
        if int(r["observedFrom"]) > int(r["observedThrough"]):
            result.add("observation_order")
        if r["lost"] != "0":
            result.add("observation_loss")
    if set(facts["guest"]) != positive_guest_keys:
        result.add("typed_facts")
    assert facts["assertion"]["depends_on"] == [pin(receipts[k]) for k in KINDS[:-1]]
    assert facts["assertion"]["case"] == scope["case"] and facts["assertion"]["oracle"] == scope["oracle"]
    assert facts["assertion"]["expected"] == facts["assertion"]["actual"] == c["outcome"]
    assert facts["assertion"]["artifacts"] == [r["digest"] for r in c["streams"]]
    assert facts["absence"] == g["producer"]["absence"]
    assert c["lease"] == seal["lease"] == lease and c["attempt"] == seal["attempt"] == lease["attempt"]
    assert c["scope"] == scope and seal["policy"] == scope["policy"] and seal["baseline"] == scope["baseline"]
    assert c["provenance"] == "proof_only" and seal["candidate"] == pin(c)
    assert 0 < len(serial(c)) <= 16_384 and 0 < len(serial(seal)) <= 4096
    assert g["links"] == [{"baseline": scope["baseline"], "criterion": facts["assertion"]["criterion"]}]
    for key in ("pair", "grant"):
        assert 0 < len(serial(g["authority"][key])) <= 4096
    assert set(c) == set("schema scope lease grant attempt receipts streams exitCode outcome provenance".split())
    assert set(seal) == set("schema attempt lease candidate grant approver operator policy baseline journalSequence eventLo eventHi".split())
    return result


def check_streams(g, shared):
    cap = {i: raw_blob(blob) for i,blob in g["capture_blobs"].items()}
    adm = {i: raw_blob(blob) for i,blob in g["admitted_blobs"].items()}
    facts, c = g["facts"], g["candidate"]
    approved = {"0", "1"} | {str(r["index"]) for r in shared["invocation"]["artifacts"] if r["required"]}
    assert approved <= cap.keys() == adm.keys() <= {"0","1","2","3"}
    assert g["facts"]["guest"]["exit_code"] == c["exitCode"]
    assert c["outcome"] == ("normal_zero" if c["exitCode"]=="0" else "normal_nonzero")
    assert facts["inspection"]["decisions"] == c["streams"]
    result = set()
    for label, data, rows in (("original", cap, facts["guest"]["result_inventory"]),
                               ("admitted", adm, c["streams"])):
        for i,row in enumerate(rows):
            ident = str(i)
            assert set(row) == {"index","bytes","digest","disposition","transform"}
            assert row["index"] == ident and len(rows) == 4
            if ident not in data:
                assert row == {"index":ident,"bytes":"0","digest":None,"disposition":"absent","transform":None}
            elif row["digest"] != sha(data[ident]) or int(row["bytes"]) != len(data[ident]):
                result.add(label+"_bytes")
    deriv = facts["inspection"]["volatile_derivative_join"]
    if deriv is not None:
        policy = shared["policy"]
        row = c["streams"][0]
        assert row["disposition"] == "derivative" and facts["assertion"]["supports_derivative"]
        assert deriv == {"input":sha(cap["0"]),"output":sha(adm["0"]),"transform":row["transform"],
                         "retain_original_digest":False}
        if row["transform"] == pin(policy["transform"]["strip_angles"]):
            assert adm["0"] == cap["0"].replace(b"<",b"").replace(b">",b"")
        else:
            assert row["transform"] == pin(policy["transform"]["repeat_first"])
            assert adm["0"] == cap["0"][:1] * policy["transform"]["repeat_first"]["repeat"] + cap["0"]
    else:
        if cap != adm:
            result.add("admitted_bytes")
    for kind, data in (("capture",cap),("admitted",adm)):
        if sum(map(len,data.values())) > CAP:
            result.add(kind+"_aggregate")
    return result


def verify_graphs(root, summary, variants):
    base, shared = summary["graph"], summary["shared"]
    assert summary["graph_sha256"] == pin(base)
    assert set(shared["profile"]["observer_methods"]) == set(KINDS)
    for binding in [shared["invocation"]["program"], shared["invocation"]["configuration"],
                    *shared["invocation"]["dependencies"]]:
        raw_blob(binding["object"])
    assert all(media_checks(shared["media"]).values())
    template, captured = companion(root, summary)
    assert captured == {i:raw_blob(value) for i,value in base["capture_blobs"].items()}
    assert len(base["capture_blobs"]) == 3
    gset = {"base": base} | {n:base | obj["replace"] for n,obj in variants.items()}
    faults = {
        "wrong-producer":{"producer"},"wrong-method":{"method"},"wrong-coverage":{"coverage"},
        "wrong-scope":{"scope"},"wrong-lease":{"lease"},"wrong-typed-facts":{"typed_facts"},
        "wrong-observed-order":{"observation_order"},"receipt-loss":{"observation_loss"},
        "agent-assertion":{"producer"},"wrong-artifact":{"admitted_bytes"},
        "admitted-plus1":{"admitted_aggregate"},
    }
    for name,g in gset.items():
        if name != "base":
            assert pin(g) == variants[name]["sha256"], name
        verify_source(g, template)
        check_grant(g, shared)
        check_time(g)
        graph_fault = receipt_faults(g, shared, set(base["facts"]["guest"]))
        graph_fault |= check_streams(g, shared)
        actual_authority = check_authority(g,g["seal"]["eventHi"])
        graph_fault |= {k for k,v in actual_authority.items() if not v}
        expected = faults.get(name,set())
        if name in ("role-expiry-equal","role-expiry-plus1"):
            expected = {"approver_permission"}
        elif name == "use-expired":
            expected = {"use"}
        assert graph_fault == expected, (name, sorted(graph_fault), sorted(expected))
    assert gset["agent-assertion"]["receipts"]["assertion"]["producer"] == shared["profile"]["upstream_guest_agent"]
    return gset


def recovery_faults(r, *, override=None):
    c, absence, event = r["challenge"], r["absence"], r["clear_event"]
    if override:
        absence = override.get("offered_absence", absence)
        event = override.get("clear_event", event)
    current = r["current_domain"] if not override else override.get("change_after_fresh_absence",{}).get("current_domain",r["current_domain"])
    generation = r["current_generation"] if not override else override.get("change_after_fresh_absence",{}).get("current_generation",r["current_generation"])
    allow = r["allow"] if not override else override.get("still_current_recovery_permission",r["allow"])
    session = r["session"] if not override else override.get("still_current_session",r["session"])
    mapping, op, seal = r["map"], c["recoveryOperator"], r["producer_seal"]
    lo, hi = int(event["lo"]), int(event["hi"])
    assert event["challenge"] == pin(c) and event["absence"] == pin(absence)
    assert allow["action"] == "clear_exact_block" and allow["attempt"] == c["blockedAttempt"]
    assert allow["operator"] == op and allow["domain"] == current
    assert int(allow["from"]) <= lo <= hi < int(allow["exclusive_end"])
    assert op["actor"] == {"principal":session["owner"],"session":session["id"]}
    assert session["domain"] == current and not session["revoked"] and hi < int(session["expiry"])
    assert op["uid"] == r["peer_uid"] == mapping["uid"] and op["mapEpoch"] == mapping["epoch"]
    assert mapping["principal"] == op["actor"]["principal"] and "recovery" in mapping["roles"]
    assert not mapping["revoked"] and hi < int(mapping["expiry"])
    assert int(c["expiresAt"]) == min(int(c["issuedAt"])+30*10**9, int(session["expiry"]),
                                      int(mapping["expiry"]),int(allow["exclusive_end"]))
    assert c["priorLease"] == absence["lease"] == seal["lease"] == r["block"]["prior_lease"]
    assert r["block"]["old_domain"] != r["current_domain"]
    assert r["block"]["old_generation"] != c["fencingGeneration"]
    assert absence["producerSealDigest"] == pin(seal)
    assert seal["operations"][0]["op"] == r["resolution"]["journaled_op"]
    assert seal["operations"][0]["state"] == r["resolution"]["terminal_state"] == "sealed_empty"
    assert seal["all_create_expose_channels_closed"] and seal["lost"] == absence["lost"] == "0"
    assert r["resolution"]["old_epoch_fenced"] and r["resolution"]["no_late_create_or_expose_possible"]
    assert not any(absence["remaining"].values())
    assert int(seal["sealed_at"]) < int(absence["start"]) <= int(absence["finish"]) < lo
    assertions = {
        "domain": c["currentDomain"] == absence["currentDomain"] == current,
        "generation": c["fencingGeneration"] == seal["fencingGeneration"] == generation,
        "fresh_absence": int(c["issuedAt"]) < int(absence["start"]),
        "expiry": hi < int(c["expiresAt"]),
    }
    return {k for k,v in assertions.items() if not v}


def verify_cases(root, manifest, summary, graphs):
    files = manifest["supplemental_case_files"]
    cases, ancestors = {}, {}
    for name in files:
        rows = load(DIR/name)
        cases.update({r["case_id"].removeprefix("B01AR2-"):r for r in rows})
        original = load(root/"codex-evidence/implement/SG-05H-B01A-R1"/name)
        ancestors.update({r["case_id"]:r for r in original})
    assert len(cases) == manifest["counts"]["supplemental"]
    assert {r["supersedes"] for r in cases.values() if "supersedes" in r} == set(ancestors)
    added = set()
    for key,c in cases.items():
        f = c["fixture"]
        assert c["fixture_sha256"] == pin(f) and c["expected_sha256"] == pin(c["expected"]), key
        assert f["graph_sha256"] == pin(graphs[f["graph"]])
        if "supersedes" in c:
            assert c["component"] == ancestors[c["supersedes"]]["component"]
            assert set(ancestors[c["supersedes"]]["clauses"]) <= set(c["clauses"])
        else:
            added.add(key)
            assert f["positive_or_reference_case"].removeprefix("B01AR2-") in cases
    assert len(added) == manifest["counts"]["added"]
    with (DIR/"traceability.csv").open(newline="",encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    refs = {r["clause_id"]:set(r["case_ids"].split()) for r in rows}
    assert len(refs)==len(rows)
    wire_ids = {"B01AR1-D-GUEST-GIT-OID","B01AR1-D-GUEST-DIRECTORY-CASEFOLD"}
    for clause,group in refs.items():
        assert group and group <= {c["case_id"] for c in cases.values()} | wire_ids, clause
    for c in cases.values():
        assert set(c["clauses"]) == {k for k,ids in refs.items() if c["case_id"] in ids}
    controls_check(cases, summary, graphs)
    supplemental_family_checks(cases, summary, graphs)
    return len(cases), len(added), len(rows)


def losing(report):
    return {key for key,val in report.items() if not val}


def controls_check(cases, summary, graphs):
    base = graphs["base"]
    t = base["time"]
    shared = summary["shared"]
    original_media = shared["media"]
    failures = {"SIGNER":"signer","BASE-DIGEST":"base_bytes","DESCRIPTOR":"held_identity",
                "WRITABLE-ALIAS":"protected_base","GRAPH":"graph","FRESHNESS":"fresh",
                "VIRTUAL":"virtual","PHYSICAL":"physical","QUOTA":"quota","AUTHENTICATION":"authentication",
                "OVERLAY-SCRATCH-ALIAS":"distinct"}
    for label,fault in failures.items():
        m = cases["MEDIA-"+label]["fixture"]["controls"]["only_changed_fact"]
        offered = deepcopy(original_media)
        current = offered[m["object"]]
        for part in m["path"][:-1]:
            current = current[part]
        current[m["path"][-1]] = m["value"]
        assert losing(media_checks(offered)) == {fault}
        assert cases["MEDIA-"+label]["expected"]["unpause_events"] == 0
    for label,field in (("INVOCATION-PIN","argv_hex"),("DEPENDENCY-IDENTITY","dependencies"),("EXECUTABLE-IDENTITY","program")):
        controls = cases["CONFINEMENT-"+label]["fixture"]["controls"]
        claim = controls["observed_invocation"]
        assert {k for k,v in shared["invocation"].items() if claim[k]!=v} == {field}
        assert pin(claim) != controls["approved_invocation_sha256"] == base["bind"]["invocation"]
        for component in [claim["program"], claim["configuration"], *claim["dependencies"]]:
            raw_blob(component["object"])
    for role in ("approver","operator"):
        key = "AUTH-RECHECK-START" if role=="approver" else "AUTH-RECHECK-START-OPERATOR"
        c = cases[key]
        steps = dict(c["fixture"]["steps"])
        assert c["fixture"]["controls"]["only_revoked_role"]==role
        before, after = (steps[k] for k in ("possible_start_send","guarded_acceptance"))
        assert int(before) < int(steps["effective_permission_loss"]) < int(after) < int(steps["attempt_resend"])
        assert not losing(check_authority(base,before,launch=True))
        assert losing(check_authority(base,after,launch=True,revoked=[role])) == {role+"_permission"}
        assert all(c["expected"][k]==0 for k in ("START_accepted","first_execution","workload_released","resends"))
    deadline = start_limit(base)
    assert int(graphs["start-minus1"]["time"]["guest_accept"]) == deadline - 1
    for key,delta in (("EQUAL",0),("PLUS1",1)):
        case = cases["START-CUTOFF-"+key]
        c = case["fixture"]["controls"]
        assert int(c["guest_accept_probe"]) == deadline + delta
        assert c["normal_success_suffix"] is False and case["expected"]["START_accepted"] == 0
    over = cases["START-RTT-OVER"]["fixture"]["controls"]
    assert int(over["h0"]) < int(over["g0"]) < int(over["h1"]) < int(over["consider_emission_after_h1"])
    assert int(over["h1"])-int(over["h0"]) == 250_000_001 and over["start_frame_sent_before_gate"] is False
    assert int(graphs["drain-minus1"]["time"]["drainLatest"]) == int(t["drainCutoff"])-1
    for key,delta in (("EQUAL",0),("PLUS1",1)):
        case = cases["TIME-DRAIN-"+key]
        assert int(case["fixture"]["controls"]["latest_drain_completion_probe"]) == int(t["drainCutoff"])+delta
        assert case["expected"]["admission_eligible"] is False
    case = cases["TIME-STOP-TIGHTENS"]
    x = case["fixture"]["controls"]
    first = min(int(x[k]) for k in ("known_stop","earlier_fault_occurrence_lower_bound"))
    force = first + 5*10**9
    assert str(force)==case["expected"]["computed_force_deadline"] and int(x["actual_force"])==int(x["fault_received"]) > force
    assert int(x["absence_finish"]) == first + 30*10**9 and case["expected"]["durably_blocked"]
    assert int(graphs["teardown-minus1"]["time"]["absence_complete"]) == int(t["teardownCutoff"])-1
    assert graphs["use-win"]["authority"]["grant"] == graphs["use-expired"]["authority"]["grant"]
    assert graphs["use-win"]["proof"] == graphs["use-expired"]["proof"]
    assert not losing(check_authority(graphs["launch-only"],t["durable"]))
    assert losing(check_authority(graphs["launch-only"],t["durable"],launch=True)) == {"launch"}
    projection = summary["persistence"]
    assert projection["complete"]==[1,1,1,len(base["admitted_blobs"]),1,1]
    assert cases["DB-ATOMIC"]["expected"]["stored_seal_sha256"] == pin(base["seal"])
    for kind, expected in (("admitted-equal",CAP),("admitted-plus1",CAP+1)):
        g = graphs[kind]
        assert sum(blob["length"] for blob in g["capture_blobs"].values()) < CAP
        assert sum(blob["length"] for blob in g["admitted_blobs"].values()) == expected
    a, b = graphs["alternate-same-attempt"], graphs["second-attempt-duplicate-receipt"]
    b_ok = graphs["second-attempt-unique"]
    assert a["lease"]==base["lease"] and pin(a["candidate"])!=pin(base["candidate"])
    assert int(base["seal"]["eventHi"]) < int(b["time"]["intent"])
    assert int(b["lease"]["epoch"]) > int(base["lease"]["epoch"]) and b["lease"]["id"] != base["lease"]["id"]
    assert b["authority"]["grant"]["id"] != base["authority"]["grant"]["id"]
    assert b["lease"]["attempt"] == b_ok["lease"]["attempt"] != base["lease"]["attempt"]
    ids = lambda g:{x["id"] for x in g["receipts"].values()}
    assert ids(a).isdisjoint(ids(base)) and ids(b_ok).isdisjoint(ids(base))
    assert ids(b) & ids(base) == {base["receipts"]["host"]["id"]}
    assert graphs["changed-byte-retry"]["lease"] == base["lease"]
    assert raw_blob(graphs["changed-byte-retry"]["admitted_blobs"]["0"]) != raw_blob(base["admitted_blobs"]["0"])
    replay = cases["DB-REPLAY-REVOKED-PROTECTED-READ"]
    policy = base["authority"]["protected_reader"]
    assert replay["fixture"]["controls"] == {
        "reader_scope": policy["scope"], "reader_session": policy["actor"]["session"],
        "reader_session_still_live":True,"permission_only":"revoked"}
    assert not policy["revoked"] and int(policy["expiresAt"]) > int(dict(replay["fixture"]["steps"])["process_exact_replay"])
    assert replay["expected"]["additions"]==projection["zero"] and not replay["expected"]["replay_disclosed"]
    r = summary["recovery"]
    assert pin(r) == summary["recovery_sha256"] and recovery_faults(r) == set()
    assert r["clear_effect"]["authorityEpoch"] == str(int(r["current_domain"]["authorityEpoch"])+1)
    assert r["clear_effect"]["prior_outcome"] == r["block"]["prior_outcome"]=="incomplete"
    assert sha(raw_blob(r["block"]["prior_record"])) == r["clear_effect"]["prior_record_sha256"]
    for label,proof in (("STALE-CLEAR-DOMAIN","domain"),("STALE-CLEAR-FENCE","generation"),
                        ("EXPIRY-EQUAL","expiry"),("PRECHALLENGE-ABSENCE","fresh_absence")):
        assert recovery_faults(r,override=cases["RECOVERY-"+label]["fixture"]["controls"]) == {proof}



def inherited_ready(root):
    original = root/"codex-evidence/implement/SG-05H-B01A"
    positives = {r["case_id"]:r for r in load(original/"positives.json")}
    catalog = {r["sha256"]:r for r in load(original/"bytes.json")}
    for fmt,width in (("sha1",20),("sha256",32)):
        fixture = positives[f"B01A-P-{fmt.upper()}-TRANSCRIPT"]["fixture"]
        objects = {}
        for item in fixture["fixture_context"]["git_inventory"]:
            raw = bytes.fromhex(catalog[item["bytes_sha256"]]["hex"])
            formatted = f'{item["kind"]} {len(raw)}'.encode("ascii")+b"\0"+raw
            assert hashlib.new(fmt,formatted).hexdigest()==item["git_oid"]
            objects[item["git_oid"]] = (item["kind"],raw)
        frames = [bytes.fromhex(catalog[e["raw_bytes_sha256"]]["hex"]) for e in fixture["events"]
                  if "raw_bytes_sha256" in e]
        ready_frames = [frame for frame in frames if frame[5] == 7]
        assert len(ready_frames) == 1
        source_frames = frames[:frames.index(ready_frames[0])+1]
        groups = {kind: [frame[96:] for frame in source_frames if frame[5] == kind] for kind in range(1,8)}
        bind = json.loads(groups[1][0])
        kind, commit = objects[bind["commit"]]
        assert kind=="commit" and commit.splitlines()[0] == b"tree "+bind["tree"].encode("ascii")

        def leaves(oid,prefix=b""):
            kind, tree = objects[oid]
            assert kind=="tree" and tree
            cursor = 0
            while cursor < len(tree):
                sep = tree.index(b" ",cursor)
                end = tree.index(b"\0",sep+1)
                mode, path = tree[cursor:sep],tree[sep+1:end]
                child = tree[end+1:end+1+width]
                cursor = end+1+width
                assert len(child)==width and path and b"/" not in path and mode in (b"40000",b"100644",b"100755")
                if mode==b"40000":
                    yield from leaves(child.hex(),prefix+path+b"/")
                else:
                    type_, payload = objects[child.hex()]
                    assert type_=="blob"
                    yield prefix+path, (mode==b"100755"), child, payload
        entry, content_total = [], 0
        reconstructed = {}
        for chunk in groups[5]:
            i, offset = struct.unpack("!IQ",chunk[:12])
            prior = reconstructed.get(i,b"")
            assert len(prior)==offset
            reconstructed[i] = prior + chunk[12:]
        selected = sorted(leaves(bind["tree"]))
        for i,(path, mode, oid, payload) in enumerate(selected):
            assert reconstructed.get(i,b"")==payload
            content_total += len(payload)
            entry.append(struct.pack("!IH",i,len(path))+path+bytes((mode,width))+oid+
                         struct.pack("!Q",len(payload))+hashlib.sha256(payload).digest())
        assert set(reconstructed) <= set(range(len(selected)))
        assert entry == groups[4] and struct.unpack("!IQ",groups[3][0]) == (len(entry),content_total)
        assert sha(b"".join(entry)) == bind["source"] == groups[6][0].hex() == groups[7][0].hex()


def supplemental_family_checks(cases, summary, graphs):
    """Confirm prefix use, expiry joins and custody scope on the inherited local controls."""
    base = graphs["base"]
    for c in cases.values():
        f = c["fixture"]
        assert f["observe_at"] and f["checkpoint_scope"].startswith("use fixture setup through named boundary")
        if "offered_seal_at_boundary" in f["controls"]:
            proposed = f["controls"]["offered_seal_at_boundary"]
            graph = graphs[f["graph"]]
            assert proposed["candidate"] == pin(graph["candidate"])
            assert proposed["grant"] == pin(graph["authority"]["grant"]) and proposed["lease"] == graph["lease"]
            assert int(proposed["eventLo"]) <= int(proposed["eventHi"])
    pair = base["authority"]["pair"]
    source = cases["AUTH-CANONICAL-DUPLICATE-KEY"]["fixture"]["controls"]["pair_json_hex"]
    duplicate = bytes.fromhex(source)
    assert json.loads(duplicate) == pair
    try:
        json.loads(duplicate,object_pairs_hook=unique)
    except AssertionError:
        pass
    else:
        raise AssertionError("Canonical duplicate probe did not reach the duplicate member check")
    assert cases["AUTH-PAIR-EXPIRY-EQUALITY"]["fixture"]["controls"]["confirm_at"] == pair["expiresAt"]
    assert all(check_authority(base,pair["expiresAt"],launch=True).values())
    for label,cutoff in (("PAUSED",30),("HELLO",60),("READY",120),("OVERALL",600)):
        for name,delta in (("MINUS1",-1),("EQUAL",0)):
            c = cases[f"TIME-{label}-{name}"]
            v = c["fixture"]["controls"]
            assert int(v["event_time"])-int(v["clock_origin"]) == cutoff * 10**9 + delta
            assert c["expected"]["advance"] == (delta < 0)
    canary = cases["CUSTODY-SPLIT-CANARY"]["fixture"]["controls"]
    target = bytes.fromhex(canary["known_fixture_marker_hex"])
    chunks = [bytes.fromhex(x) for x in canary["stream0_chunks_hex"]]
    assert all(target not in chunk for chunk in chunks) and target in b"".join(chunks)
    assert cases["CUSTODY-SPLIT-CANARY"]["expected"]["new_projections"] == summary["persistence"]["zero"]
    miss = cases["CUSTODY-REQUIRED-MISSING"]["fixture"]["controls"]
    assert miss["only_stream_changed"]==3 and miss["offered_stream"]["disposition"]=="absent"
    assert any(a["index"]==3 and a["required"] for a in summary["shared"]["invocation"]["artifacts"])
    for reason in ("HOST-MISSING","GUEST-MISSING","UNKNOWN-ATTRIBUTION","CPU-THROTTLE",
                   "MEMORY-OOM","TASK-DENIAL","QUOTA","TRUNCATION"):
        c = cases["TIME-FINAL-"+reason]
        assert len(c["fixture"]["controls"])==1 and c["expected"]["admission_eligible"] is False
        assert c["expected"]["finalized_as_normal"] is False
    for loss in ("APPROVER-ROLE","OPERATOR-ROLE","SHARED-SESSION","REQUIRED-SESSION","MAPPING",
                 "LEASE","DUAL-DESIGNATION","CANCEL","BASELINE","GRANT-USE"):
        first = cases[f"DB-{loss}-LOSS-FIRST"]
        second = cases[f"DB-{loss}-COMMIT-FIRST"]
        assert first["expected"]["projection_after"]==summary["persistence"]["zero"]
        assert second["expected"]["projection_after"]==summary["persistence"]["complete"]
        for row in (first,second):
            events = dict(row["fixture"]["steps"])
            loss_tick = events.get("effective_loss",events.get("proof_use_expires"))
            commit_tick = events.get("commit",events.get("durable_attempt"))
            assert (int(loss_tick)<int(commit_tick)) == (row is first)


def main():
    assert __debug__, "Run the fixture verifier without -O"
    root = Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path.cwd()
    manifest, identity = verify_inventory(root)
    inherited_ready(root)
    summary = load(DIR/"synthetic-baseline.json")
    graphs = verify_graphs(root, summary, load(DIR/"joined-variants.json"))
    cases, added, clauses = verify_cases(root, manifest, summary, graphs)
    print(f"Checked {len(graphs)} exact joined graph inputs, {cases} supplemental case pins "
          f"({added} additions), {clauses} reciprocal contract mappings")
    print("Validated source/READY, authority and clock order, isolated media and receipt faults, "
          "admitted-byte equality and plus one, alternate graphs and guarded recovery")
    print(f"Inventory SHA-256 {identity[0]}")
    print(f"Manifest SHA-256 {identity[1]}")


if __name__ == "__main__":
    main()
