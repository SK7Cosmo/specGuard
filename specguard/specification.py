"""In-memory specification staging under the SG-04R candidate limits."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
from graphlib import CycleError, TopologicalSorter
from types import MappingProxyType
from typing import NamedTuple

import yaml
from yaml.events import AliasEvent
from yaml.nodes import MappingNode, ScalarNode, SequenceNode

MAX_SPEC_BYTES = 8 * 1024**2
MAX_MARKDOWN_LINES = 100_000
MAX_MARKDOWN_HEADINGS = 20_000
MAX_YAML_NODES = 100_000
MAX_YAML_DEPTH = 32
SECRET_POLICY_VERSION = "sg-04r-candidate-v1"

# Trial patterns for the three SG-04R classes. Scope is limited to the
# synthetic token namespace, password assignments and PEM private key headers.
SECRET_PATTERNS = MappingProxyType(
    {
        "api_token": re.compile(rb"sk-synth-[A-Za-z0-9_-]{12,}"),
        "password_assignment": re.compile(
            rb"(?i)(?:\A(?:\xef\xbb\xbf)?|(?<=[\r\n]))[ \t]*"
            rb"(?:(?:#{1,6}|[>*-])[ \t]+|(?P<comment><!--)[ \t]*)?"
            rb"""["']?password["']?[ \t]*[:=][ \t]*"""
            rb"(?(comment)(?!-->))[^ \t\r\n]"
        ),
        "private_key": re.compile(rb"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----"),
    }
)
_INLINE_PASSWORD = re.compile(r"""(?i)\bpassword["']?\s*[:=]\s*\S""")
REQUIREMENT_ID = re.compile(r"SG-R[0-9]{3}")
CRITERION_ID = re.compile(r"SG-R[0-9]{3}-AC[0-9]{2}")
PRIORITIES = {"P0", "P1", "P2"}
ATX = re.compile(r" {0,3}(#{1,6})(?:[ \t]+(.*)|$)")
FENCE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)")
LINE = re.compile(r"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+$")
BACKTICK_RUN = re.compile(r"`+")
INLINE_TOKEN = re.compile(r"<!--|\\[\\`]|`+")
YAML_TAG_PREFIX = "tag:yaml.org,2002:"


class SpecFormat(StrEnum):
    MARKDOWN = "markdown"
    YAML = "yaml-v1"


@dataclass(frozen=True)
class SourceLocation:
    start_byte: int
    end_byte: int
    line: int


@dataclass(frozen=True)
class Criterion:
    id: str
    expected: str = field(repr=False)
    location: SourceLocation


@dataclass(frozen=True)
class Requirement:
    id: str
    description: str = field(repr=False)
    priority: str | None
    criteria: tuple[Criterion, ...]
    location: SourceLocation
    feature: str | None = field(default=None, repr=False)
    type: str | None = None
    verification_method: str | None = None
    sources: tuple[str, ...] = field(default=(), repr=False)
    depends_on: tuple[str, ...] = ()


@dataclass(frozen=True)
class AcceptedSpec:
    format: SpecFormat
    sha256: str
    original: bytes = field(repr=False)
    requirements: tuple[Requirement, ...] = field(repr=False)

    @property
    def id(self) -> str:
        return f"spec-sha256-{self.sha256}"

    def source(self, location: SourceLocation) -> bytes:
        return self.original[location.start_byte : location.end_byte]


@dataclass(frozen=True)
class SpecRejection:
    code: str
    rule: str | None = None
    line: int | None = None

    @property
    def safe_message(self) -> str:
        if self.code == "secret_detected":
            return (
                "Remove covered sensitive material and submit the specification again."
            )
        if self.code == "inspection_incomplete":
            return "Sanitize the specification and submit it again when inspection is available."
        return "Correct the indicated specification error and submit the specification again."


class _Invalid(ValueError):
    def __init__(self, code, rule=None, line=None):
        self.result = SpecRejection(code, rule, line)


def inspect_covered_secrets(content: bytes) -> bool | str:
    """True means a completed scan with no match. A string is a covered class."""
    for name, pattern in SECRET_PATTERNS.items():
        if pattern.search(content):
            return name
    return True


def inspect_output_secrets(content: bytes) -> bool | str:
    """Apply the covered classes to excerpts and derived output, including inline assignments."""
    outcome = inspect_covered_secrets(content)
    if outcome is True and _INLINE_PASSWORD.search(
        content.decode("utf-8", errors="replace")
    ):
        return "password_assignment"
    return outcome


def _inspect(content, inspector):
    try:
        outcome = inspector(content)
    except Exception:  # noqa: BLE001 - Detector failures may contain source values.
        outcome = None
    if outcome is True:
        return None
    if type(outcome) is str and outcome in SECRET_PATTERNS:
        return SpecRejection("secret_detected", outcome)
    return SpecRejection("inspection_incomplete")


class _Section(NamedTuple):
    level: int
    name: str
    heading_text: str
    offset: int
    line: int
    body: list[tuple[str, bool]]


def _markdown_visible_line(line, in_comment):
    first_comment = len(line)
    if not in_comment and "<!--" not in line:
        return line, False, first_comment

    # Index the rightmost run of each width so unmatched openers never rescan
    # the rest of the line. Matched spans consume disjoint ranges.
    last_run = {
        run.end() - run.start(): run.start() for run in BACKTICK_RUN.finditer(line)
    }
    visible = []
    position = visible_start = 0
    while position < len(line):
        if in_comment:
            end = line.find("-->", position)
            if end < 0:
                break
            in_comment = False
            position = visible_start = end + 3
            continue

        token = INLINE_TOKEN.search(line, position)
        if token is None:
            break
        position = token.end()
        if token[0] == "<!--":
            first_comment = min(first_comment, token.start())
            visible.append(line[visible_start : token.start()])
            in_comment = True
        elif token[0][0] == "`":
            width = position - token.start()
            if last_run.get(width, -1) >= position:
                for run in BACKTICK_RUN.finditer(line, position):
                    if run.end() - run.start() == width:
                        position = run.end()
                        break

    if not in_comment:
        visible.append(line[visible_start:])
    return "".join(visible), in_comment, first_comment


def _markdown_sections(text):
    offset = 0
    fence = None
    in_comment = False
    sections = []
    for number, match in enumerate(LINE.finditer(text), 1):
        if number > MAX_MARKDOWN_LINES:
            raise _Invalid("markdown_line_limit")
        raw_line = match[0]
        start = offset
        offset += len(raw_line.encode("utf-8"))
        line = raw_line.rstrip("\r\n")
        if number == 1:
            line = line.removeprefix("\ufeff")
        marker = FENCE.fullmatch(line)
        if fence is not None:
            if sections:
                sections[-1].body.append((line, False))
            if (
                marker
                and marker[1][0] == fence[0]
                and len(marker[1]) >= len(fence)
                and not marker[2].strip()
            ):
                fence = None
            continue
        if not in_comment and marker and (marker[1][0] == "~" or "`" not in marker[2]):
            fence = marker[1]
            if sections:
                sections[-1].body.append((line, False))
            continue
        started_in_comment = in_comment
        clean, in_comment, first_comment = _markdown_visible_line(line, in_comment)
        # A comment preceding a heading on the same physical line is content
        # before that heading. Do not create a heading by removing the comment.
        heading = None if started_in_comment else ATX.fullmatch(line)
        if heading:
            if len(sections) == MAX_MARKDOWN_HEADINGS:
                raise _Invalid("markdown_heading_limit")
            # Preserve the token boundary when removing a trailing comment.
            name = line[heading.start(2) : first_comment].strip() if heading[2] else ""
            token = name.rstrip("#")
            if not token or token[-1] in " \t":
                name = token.rstrip()
            sections.append(_Section(len(heading[1]), name, clean, start, number, []))
        elif sections:
            sections[-1].body.append((clean, True))
    return sections, offset


def _markdown(text):
    sections, total = _markdown_sections(text)
    requirements = []
    requirement_ids = set()
    criterion_ids = set()
    current = None
    for index, section in enumerate(sections):
        if section.level <= 2:
            if current is not None:
                requirements.append(_markdown_requirement(current, section.offset))
                current = None
            if section.level == 2 and section.name.startswith("SG-R"):
                _check_id(section.name, REQUIREMENT_ID, requirement_ids, section.line)
                current = section, []
        if section.level == 3 and section.name.startswith("SG-R"):
            _check_id(section.name, CRITERION_ID, criterion_ids, section.line)
            if current is None or section.name[:7] != current[0].name:
                raise _Invalid("invalid_field", "criterion_parent", section.line)
            body = [line for line, _ in section.body]
            boundary = index + 1
            while boundary < len(sections) and sections[boundary].level > section.level:
                descendant = sections[boundary]
                body.append(descendant.heading_text)
                body.extend(line for line, _ in descendant.body)
                boundary += 1
            end = sections[boundary].offset if boundary < len(sections) else total
            expected = "\n".join(body).strip()
            if not expected:
                raise _Invalid("invalid_field", "expected", section.line)
            current[1].append(
                Criterion(
                    section.name,
                    expected,
                    SourceLocation(section.offset, end, section.line),
                )
            )
    if current is not None:
        requirements.append(_markdown_requirement(current, total))
    if not requirements:
        raise _Invalid("invalid_field", "requirements", 1)
    return tuple(requirements)


def _markdown_requirement(current, end):
    section, criteria = current
    priority = None
    body = []
    for line, outside_fence in section.body:
        if outside_fence and line.strip().startswith("Priority:"):
            value = line.strip().partition(":")[2].strip()
            if priority is not None or value not in PRIORITIES:
                raise _Invalid("invalid_field", "priority", section.line)
            priority = value
        else:
            body.append(line)
    description = "\n".join(body).strip()
    if not description or not criteria:
        raise _Invalid(
            "invalid_field",
            "description" if not description else "acceptance_criteria",
            section.line,
        )
    return Requirement(
        section.name,
        description,
        priority,
        tuple(criteria),
        SourceLocation(section.offset, end, section.line),
    )


def _check_id(value, grammar, seen, line):
    if not grammar.fullmatch(value):
        raise _Invalid("invalid_field", "id", line)
    if value in seen:
        raise _Invalid("duplicate_id", "id", line)
    seen.add(value)


class _BoundedLoader(yaml.SafeLoader):
    def __init__(self, text):
        super().__init__(text)
        self.depth = 0
        self.nodes = 0

    def compose_node(self, parent, index):
        event = self.peek_event()
        line = event.start_mark.line + 1
        if isinstance(event, AliasEvent):
            raise _Invalid("yaml_alias", line=line)
        if event.tag is not None:
            raise _Invalid("yaml_tag", line=line)
        if self.depth >= MAX_YAML_DEPTH:
            raise _Invalid("yaml_depth_limit", line=line)
        if self.nodes >= MAX_YAML_NODES:
            raise _Invalid("yaml_node_limit", line=line)
        self.nodes += 1
        self.depth += 1
        try:
            return super().compose_node(parent, index)
        finally:
            self.depth -= 1


def _yaml_document(text):
    loader = _BoundedLoader(text)
    try:
        return loader.get_single_node()
    finally:
        loader.dispose()


def _node_line(node):
    return node.start_mark.line + 1 if node is not None else 1


def _mapping(node, fields, field_name):
    if not isinstance(node, MappingNode):
        raise _Invalid("invalid_field", field_name, _node_line(node))
    result = {}
    for key, value in node.value:
        name = _scalar(key, field_name)
        if name in result:
            raise _Invalid("duplicate_key", field_name, _node_line(key))
        result[name] = value
    for required in fields:
        if required not in result:
            raise _Invalid("invalid_field", required, _node_line(node))
    if len(result) != len(fields):
        raise _Invalid("invalid_field", field_name, _node_line(node))
    return result


def _sequence(node, field_name, *, nonempty=False):
    if not isinstance(node, SequenceNode) or (nonempty and not node.value):
        raise _Invalid("invalid_field", field_name, _node_line(node))
    return node.value


def _scalar(node, field_name, choices=None):
    if (
        not isinstance(node, ScalarNode)
        or node.tag != YAML_TAG_PREFIX + "str"
        or not node.value.strip()
        or (choices is not None and node.value not in choices)
    ):
        raise _Invalid("invalid_field", field_name, _node_line(node))
    return node.value


def _safe_source_reference(value):
    path = value.partition("#")[0]
    return (
        bool(path)
        and not re.search(r"[\\:\x00-\x1f\x7f]", path)
        and not path.startswith("/")
    )


def _yaml_nodes(node):
    if isinstance(node, ScalarNode):
        yield node.value
    elif isinstance(node, MappingNode):
        for key, value in node.value:
            if (
                isinstance(key, ScalarNode)
                and key.value.casefold() == "password"
                and isinstance(value, ScalarNode)
            ):
                yield "password: " + value.value
            yield from _yaml_nodes(key)
            yield from _yaml_nodes(value)
    elif isinstance(node, SequenceNode):
        for item in node.value:
            yield from _yaml_nodes(item)


def _yaml_end(node):
    while (
        isinstance(node, (MappingNode, SequenceNode))
        and node.value
        and not node.flow_style
    ):
        node = node.value[-1][1] if isinstance(node, MappingNode) else node.value[-1]
    return node.end_mark.index


def _yaml_locations(text, groups):
    bounds = [
        (node, _yaml_end(node))
        for row, _, criteria in groups
        for node in (row, *criteria)
    ]
    offsets = sorted(
        {position for node, end in bounds for position in (node.start_mark.index, end)}
    )
    byte_offsets = {}
    previous = total = 0
    for position in offsets:
        total += len(text[previous:position].encode("utf-8"))
        byte_offsets[position] = total
        previous = position
    return {
        node: SourceLocation(
            byte_offsets[node.start_mark.index], byte_offsets[end], _node_line(node)
        )
        for node, end in bounds
    }


_REQUIREMENT_FIELDS = (
    "id",
    "feature",
    "type",
    "description",
    "priority",
    "acceptance_criteria",
    "verification_method",
    "sources",
    "depends_on",
)


def _yaml_requirements(text, document):
    root = _mapping(document, ("schema_version", "requirements"), "schema")
    schema = root["schema_version"]
    if (
        not isinstance(schema, ScalarNode)
        or schema.tag != YAML_TAG_PREFIX + "int"
        or schema.value != "1"
    ):
        raise _Invalid("unsupported_version", "schema_version", _node_line(schema))
    rows = _sequence(root["requirements"], "requirements", nonempty=True)
    groups = []
    for row in rows:
        values = _mapping(row, _REQUIREMENT_FIELDS, "requirement")
        criteria = _sequence(
            values["acceptance_criteria"], "acceptance_criteria", nonempty=True
        )
        groups.append((row, values, criteria))
    locations = _yaml_locations(text, groups)
    requirements = []
    requirement_ids = set()
    criterion_ids = set()
    for row, values, criteria_nodes in groups:
        requirement_id = _scalar(values["id"], "id")
        _check_id(requirement_id, REQUIREMENT_ID, requirement_ids, locations[row].line)
        criteria = []
        for item in criteria_nodes:
            criterion = _mapping(item, ("id", "expected"), "acceptance_criteria")
            id_ = _scalar(criterion["id"], "id")
            _check_id(id_, CRITERION_ID, criterion_ids, locations[item].line)
            if id_[:7] != requirement_id:
                raise _Invalid(
                    "invalid_field", "criterion_parent", locations[item].line
                )
            criteria.append(
                Criterion(
                    id_, _scalar(criterion["expected"], "expected"), locations[item]
                )
            )
        sources = tuple(
            _scalar(node, "sources") for node in _sequence(values["sources"], "sources")
        )
        if not all(map(_safe_source_reference, sources)):
            raise _Invalid("invalid_field", "sources", _node_line(values["sources"]))
        dependencies = tuple(
            _scalar(node, "depends_on")
            for node in _sequence(values["depends_on"], "depends_on")
        )
        requirements.append(
            Requirement(
                requirement_id,
                _scalar(values["description"], "description"),
                _scalar(values["priority"], "priority", PRIORITIES),
                tuple(criteria),
                locations[row],
                _scalar(values["feature"], "feature"),
                _scalar(
                    values["type"], "type", {"functional", "non_functional", "security"}
                ),
                _scalar(
                    values["verification_method"],
                    "verification_method",
                    {
                        "inspection",
                        "static_analysis",
                        "automated_test",
                        "manual_demonstration",
                    },
                ),
                sources,
                dependencies,
            )
        )
    _check_dependencies(requirements, requirement_ids)
    return tuple(requirements)


def _check_dependencies(requirements, requirement_ids):
    graph = TopologicalSorter()
    for item in requirements:
        if not requirement_ids.issuperset(item.depends_on):
            raise _Invalid("invalid_field", "depends_on", item.location.line)
        graph.add(item.id, *item.depends_on)
    try:
        graph.prepare()
    except CycleError:
        raise _Invalid("dependency_cycle", "depends_on") from None


def stage_specification(
    original: bytes,
    format: SpecFormat,
    *,
    inspector: Callable[[bytes], bool | str] | None = inspect_covered_secrets,
) -> AcceptedSpec | SpecRejection:
    """Inspect and stage one explicitly selected source without opening any sinks."""
    if type(original) is not bytes:
        return SpecRejection("invalid_input")
    if len(original) > MAX_SPEC_BYTES:
        return SpecRejection("spec_byte_limit")
    if not isinstance(format, SpecFormat):
        return SpecRejection("unsupported_format")
    rejection = _inspect(original, inspector)
    if rejection:
        return rejection
    try:
        text = original.decode("utf-8")
        if format is SpecFormat.YAML:
            document = _yaml_document(text)
            for derived in _yaml_nodes(document):
                rejection = _inspect(derived.encode("utf-8"), inspector)
                if rejection:
                    return rejection
            requirements = _yaml_requirements(text, document)
        else:
            if "\0" in text:
                return SpecRejection("malformed_markdown")
            requirements = _markdown(text)
            for requirement in requirements:
                for derived in (
                    requirement.description,
                    *(item.expected for item in requirement.criteria),
                ):
                    rejection = _inspect(derived.encode("utf-8"), inspector)
                    if rejection:
                        return rejection
    except UnicodeDecodeError as error:
        end = error.start
        line = 1 + original.count(b"\r", 0, end) + original.count(b"\n", 0, end)
        return SpecRejection(
            "invalid_utf8", line=line - original.count(b"\r\n", 0, end)
        )
    except UnicodeEncodeError:
        return SpecRejection("malformed_yaml")
    except _Invalid as error:
        return error.result
    except yaml.YAMLError as error:
        mark = getattr(error, "problem_mark", None)
        return SpecRejection("malformed_yaml", line=mark.line + 1 if mark else None)
    return AcceptedSpec(
        format, hashlib.sha256(original).hexdigest(), original, requirements
    )
