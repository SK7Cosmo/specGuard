"""Remove each of the two synthetic predicates at collection in isolation."""

import io
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


def main(root):
    sys.path[:0] = [str(root), str(root / "tests")]
    import specguard.runner_v2_fixture as fixture
    from test_runner_v2_fixture import FixtureOracles

    collect = fixture.FixtureAttempt.collect
    validate = fixture.validate_guest_confinement
    cases = (
        ("CONFINEMENT-WRITER-REMAINS", "writer_inventory", "unknown_or_live"),
        ("CONFINEMENT-LINK-COUNT", "artifact_link_count", 2),
    )
    method = "test_frozen_inventory_and_media"
    for name, field, bad_value in cases:
        class Selected(FixtureOracles):
            @classmethod
            def setUpClass(cls):
                super().setUpClass()
                cls.cases = {name: cls.cases[name]}

        def run_selected():
            return unittest.TextTestRunner(stream=io.StringIO()).run(unittest.TestSuite([Selected(method)]))

        clean = run_selected()
        assert clean.testsRun == 1 and clean.wasSuccessful(), (name, clean.failures, clean.errors)
        accepted = []

        def omit_one_predicate(approved, observed):
            assert observed[field] == bad_value
            validate(approved, observed | {field: approved[field]})

        def collect_without_predicate(attempt, approved, observed):
            assert attempt.state == "executed" and attempt.collections == 0
            # Keep collection order and all other confinement checks active.
            with patch.object(fixture, "validate_guest_confinement", omit_one_predicate):
                collect(attempt, approved, observed)
            accepted.append(attempt.collections)

        with patch.object(fixture.FixtureAttempt, "collect", collect_without_predicate):
            result = run_selected()
        assert result.testsRun == 1 and not result.errors, (name, result.errors)
        assert len(result.failures) == 1 and accepted == [1], (name, result.failures, accepted)
        test, failure = result.failures[0]
        assert name in str(test) and "ProtocolDenied not raised" in failure, (test, failure)
        print(f"{name}: intact check passed; omitting {field} accepted one modeled collection "
              "and failed the corresponding denial assertion.")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(strict=True))
