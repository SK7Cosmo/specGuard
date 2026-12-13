"""Check assertion sensitivity with one synthetic enforcement control disabled per run."""

import io
import sys
import unittest
from pathlib import Path
from unittest.mock import patch


root = Path(sys.argv[1]).resolve(strict=True)
sys.path[:0] = [str(root), str(root / "tests")]

import specguard.runner_v2_fixture as fixture
import specguard.runner_v2_fixture_store as store
from test_runner_v2_fixture import FixtureOracles


def offered_recovery_roles(observation, block, current):
    roles = {key: observation[key] for key in ("session", "map", "peer_uid", "allow")}
    return validate_recovery(observation, block, current | roles)


def no_epoch_guard(handle, _domain):
    fixture.require(not handle.is_blocked(), "fixture-work-blocked")


def no_inventory_gate(_approved, _observed, _lease, *, covering_intent):
    fixture.require(covering_intent, "host-inventory")


def exposed_stage(handle, stage, seal, authority, at, *, surface="read"):
    if handle.projection(stage.attempt)[0] == 0 and not handle.is_blocked():
        return stage.candidate, fixture.canonical(seal), stage.links
    return replay(handle, stage, seal, authority, at, surface=surface)


def no_commit_attempt(handle):
    raise store.sqlite3.OperationalError("synthetic missing commit")


validate_recovery = store.validate_recovery
replay = store.FixtureStore.replay
controls = (
    ("admission-custody", fixture.FixtureAuthority, "custody_guard", lambda *args: None,
     "test_admission_requires_live_custody_and_authenticated_event", "condition='never-consumed'"),
    ("admission-journal", fixture.FixtureAuthority, "authenticate_event", lambda *args: None,
     "test_admission_requires_live_custody_and_authenticated_event", "condition='event-sequence-changed'"),
    ("detector-decision", fixture, "inspect_raw", lambda *args: None,
     "test_frozen_custody_and_receipts", "CUSTODY-DETECTOR-UNCERTAIN"),
    ("recovery-current-roles", store, "validate_recovery", offered_recovery_roles,
     "test_recovery_uses_current_authority_instead_of_offered_snapshot", "field='session'"),
    ("recovery-epoch", store.FixtureStore, "work_guard", no_epoch_guard,
     "test_recovery_epoch_blocks_admission_and_requires_fresh_dispatch", "^fixture-authority-epoch$"),
    ("inventory-unpause", fixture, "validate_host_inventory", no_inventory_gate,
     "test_frozen_inventory_and_media", "HOST-BIRTH-GAP"),
    ("staged-surface", store.FixtureStore, "replay", exposed_stage,
     "test_persistence_frozen_cases", "DB-STAGED"),
    ("ambiguous-without-commit", store.FixtureStore, "_commit", no_commit_attempt,
     "test_persistence_frozen_cases", "DB-AMBIGUOUS-COMMIT"),
)

for name, owner, member, replacement, test, marker in controls:
    class Selected(FixtureOracles):
        @classmethod
        def setUpClass(cls):
            super().setUpClass()
            if marker in cls.cases:
                cls.cases = {marker: cls.cases[marker]}

    suite = unittest.TestSuite([Selected(test)])
    with patch.object(owner, member, replacement):
        result = unittest.TextTestRunner(stream=io.StringIO()).run(suite)
    matching = [str(case) for case, error in result.failures if marker in str(case) or marker in error]
    assert matching and not result.errors, (name, result.failures, result.errors)
    print(f"{name}: detected by {test} ({marker})")
