"""Local Git plumbing over a bounded, explicitly approved object store."""

from __future__ import annotations

import hashlib
import math
import os
import re
import stat
import subprocess
import tempfile
import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from threading import Thread
from types import MappingProxyType

MAX_TREE_ENTRIES = 20_000
MAX_BLOB_BYTES = 16 * 1024**2
MAX_SNAPSHOT_BYTES = 512 * 1024**2
_GIT_HASHES = {40: "sha1", 64: "sha256"}
_HEX = re.compile(rb"[0-9a-f]+")
_PATH_FORBIDDEN = re.compile(r"[\\:\x00-\x1f\x7f]")
_IDENT = re.compile(rb".* <[^<>\n]*> -?[0-9]+ [+-][0-9]{4}")


@dataclass(frozen=True)
class GitRejection:
    code: str
    commit: str | None = None
    object_id: str | None = None


@dataclass(frozen=True)
class SnapshotLocation:
    commit: str
    tree: str
    path: str
    object_id: str
    mode: str
    byte_length: int


@dataclass(frozen=True)
class Snapshot:
    commit: str
    tree: str
    locations: Mapping[str, SnapshotLocation] = field(repr=False)
    _blobs: Mapping[str, bytes] = field(repr=False, compare=False)
    _unsupported: frozenset[str] = field(repr=False)

    @property
    def id(self) -> str:
        return hashlib.sha256(
            f"git-snapshot-v1\0{self.commit}\0{self.tree}".encode("ascii")
        ).hexdigest()

    def location(self, path: str) -> SnapshotLocation | GitRejection:
        if type(path) is not str or not _safe_path(path):
            return GitRejection("invalid_snapshot_path", self.commit)
        location = self.locations.get(path)
        if location:
            return location
        while path:
            if path in self._unsupported:
                return GitRejection("unsupported_snapshot_entry", self.commit)
            path = path.rpartition("/")[0]
        return GitRejection("path_not_found", self.commit)

    def read(self, path: str) -> bytes | GitRejection:
        location = self.location(path)
        if isinstance(location, GitRejection):
            return location
        return self._blobs[location.object_id]

    @property
    def unsupported_paths(self) -> frozenset[str]:
        """Pinned symlink and submodule paths, with no traversal or contents."""
        return self._unsupported


def _safe_path(path):
    return not _PATH_FORBIDDEN.search(path) and all(
        part.casefold() not in ("", ".", "..", ".git") for part in path.split("/")
    )


class _Refused(ValueError):
    def __init__(self, code, oid=None):
        self.code = code
        self.oid = oid


def _remaining(deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise _Refused("snapshot_timeout")
    return remaining


def _local_absolute(path):
    if not path.is_absolute() or ".." in path.parts:
        return False
    if os.name == "nt":
        import ctypes

        return bool(re.fullmatch(r"[A-Za-z]:", path.drive)) and (
            ctypes.windll.kernel32.GetDriveTypeW(path.anchor) == 3
        )
    return not str(path).startswith("//")


def _plain(path, *, directory):
    details = path.lstat()
    is_reparse_point = (
        getattr(details, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )
    test = stat.S_ISDIR if directory else stat.S_ISREG
    if is_reparse_point or not test(details.st_mode):
        raise _Refused("unsafe_repository_metadata")
    return details


def _present(path):
    try:
        path.lstat()
    except FileNotFoundError:
        return False
    return True


def _repository(root, deadline):
    if not _local_absolute(root):
        raise _Refused("invalid_repository")
    for directory in (*reversed(root.parents), root):
        _remaining(deadline)
        _plain(directory, directory=True)
    metadata = root / ".git" if _present(root / ".git") else root
    _plain(metadata, directory=True)
    if _present(metadata / "commondir"):
        raise _Refused("unsupported_object_store")
    for name in ("HEAD", "config"):
        if _plain(metadata / name, directory=False).st_size > MAX_BLOB_BYTES:
            raise _Refused("repository_metadata_limit")
    with (metadata / "HEAD").open("rb") as head:
        data = head.read(MAX_BLOB_BYTES + 1)
    if not re.fullmatch(
        rb"(?:[0-9a-f]{40}|[0-9a-f]{64}|ref: refs/[^\x00-\x20\x7f\\]+)\n?", data
    ):
        raise _Refused("repository_metadata")
    objects = metadata / "objects"
    _plain(objects, directory=True)
    info = objects / "info"
    if _present(info):
        _plain(info, directory=True)
        if any(_present(info / name) for name in ("alternates", "http-alternates")):
            raise _Refused("unsupported_object_store")
    # Git may open pack indexes or loose objects by name. Reject redirected
    # filesystem entries before giving the plumbing process the object directory.
    with os.scandir(objects) as entries:
        for entry in entries:
            _remaining(deadline)
            if entry.name.lower() == "pack" or re.fullmatch(
                r"[0-9a-fA-F]{2}", entry.name
            ):
                _plain(Path(entry.path), directory=True)
                with os.scandir(entry.path) as files:
                    for item in files:
                        _remaining(deadline)
                        _plain(Path(item.path), directory=False)
                        if item.name.lower().endswith(".promisor"):
                            raise _Refused("unsupported_object_store")
    return metadata, objects


def _environment(scratch):
    missing_config = str(scratch / "no-config")
    env = {
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": missing_config,
        "GIT_CONFIG_SYSTEM": missing_config,
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_NO_REPLACE_OBJECTS": "1",
        "GIT_OPTIONAL_LOCKS": "0",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_ALLOW_PROTOCOL": "",
        "GIT_PROTOCOL_FROM_USER": "0",
        "LC_ALL": "C",
    }
    if os.name == "nt":
        env["SystemRoot"] = os.environ["SystemRoot"]
    return env


def _git(git, args, scratch, env, deadline, exchange, failure):
    _remaining(deadline)
    with subprocess.Popen(
        [str(git), *args],
        cwd=scratch,
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        shell=False,
    ) as process:
        outcome = []

        def communicate():
            try:
                value = exchange(process.stdin, process.stdout)
                process.stdin.close()
                if process.wait():
                    raise _Refused(failure)
            except _Refused as error:
                outcome.append((False, (error.code, error.oid)))
            except Exception:  # noqa: BLE001 - Keep worker exceptions out of subprocess diagnostics.
                outcome.append((False, (failure, None)))
            else:
                outcome.append((True, value))

        worker = Thread(target=communicate, daemon=True)
        worker.start()
        try:
            worker.join(_remaining(deadline))
            if worker.is_alive():
                raise _Refused("snapshot_timeout")
        finally:
            if process.poll() is None:
                process.kill()
            worker.join()
        _remaining(deadline)
        if not outcome:
            raise _Refused(failure)
        success, value = outcome[0]
        if not success:
            raise _Refused(*value)
        return value


def _object_format(git, metadata, scratch, env, deadline):
    def config_output(stdin, stdout):
        payload = stdout.read(MAX_BLOB_BYTES + 1)
        if len(payload) > MAX_BLOB_BYTES:
            raise _Refused("repository_metadata_limit")
        return payload

    raw = _git(
        git,
        [
            "config",
            "--no-includes",
            "--file",
            str(metadata / "config"),
            "--null",
            "--list",
        ],
        scratch,
        env,
        deadline,
        config_output,
        "repository_metadata",
    )
    settings = {}
    for entry in raw.split(b"\0"):
        name, _, value = entry.partition(b"\n")
        if name in (b"core.repositoryformatversion", b"extensions.objectformat"):
            if name in settings:
                raise _Refused("repository_metadata")
            settings[name] = value
        if (
            name == b"extensions.partialclone"
            or name.endswith(b".promisor")
            and name.startswith(b"remote.")
        ):
            raise _Refused("unsupported_object_store")
    version = settings.get(b"core.repositoryformatversion")
    algorithm = settings.get(b"extensions.objectformat", b"sha1")
    if version not in (b"0", b"1") or algorithm not in (b"sha1", b"sha256"):
        raise _Refused("repository_metadata")
    if b"extensions.objectformat" in settings and version != b"1":
        raise _Refused("repository_metadata")
    return algorithm.decode("ascii")


class _Objects:
    def __init__(self, stdin, stdout, algorithm):
        self.stdin = stdin
        self.stdout = stdout
        self.algorithm = algorithm

    def _request(self, action, oid, kind):
        wire_oid = oid.encode("ascii")
        try:
            self.stdin.write(action + b" " + wire_oid + b"\n")
            self.stdin.flush()
        except OSError:
            raise _Refused("object_unreadable", oid) from None
        line = self.stdout.readline(128)
        if line == wire_oid + b" missing\n":
            raise _Refused("object_missing", oid)
        name, _, tail = line.partition(b" ")
        object_type, _, size = tail.removesuffix(b"\n").partition(b" ")
        if name != wire_oid or not line.endswith(b"\n") or not size.isdigit():
            raise _Refused("object_unreadable", oid)
        if object_type != kind:
            raise _Refused("object_type", oid)
        return int(size)

    def size(self, oid, kind):
        return self._request(b"info", oid, kind)

    def read(self, oid, kind, size):
        if self._request(b"contents", oid, kind) != size:
            raise _Refused("object_unreadable", oid)
        data = self.stdout.read(size)
        if len(data) != size or self.stdout.read(1) != b"\n":
            raise _Refused("object_unreadable", oid)
        digest = hashlib.new(
            self.algorithm, kind + b" " + str(size).encode("ascii") + b"\0"
        )
        digest.update(data)
        if digest.hexdigest() != oid:
            raise _Refused("object_digest_mismatch", oid)
        return data

    def metadata(self, oid, kind):
        size = self.size(oid, kind)
        if size > MAX_BLOB_BYTES:
            raise _Refused("snapshot_metadata_limit", oid)
        return self.read(oid, kind, size)


def _commit_tree(data, commit):
    headers, separator, _ = data.partition(b"\n\n")
    first, _, rest = headers.partition(b"\n")
    tree = first.removeprefix(b"tree ")
    if (
        not separator
        or first == tree
        or len(tree) != len(commit)
        or not _HEX.fullmatch(tree)
    ):
        raise _Refused("malformed_commit", commit)
    lines = iter(rest.split(b"\n"))
    line = next(lines, b"")
    while line.startswith(b"parent "):
        parent = line[7:]
        if len(parent) != len(commit) or not _HEX.fullmatch(parent):
            raise _Refused("malformed_commit", commit)
        line = next(lines, b"")
    for identity in (b"author ", b"committer "):
        if not line.startswith(identity) or not _IDENT.fullmatch(line[len(identity) :]):
            raise _Refused("malformed_commit", commit)
        line = next(lines, None)
    continuation = False
    while line is not None:
        key, _, value = line.partition(b" ")
        if (
            b"\0" in line
            or (not key and not continuation)
            or (
                key
                and (
                    not value
                    or not re.fullmatch(rb"[A-Za-z0-9-]+", key)
                    or key in (b"tree", b"parent", b"author", b"committer")
                )
            )
        ):
            raise _Refused("malformed_commit", commit)
        continuation = True
        line = next(lines, None)
    return tree.decode("ascii")


def _entries(raw, oid, budget):
    offset = 0
    previous = b""
    names = set()
    width = len(oid) // 2
    while offset < len(raw):
        if not budget:
            raise _Refused("snapshot_entry_limit", oid)
        budget -= 1
        end = raw.find(b"\0", offset)
        if end < 0 or end + width >= len(raw):
            raise _Refused("malformed_tree", oid)
        mode, _, name = raw[offset:end].partition(b" ")
        if mode not in (b"40000", b"100644", b"100755", b"120000", b"160000"):
            raise _Refused("malformed_tree", oid)
        order = name + (b"/" if mode == b"40000" else b"")
        if order <= previous or name in names:
            raise _Refused("malformed_tree", oid)
        previous = order
        names.add(name)
        try:
            part = name.decode("utf-8")
        except UnicodeDecodeError:
            raise _Refused("invalid_snapshot_path", oid) from None
        if "/" in part or not _safe_path(part):
            raise _Refused("invalid_snapshot_path", oid)
        entry_oid = raw[end + 1 : end + 1 + width].hex()
        if not int(entry_oid, 16):
            raise _Refused("malformed_tree", oid)
        yield mode, part, entry_oid
        offset = end + 1 + width


def _snapshot(objects, commit, deadline):
    tree = _commit_tree(objects.metadata(commit, b"commit"), commit)
    locations = {}
    blobs = {}
    unsupported = set()
    total_bytes = total_entries = total_tree_bytes = total_path_bytes = 0
    # Keep paths as linked segments until a location is needed. This avoids a
    # quadratic prefix buffer for many nested trees.
    pending = [(None, tree)]
    while pending:
        prefix, oid = pending.pop()
        raw = objects.metadata(oid, b"tree")
        total_tree_bytes += len(raw)
        if total_tree_bytes > MAX_SNAPSHOT_BYTES:
            raise _Refused("snapshot_metadata_limit", oid)
        for mode, name, entry in _entries(raw, oid, MAX_TREE_ENTRIES - total_entries):
            _remaining(deadline)
            total_entries += 1
            path_size = len(name.encode("utf-8")) + (prefix[2] + 1 if prefix else 0)
            if mode == b"40000":
                pending.append(((prefix, name, path_size), entry))
                continue
            total_path_bytes += path_size
            if total_path_bytes > MAX_SNAPSHOT_BYTES:
                raise _Refused("snapshot_metadata_limit", oid)
            parts = [name]
            parent = prefix
            while parent is not None:
                parent, part, _ = parent
                parts.append(part)
            path = "/".join(reversed(parts))
            if mode in (b"120000", b"160000"):
                unsupported.add(path)
                continue
            # The cumulative bound counts each selected location, including
            # paths that point at the same blob.
            size = len(blobs[entry]) if entry in blobs else objects.size(entry, b"blob")
            if size > MAX_BLOB_BYTES:
                raise _Refused("snapshot_blob_limit", entry)
            total_bytes += size
            if total_bytes > MAX_SNAPSHOT_BYTES:
                raise _Refused("snapshot_byte_limit", entry)
            if entry not in blobs:
                blobs[entry] = objects.read(entry, b"blob", size)
            locations[path] = SnapshotLocation(
                commit, tree, path, entry, mode.decode("ascii"), size
            )
    return Snapshot(
        commit,
        tree,
        MappingProxyType(locations),
        MappingProxyType(blobs),
        frozenset(unsupported),
    )


@dataclass(frozen=True)
class LocalGitRepository:
    """An operator-selected local root and trusted, installed Git executable.

    The operator must keep repository metadata stable during the read. Neither
    argument is selected from a request or discovered inside the repository.
    """

    root: Path = field(repr=False)
    git: Path = field(repr=False)
    timeout: float

    def pin(self, revision: str) -> Snapshot | GitRejection:
        if type(revision) is not str or not re.fullmatch(
            r"(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})", revision
        ):
            return GitRejection("invalid_revision")
        commit = revision.lower()
        try:
            if not math.isfinite(self.timeout) or self.timeout <= 0:
                raise _Refused("invalid_timeout")
            if not _local_absolute(self.git) or (
                os.name == "nt" and self.git.suffix.lower() != ".exe"
            ):
                raise _Refused("invalid_git_executable")
            return self._pin(commit, time.monotonic() + self.timeout)
        except _Refused as error:
            return GitRejection(error.code, commit, error.oid)
        except (OSError, UnicodeError, ValueError, KeyError):
            return GitRejection("repository_metadata", commit)

    def _pin(self, commit, deadline):
        metadata, objects = _repository(self.root, deadline)
        with tempfile.TemporaryDirectory(prefix="specguard-git-") as directory:
            scratch = Path(directory)
            env = _environment(scratch)
            algorithm = _object_format(self.git, metadata, scratch, env, deadline)
            if algorithm != _GIT_HASHES[len(commit)]:
                raise _Refused("invalid_revision")
            # Give Git clean metadata and only the approved object directory.
            # This keeps repository hooks, config, replacements and worktree
            # metadata out of the object reader.
            (scratch / "HEAD").write_bytes(b"ref: refs/heads/unused\n")
            (scratch / "refs").mkdir()
            (scratch / "objects").mkdir()
            config = b"[core]\n\tbare = true\n\trepositoryFormatVersion = "
            config += (
                b"1\n[extensions]\n\tobjectFormat = sha256\n"
                if algorithm == "sha256"
                else b"0\n"
            )
            (scratch / "config").write_bytes(config)
            env["GIT_OBJECT_DIRECTORY"] = str(objects)
            return _git(
                self.git,
                ["--git-dir", str(scratch), "cat-file", "--batch-command"],
                scratch,
                env,
                deadline,
                lambda stdin, stdout: _snapshot(
                    _Objects(stdin, stdout, algorithm), commit, deadline
                ),
                "object_unreadable",
            )
