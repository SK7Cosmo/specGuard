"""Contract-derived component oracles for SG-05C specification intake."""

import hashlib
import unittest
from pathlib import Path
from unittest.mock import patch

from specguard.specification import (
    AcceptedSpec,
    SpecFormat,
    SpecRejection,
    stage_specification,
)

MARKDOWN = (
    b"<!--\r\n## SG-R003\r\n### SG-R003-AC01\r\nIgnored.\r\n-->\r\n"
    b"~~~md\r\n## SG-R004\r\n~~~\r\n"
    b"## SG-R001\r\nD\xc3\xa9scription.  \r\nPriority: P0\r\n"
    b"### SG-R001-AC01\r\nResult one.  \r\n"
    b"## SG-R002\r\nSecond requirement.\r\n### SG-R002-AC01\r\nResult two."
)
YAML = b"""schema_version: 1
requirements:
  - id: SG-R101
    feature: Synthetic
    type: functional
    description: "An inert https://example.invalid/ description."
    priority: P1
    acceptance_criteria:
      - id: SG-R101-AC01
        expected: "An inert ../../sentinel string."
    verification_method: automated_test
    sources: ["../source.md#section"]
    depends_on: []
"""


class SpecificationTests(unittest.TestCase):
    def test_markdown_uses_top_level_sections_and_exact_byte_locations(self):
        spec = stage_specification(MARKDOWN, SpecFormat.MARKDOWN)
        self.assertIsInstance(spec, AcceptedSpec)
        self.assertEqual(spec.original, MARKDOWN)
        self.assertEqual(spec.sha256, hashlib.sha256(MARKDOWN).hexdigest())
        self.assertEqual([row.id for row in spec.requirements], ["SG-R001", "SG-R002"])
        first, second = spec.requirements
        self.assertEqual(first.priority, "P0")
        self.assertIsNone(second.priority)
        self.assertEqual(first.location.line, 9)
        self.assertEqual(
            spec.source(first.criteria[0].location),
            b"### SG-R001-AC01\r\nResult one.  \r\n",
        )
        moved = stage_specification(
            MARKDOWN.replace(b"\r\n", b"\n"), SpecFormat.MARKDOWN
        )
        self.assertNotEqual(spec.id, moved.id)
        self.assertEqual(spec.id, stage_specification(MARKDOWN, SpecFormat.MARKDOWN).id)

    def test_yaml_catalog_and_original_crlf_unicode_span(self):
        catalog = Path(__file__).resolve().parents[1] / "docs" / "REQUIREMENTS.yaml"
        spec = stage_specification(catalog.read_bytes(), SpecFormat.YAML)
        self.assertIsInstance(spec, AcceptedSpec)
        self.assertEqual(
            [r.id for r in spec.requirements], [f"SG-R{i:03}" for i in range(1, 55)]
        )
        self.assertEqual(sum(len(r.criteria) for r in spec.requirements), 68)
        source = YAML.replace(b"Synthetic", "Synthétique".encode()).replace(
            b"\n", b"\r\n"
        )
        spec = stage_specification(source, SpecFormat.YAML)
        self.assertIsInstance(spec, AcceptedSpec)
        self.assertEqual(spec.original, source)
        row = spec.requirements[0]
        self.assertTrue(spec.source(row.location).startswith(b"id: SG-R101\r\n"))
        self.assertEqual(
            spec.source(row.criteria[0].location),
            b'id: SG-R101-AC01\r\n        expected: "An inert ../../sentinel string."',
        )

    def test_references_are_inert_and_rejected_values_have_no_component_sinks(self):
        with (
            patch("builtins.open", side_effect=AssertionError("file opened")),
            patch("io.open", side_effect=AssertionError("file opened")),
            patch("tempfile.mkstemp", side_effect=AssertionError("temp file created")),
            patch(
                "socket.create_connection",
                side_effect=AssertionError("connection opened"),
            ),
            self.assertNoLogs(),
        ):
            result = stage_specification(YAML, SpecFormat.YAML)
            self.assertEqual(result.requirements[0].sources, ("../source.md#section",))
            rejected = stage_specification(
                YAML + b"# sk-synth-AbCdEF012345", SpecFormat.YAML
            )
            self.assertEqual(rejected.code, "secret_detected")
            self.assertNotIn("sk-synth", rejected.safe_message)

    def test_malformed_and_bounded_inputs_report_only_safe_diagnostics(self):
        invalid = stage_specification(b"one\r\ntwo\rthree\n\xff", SpecFormat.MARKDOWN)
        self.assertEqual((invalid.code, invalid.line), ("invalid_utf8", 4))
        for original, kind, code in [
            (b"\xff", SpecFormat.MARKDOWN, "invalid_utf8"),
            (
                YAML.replace(b"version: 1", b"version: 2"),
                SpecFormat.YAML,
                "unsupported_version",
            ),
            (
                YAML.replace(b"    feature: Synthetic\n", b""),
                SpecFormat.YAML,
                "invalid_field",
            ),
            (YAML + b"schema_version: 1\n", SpecFormat.YAML, "duplicate_key"),
            (
                YAML.replace(b"Synthetic", b"!external novel-sentinel"),
                SpecFormat.YAML,
                "yaml_tag",
            ),
            (YAML.replace(b"Synthetic", b"*unknown"), SpecFormat.YAML, "yaml_alias"),
            (
                YAML.replace(b"[]", b"[" * 33 + b"]" * 33),
                SpecFormat.YAML,
                "yaml_depth_limit",
            ),
            (b"[" + b"0," * 100_001 + b"]", SpecFormat.YAML, "yaml_node_limit"),
            (b"\n" * 100_001, SpecFormat.MARKDOWN, "markdown_line_limit"),
            (b"# Section\n" * 20_001, SpecFormat.MARKDOWN, "markdown_heading_limit"),
            (b"x" * (8 * 1024**2 + 1), SpecFormat.MARKDOWN, "spec_byte_limit"),
            (MARKDOWN, "rst", "unsupported_format"),
            (
                MARKDOWN.replace(b"## SG-R002", b"## SG-R001"),
                SpecFormat.MARKDOWN,
                "duplicate_id",
            ),
            (
                MARKDOWN.replace(b"SG-R002-AC01", b"SG-R005-AC01"),
                SpecFormat.MARKDOWN,
                "invalid_field",
            ),
            (
                YAML.replace(
                    b"../source.md#section", b"https://example.invalid/novel-sentinel"
                ),
                SpecFormat.YAML,
                "invalid_field",
            ),
        ]:
            with self.subTest(code=code):
                result = stage_specification(original, kind)
                self.assertIsInstance(result, SpecRejection)
                self.assertEqual(result.code, code)
                self.assertNotIn("novel-sentinel", repr(result))

    def test_covered_classes_in_raw_and_derived_source_require_resubmission(self):
        fields = [
            (b"sk-synth-AbCdEF012345", "api_token"),
            (b"Password: fixture-not-a-real-password", "password_assignment"),
            (b"-----BEGIN PRIVATE KEY-----", "private_key"),
        ]
        for secret, rule in fields:
            for raw, kind in [
                (secret + b"\r\n" + MARKDOWN, SpecFormat.MARKDOWN),
                (YAML + b"# " + secret + b"\n", SpecFormat.YAML),
            ]:
                # Password assignments in comments are also inspected.
                with self.subTest(rule=rule, kind=kind), self.assertNoLogs():
                    rejected = stage_specification(raw, kind)
                    self.assertEqual(
                        (rejected.code, rejected.rule), ("secret_detected", rule)
                    )
                    self.assertNotIn(secret.decode(), repr(rejected))
        escaped = YAML.replace(b"Synthetic", rb'"sk-syn\x74h-AbCdEF012345"')
        self.assertEqual(
            stage_specification(escaped, SpecFormat.YAML).rule, "api_token"
        )
        flow_mapping = YAML + rb'"pa\x73sword": "fixture only"' + b"\n"
        self.assertEqual(
            stage_specification(flow_mapping, SpecFormat.YAML).rule,
            "password_assignment",
        )
        escaped_key_header = YAML.replace(
            b"Synthetic", rb'"-----BEGIN PR\x49VATE KEY-----"'
        )
        self.assertEqual(
            stage_specification(escaped_key_header, SpecFormat.YAML).rule, "private_key"
        )

    def test_inspection_failure_is_closed_at_either_stage(self):
        def failed(_):
            raise RuntimeError("fixture-failure-value")

        for inspector in (None, failed, lambda _: False):
            rejected = stage_specification(YAML, SpecFormat.YAML, inspector=inspector)
            self.assertEqual(rejected.code, "inspection_incomplete")
            self.assertNotIn("fixture-failure-value", repr(rejected))

        calls = []

        def late_failure(value):
            calls.append(value is YAML)
            if len(calls) > 1:
                raise TimeoutError
            return True

        self.assertEqual(
            stage_specification(YAML, SpecFormat.YAML, inspector=late_failure).code,
            "inspection_incomplete",
        )
        self.assertEqual(calls, [True, False])
