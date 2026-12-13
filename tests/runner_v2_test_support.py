"""Synthetic detector and optional attributable expected-versus-actual output."""

import json
import os
from pathlib import Path


class FixtureDetector:
    def __init__(self, mode, marker=b"", *, policy_pin=None, observe_call=None, uncovered_call=None):
        self.mode = mode
        self.marker = marker
        self.policy_pin = policy_pin
        self.observe_call = observe_call
        self.uncovered_call = uncovered_call
        self.calls = 0

    def __call__(self, data):
        self.calls += 1
        if self.observe_call is not None:
            self.observe_call(data)
        if self.calls == self.uncovered_call:
            return None
        if self.mode in ("error", "unavailable_or_error"):
            raise RuntimeError("synthetic detector error")
        if self.mode in ("uncertain", "coverage_unknown", "unavailable"):
            return None
        if self.mode in ("clear", "covered"):
            return not self.marker or self.marker not in data
        return None


def observe(case, expected, actual):
    output = os.environ.get("SG_B01_CASE_OBSERVATIONS")
    if output:
        with Path(output).open("a", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps({"case": case, "expected": expected, "actual": actual},
                                    sort_keys=True, separators=(",", ":")) + "\n")


def trace(event, **facts):
    output = os.environ.get("SG_B02F_TRANSITIONS")
    if output:
        with Path(output).open("a", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps({"transition": event, **facts}, sort_keys=True, separators=(",", ":")) + "\n")
