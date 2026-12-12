"""Synthetic detector and optional attributable expected-versus-actual output."""

import json
import os
from pathlib import Path


class FixtureDetector:
    def __init__(self, mode, marker=b""):
        self.mode = mode
        self.marker = marker

    def __call__(self, data):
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
