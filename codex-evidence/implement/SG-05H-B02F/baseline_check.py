import tempfile
from pathlib import Path
from test_runner_v2_fixture import FixtureOracles, FixtureAuthority, FixtureAttempt, FixtureStore, prepare_admission, pin, canonical

FixtureOracles.setUpClass()
g = FixtureOracles.graphs["base"]
s = FixtureOracles.shared
with tempfile.TemporaryDirectory() as directory, FixtureStore(Path(directory) / "db") as store:
    authority = FixtureAuthority(g)
    stage = prepare_admission(g, s)
    store.stage(stage)
    accepted = store.admit(stage, g["seal"], authority, int(g["seal"]["eventHi"]))
    print("B02-01", {"admitted": accepted, "consumed_grants": len(authority.consumed_grants),
                       "has_custody": authority.active_lease is not None, "candidate_rows": store.projection(stage.attempt)})
print("B02-02 staging without modeled detector:", bool(stage.artifacts))
r = FixtureOracles.summary["recovery"]
with tempfile.TemporaryDirectory() as directory, FixtureStore(Path(directory) / "db") as store:
    store.block(r["block"])
    authority = FixtureAuthority(g)
    action = FixtureAttempt(authority)
    action.open_pair(canonical(g["authority"]["pair"]), int(g["time"]["pair_open"]),
                     uid=g["authority"]["attested_peer_uid"])
    print("B02-03", {"durably_blocked": store.is_blocked(), "pair_opened": action.state == "open"})
    store.clear(r["block"]["attempt"], r, lambda: {
        "at": int(r["clear_event"]["hi"]), "current_domain": r["current_domain"],
        "current_generation": int(r["current_generation"]), "current_challenge": r["challenge"]["id"]})
    print("B02-03 durable tables:", sorted(row[0] for row in store.db.execute("SELECT name FROM sqlite_master WHERE type='table'")))
print("B02-04 baseline evidence uses a staged store marker for ambiguous commit and does not call replay during writer wait (source inspection).")
