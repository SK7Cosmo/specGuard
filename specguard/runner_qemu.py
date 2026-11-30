"""QEMU preflight for an operator-reviewed inventory and immutable image identity."""

import hashlib
import os
import stat
from dataclasses import dataclass, field
from pathlib import Path

from .runner_contract import (
    QEMU_VERSION,
    CleanupRequest,
    Manifest,
    ResourceInventory,
    RunnerDenied,
    is_hex,
)

MAX_IMAGE_BYTES = 16 * 1024**3


@dataclass(frozen=True, slots=True)
class QemuInventory:
    version: str | None = None
    kvm_accessible: bool | None = None
    kvm_active: bool | None = None


@dataclass(frozen=True, slots=True)
class ApprovedImage:
    path: Path = field(repr=False)
    sha256: str
    bytes: int

    def __post_init__(self):
        if (
            not isinstance(self.path, Path)
            or not self.path.is_absolute()
            or not is_hex(self.sha256, 64)
            or type(self.bytes) is not int
            or not 1 <= self.bytes <= MAX_IMAGE_BYTES
        ):
            raise ValueError("Invalid approved image identity")

    def check(self) -> str | None:
        try:
            before = self.path.lstat()
            if not stat.S_ISREG(before.st_mode):
                return "image-unavailable"
            if before.st_size != self.bytes:
                return "image-mismatch"
            flags = os.O_RDONLY | getattr(os, "O_BINARY", 0)
            flags |= getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
            with os.fdopen(os.open(self.path, flags), "rb") as image:
                opened = os.fstat(image.fileno())
                if _identity(before) != _identity(opened):
                    return "image-mismatch"
                digest = hashlib.sha256()
                remaining = self.bytes
                while remaining:
                    chunk = image.read(min(remaining, 1024**2))
                    if not chunk:
                        return "image-mismatch"
                    digest.update(chunk)
                    remaining -= len(chunk)
                if image.read(1) or not _unchanged(opened, os.fstat(image.fileno())):
                    return "image-mismatch"
            if not _unchanged(before, self.path.lstat()):
                return "image-mismatch"
        except OSError:
            return "image-unavailable"
        return None if digest.hexdigest() == self.sha256 else "image-mismatch"


def _identity(info):
    return (
        info.st_dev,
        info.st_ino,
        info.st_mode,
        info.st_size,
        info.st_mtime_ns,
    )


def _unchanged(before, after):
    # Windows path and descriptor APIs can report different creation times.
    return (
        _identity(before) == _identity(after)
        and before.st_ctime_ns == after.st_ctime_ns
    )


@dataclass(frozen=True, slots=True)
class QemuAdapter:
    inventory: QemuInventory = QemuInventory()
    image: ApprovedImage | None = None

    def preflight(self, manifest: Manifest) -> str:
        if self.inventory.version is None:
            return "qemu-unavailable"
        if self.inventory.version != QEMU_VERSION:
            return "qemu-unsupported"
        if self.inventory.kvm_accessible is not True:
            return "kvm-unavailable"
        if self.inventory.kvm_active is not True:
            return "kvm-unverified"
        if self.image is None:
            return "image-unapproved"
        if self.image.sha256 != manifest.image_digest:
            return "image-mismatch"
        return self.image.check() or "runner-disabled"

    def allocation_inventory(self, attempt_id: str, manifest: Manifest):
        raise RunnerDenied("runner-disabled")

    def start(self, attempt_id: str, manifest: Manifest, inventory: ResourceInventory):
        raise RunnerDenied("runner-disabled")

    def collect(self, attempt_id: str):
        raise RunnerDenied("runner-disabled")

    def cleanup(self, request: CleanupRequest) -> None:
        return None
