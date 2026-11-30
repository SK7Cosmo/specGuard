"""Immutable inputs and bounded observations for the disabled local runner."""

import hashlib
import json
import re
from dataclasses import dataclass, field

from .baseline import StagedBaseline
from .specification import inspect_output_secrets

PROFILE = "qemu-kvm-linux-v1"
QEMU_VERSION = "10.2.1"
TARGET_LIMITS = (600, 1, 2 * 1024**3, 128, 2 * 1024**3, 10 * 1024**2, 30, 1)
PREFLIGHT_REASONS = frozenset(
    {
        "runner-disabled",
        "qemu-unavailable",
        "qemu-unsupported",
        "kvm-unavailable",
        "kvm-unverified",
        "image-unapproved",
        "image-unavailable",
        "image-mismatch",
    }
)
STOP_REASONS = frozenset(
    {
        "timeout",
        "cancelled",
        "cpu-limit",
        "memory-limit",
        "process-limit",
        "disk-limit",
        "output-limit",
        "vm-exited",
    }
)


class RunnerDenied(RuntimeError):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def is_hex(value: object, *lengths: int) -> bool:
    return (
        type(value) is str
        and len(value) in lengths
        and re.fullmatch(r"[0-9a-f]+", value) is not None
    )


def metadata_safe(*values) -> bool:
    """Inspect exactly the text or bytes crossing a runner metadata boundary."""
    try:
        for value in values:
            if type(value) is str:
                value = value.encode("utf-8")
            if type(value) is not bytes or len(value) > 32768:
                return False
            if inspect_output_secrets(value) is not True:
                return False
    except Exception:  # noqa: BLE001 - Detector errors may contain the rejected input.
        return False
    return True


def _path(value: str) -> bool:
    return (
        type(value) is str
        and len(value) <= 256
        and all(
            part.lower() not in (".", "..", ".git")
            and re.fullmatch(r"[A-Za-z0-9_.-]+", part) is not None
            for part in value.split("/")
        )
    )


@dataclass(frozen=True, slots=True)
class Invocation:
    executable: str
    arguments: tuple[str, ...] = field(repr=False)
    directory: str = "."

    def __post_init__(self):
        if (
            type(self.executable) is not str
            or not self.executable.startswith("/")
            or not _path(self.executable[1:])
            or self.executable.rsplit("/", 1)[-1]
            in {"sh", "bash", "dash", "ash", "zsh", "fish", "ksh", "env", "busybox"}
            or not (self.directory == "." or _path(self.directory))
            or type(self.arguments) is not tuple
            or len(self.arguments) > 64
            or any(
                type(arg) is not str
                or len(arg) > 256
                or not re.fullmatch(r"[A-Za-z0-9_./:=+@,%-]+", arg)
                or any(
                    part.lower() in {"..", ".git"} for part in re.split(r"[/=:]", arg)
                )
                or arg.lstrip("-").split("=", 1)[0].lower()
                in {"password", "passwd", "token", "api-key", "api_key", "secret"}
                for arg in self.arguments
            )
        ):
            raise ValueError("Invalid guest invocation")
        if not metadata_safe(self.executable, self.directory, *self.arguments):
            raise ValueError("Invalid guest invocation")


@dataclass(frozen=True, slots=True)
class ResourcePolicy:
    wall_seconds: int = TARGET_LIMITS[0]
    vcpus: int = TARGET_LIMITS[1]
    ram_bytes: int = TARGET_LIMITS[2]
    processes: int = TARGET_LIMITS[3]
    scratch_bytes: int = TARGET_LIMITS[4]
    output_bytes: int = TARGET_LIMITS[5]
    teardown_seconds: int = TARGET_LIMITS[6]
    concurrent_attempts: int = TARGET_LIMITS[7]

    @property
    def values(self) -> tuple[int, ...]:
        return (
            self.wall_seconds,
            self.vcpus,
            self.ram_bytes,
            self.processes,
            self.scratch_bytes,
            self.output_bytes,
            self.teardown_seconds,
            self.concurrent_attempts,
        )

    def __post_init__(self):
        if any(
            type(value) is not int or not 1 <= value <= ceiling
            for value, ceiling in zip(self.values, TARGET_LIMITS, strict=True)
        ):
            raise ValueError("Invalid runner resource policy")


@dataclass(frozen=True, slots=True)
class Manifest:
    audit_id: str
    baseline_id: str
    snapshot_id: str
    commit: str
    invocation: Invocation
    image_digest: str
    policy: ResourcePolicy = ResourcePolicy()

    def __post_init__(self):
        if (
            type(self.audit_id) is not str
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", self.audit_id)
            or not metadata_safe(self.audit_id)
            or not is_hex(self.baseline_id, 64)
            or not is_hex(self.snapshot_id, 64)
            or not is_hex(self.commit, 40, 64)
            or not is_hex(self.image_digest, 64)
            or type(self.invocation) is not Invocation
            or type(self.policy) is not ResourcePolicy
        ):
            raise ValueError("Invalid runner manifest")

    @classmethod
    def for_baseline(
        cls,
        baseline: StagedBaseline,
        invocation: Invocation,
        image_digest: str,
        policy: ResourcePolicy = ResourcePolicy(),
    ):
        return cls(
            baseline.audit_id,
            baseline.id,
            baseline.snapshot.id,
            baseline.snapshot.commit,
            invocation,
            image_digest,
            policy,
        )

    @property
    def canonical_bytes(self) -> bytes:
        # This version has no inherited environment, network or shared host mounts.
        return json.dumps(
            [
                "specguard-runner-manifest-v1",
                PROFILE,
                QEMU_VERSION,
                self.audit_id,
                self.baseline_id,
                self.snapshot_id,
                self.commit,
                self.image_digest,
                [
                    self.invocation.executable,
                    self.invocation.arguments,
                    self.invocation.directory,
                ],
                self.policy.values,
                [],
                "network-off",
                [],
            ],
            ensure_ascii=True,
            separators=(",", ":"),
        ).encode("ascii")

    @property
    def digest(self) -> str:
        return hashlib.sha256(self.canonical_bytes).hexdigest()

    @classmethod
    def verified(cls, payload, digest):
        if (
            type(payload) is not bytes
            or not metadata_safe(payload)
            or hashlib.sha256(payload).hexdigest() != digest
        ):
            raise RunnerDenied("manifest-integrity-failed")
        try:
            fields = json.loads(payload)
            exe, args, directory = fields[8]
            manifest = cls(
                *fields[3:7],
                Invocation(exe, tuple(args), directory),
                fields[7],
                ResourcePolicy(*fields[9]),
            )
            if manifest.canonical_bytes == payload:
                return manifest
        except (ValueError, TypeError, IndexError, KeyError, RecursionError):
            pass
        raise RunnerDenied("manifest-integrity-failed")


@dataclass(frozen=True, slots=True)
class Observation:
    reason: str
    exit_status: int | None
    output: bytes = field(repr=False)


@dataclass(frozen=True, slots=True)
class ResourceInventory:
    inventory_id: str
    resources: tuple[str, ...]

    def __post_init__(self):
        if (
            not _resource_id(self.inventory_id)
            or type(self.resources) is not tuple
            or not 1 <= len(self.resources) <= 32
            or not all(_resource_id(item) for item in self.resources)
            or tuple(sorted(set(self.resources))) != self.resources
        ):
            raise ValueError("Invalid runner resource inventory")


def _resource_id(value):
    return (
        type(value) is str
        and re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", value) is not None
        and metadata_safe(value)
    )


@dataclass(frozen=True, slots=True)
class CleanupRequest:
    attempt_id: str
    environment_id: str
    inventory: ResourceInventory
    principal: str
    phase: str
    challenge: str
    deadline: float


@dataclass(frozen=True, slots=True)
class CleanupProof:
    attempt_id: str
    processes_absent: bool
    allocations_absent: bool
    environment_id: str
    inventory_id: str
    resources: tuple[str, ...]
    principal: str
    phase: str
    challenge: str
    evidence_id: str
