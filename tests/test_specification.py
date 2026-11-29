"""Contract-derived component oracles for SG-05C specification intake."""

import hashlib
import unittest
from pathlib import Path
from unittest.mock import patch

from specguard.specification import (
    AcceptedSpec,
    SourceLocation,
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

    def test_markdown_level_four_heading_is_part_of_the_criterion(self):
        prefix = b"## SG-R001\r\nD\xc3\xa9scription.\r\n"
        criterion = (
            b"### SG-R001-AC01\r\nReturn status 200.\r\n"
            b"#### Required payload\r\nThe body must contain an id.  \r\n"
        )
        original = prefix + criterion
        spec = stage_specification(original, SpecFormat.MARKDOWN)
        self.assertIsInstance(spec, AcceptedSpec)
        self.assertEqual(spec.original, original)
        self.assertEqual(spec.sha256, hashlib.sha256(original).hexdigest())
        self.assertEqual(spec, stage_specification(original, SpecFormat.MARKDOWN))
        item = spec.requirements[0].criteria[0]
        with self.subTest(field="expected"):
            self.assertEqual(
                item.expected,
                "Return status 200.\n#### Required payload\nThe body must contain an id.",
            )
        with self.subTest(field="location"):
            self.assertEqual(
                item.location, SourceLocation(len(prefix), len(original), 3)
            )
            self.assertEqual(spec.source(item.location), criterion)

    def test_markdown_nested_headings_stop_at_criterion_and_requirement_boundaries(
        self,
    ):
        prefix = b"## SG-R001\nFirst requirement.\n"
        first = (
            b"### SG-R001-AC01\nPrimary outcome.\n"
            b"#### Payload\nReturn a record.\n"
            b"##### Id\nInclude an id.\n"
            b"###### Type\nUse a string.\n"
            b"#### Timing\nReturn promptly.\n"
        )
        second = (
            b"### SG-R001-AC02\nSecondary outcome.\n"
            b"#### Status\nReturn a success status.\n"
        )
        next_requirement = b"## SG-R002\nSecond requirement.\n"
        third = b"### SG-R002-AC01\nPlain outcome."
        spec = stage_specification(
            prefix + first + second + next_requirement + third, SpecFormat.MARKDOWN
        )
        self.assertIsInstance(spec, AcceptedSpec)
        self.assertEqual([row.id for row in spec.requirements], ["SG-R001", "SG-R002"])
        first_requirement, second_requirement = spec.requirements
        self.assertEqual(len(first_requirement.criteria), 2)
        self.assertEqual(len(second_requirement.criteria), 1)
        for item, id_, expected, source, before, line in (
            (
                first_requirement.criteria[0],
                "SG-R001-AC01",
                (
                    "Primary outcome.\n#### Payload\nReturn a record.\n"
                    "##### Id\nInclude an id.\n###### Type\nUse a string.\n"
                    "#### Timing\nReturn promptly."
                ),
                first,
                prefix,
                3,
            ),
            (
                first_requirement.criteria[1],
                "SG-R001-AC02",
                "Secondary outcome.\n#### Status\nReturn a success status.",
                second,
                prefix + first,
                13,
            ),
            (
                second_requirement.criteria[0],
                "SG-R002-AC01",
                "Plain outcome.",
                third,
                prefix + first + second + next_requirement,
                19,
            ),
        ):
            with self.subTest(criterion=id_, field="expected"):
                self.assertEqual(item.id, id_)
                self.assertEqual(item.expected, expected)
            with self.subTest(criterion=id_, field="location"):
                self.assertEqual(
                    item.location,
                    SourceLocation(len(before), len(before) + len(source), line),
                )
                self.assertEqual(spec.source(item.location), source)

    def test_password_assignments_in_markdown_use_all_supported_line_endings(self):
        for endings in (
            (b"\n",) * 3,
            (b"\r\n",) * 3,
            (b"\r",) * 3,
            (b"\r\n", b"\n", b"\r"),
        ):
            first, second, third = endings
            clean_markdown = MARKDOWN.replace(b"\r\n", first)
            before = b"# Intro" + first + b"Prelude." + second + b"More text." + third
            base = before + b"<!-- Password: -->" + third + clean_markdown
            staged = stage_specification(base, SpecFormat.MARKDOWN)
            self.assertIsInstance(staged, AcceptedSpec)
            self.assertEqual(staged.original, base)
            self.assertEqual(staged.sha256, hashlib.sha256(base).hexdigest())
            for content in (
                b"# Password: fixture-only" + third + clean_markdown,
                b"## Password: fixture-only" + third + clean_markdown,
                b"<!-- Password: fixture-only -->" + third + clean_markdown,
                b"<!--Password: fixture-only -->" + third + clean_markdown,
                clean_markdown + third + b"Password: fixture-only",
                b"<!--"
                + third
                + b"Password: fixture-only"
                + third
                + b"-->"
                + third
                + clean_markdown,
            ):
                with self.subTest(ending=third, position=content[:4]):
                    result = stage_specification(before + content, SpecFormat.MARKDOWN)
                    self.assertEqual(
                        result, SpecRejection("secret_detected", "password_assignment")
                    )
                    self.assertNotIn("fixture-only", result.safe_message)

        result = stage_specification(
            b"\xef\xbb\xbf# Password: fixture-only\r" + MARKDOWN, SpecFormat.MARKDOWN
        )
        self.assertEqual(
            result, SpecRejection("secret_detected", "password_assignment")
        )

    def test_markdown_code_spans_preserve_literal_comment_delimiters(self):
        prefix = b"## SG-R001\r\nDescription.\r"
        first = (
            b"### SG-R001-AC01 <!-- criterion annotation -->\n"
            b"Reject `<!--` tokens <!-- inline note --> and return 400.\r"
            b"#### Payload with `` `<!--` and --> ``\r\n"
            b"Keep `-->` and `` <!-- --> `` literally.\n"
            b"<!-- real comment with `\r### SG-R001-AC99\r\nignored text\n-->\r"
        )
        second = b"### SG-R001-AC02\r\nThe next criterion survives."
        original = prefix + first + second
        spec = stage_specification(original, SpecFormat.MARKDOWN)
        self.assertIsInstance(spec, AcceptedSpec)
        self.assertEqual(spec.original, original)
        self.assertEqual(spec.sha256, hashlib.sha256(original).hexdigest())
        criteria = spec.requirements[0].criteria
        self.assertEqual(
            [item.id for item in criteria], ["SG-R001-AC01", "SG-R001-AC02"]
        )
        self.assertEqual(
            criteria[0].expected,
            "Reject `<!--` tokens  and return 400.\n"
            "#### Payload with `` `<!--` and --> ``\n"
            "Keep `-->` and `` <!-- --> `` literally.",
        )
        self.assertEqual(
            criteria[0].location, SourceLocation(len(prefix), len(prefix + first), 3)
        )
        self.assertEqual(
            criteria[1].location, SourceLocation(len(prefix + first), len(original), 11)
        )
        self.assertEqual(spec.source(criteria[0].location), first)
        self.assertEqual(spec.source(criteria[1].location), second)

    def test_markdown_literal_opener_does_not_hide_next_criterion(self):
        original = (
            b"## SG-R001\nDescription.\n### SG-R001-AC01\nReject `<!--` tokens.\n"
            b"### SG-R001-AC02\nKeep unmatched ` <!-- remove me --> text.\n"
            b"Keep escaped \\` <!-- remove this too --> \\` text.\n"
        )
        spec = stage_specification(original, SpecFormat.MARKDOWN)
        self.assertIsInstance(spec, AcceptedSpec)
        self.assertEqual(
            [item.expected for item in spec.requirements[0].criteria],
            [
                "Reject `<!--` tokens.",
                "Keep unmatched `  text.\nKeep escaped \\`  \\` text.",
            ],
        )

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
