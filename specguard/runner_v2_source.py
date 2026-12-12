"""Synthetic Git snapshot verification and independent guest source staging."""

import hashlib
from dataclasses import dataclass

from .runner_v2_wire import (
    CHUNK, MAX_BLOB, MAX_ENTRIES, MAX_SOURCE, OID_SIZES, Entry, ProtocolDenied,
    decode_manifest, path_components, require, sha,
)


def git_hash(kind, size, git_format):
    value = hashlib.new(git_format, usedforsecurity=git_format != "sha1")
    value.update(f"{kind} {size}\0".encode("ascii"))
    return value


class SourcePaths:
    def __init__(self):
        self._paths = {}
        self.directories = set()

    def add(self, path):
        parts = path_components(path)
        for count in range(1, len(parts) + 1):
            exact = b"/".join(parts[:count])
            directory = count < len(parts)
            folded = exact.lower()
            previous = self._paths.get(folded)
            if previous is not None:
                old_path, old_directory = previous
                if old_path != exact:
                    raise ProtocolDenied("component_casefold" if directory and old_directory
                                         else "source-path-alias")
                require(directory and old_directory, "source-path-collision")
            self._paths[folded] = exact, directory
            if directory:
                self.directories.add(exact)


@dataclass(frozen=True, slots=True)
class SourcePlan:
    entries: tuple[Entry, ...]
    directories: frozenset[bytes]
    total: int
    source_digest: bytes
    manifest_digest: bytes

    @classmethod
    def verify(cls, manifest_bytes, objects, *, frozen):
        """Resolve the entire root recursively from synthetic object payloads only."""
        require(frozen is True, "snapshot-origin")
        manifest = decode_manifest(manifest_bytes)
        git_format = manifest["gitFormat"]
        oid_width = OID_SIZES[git_format]
        root = bytes.fromhex(manifest["tree"])
        verified_objects = set()
        blob_digests = {}

        def read(oid, kind):
            require(len(oid) == oid_width and any(oid), "snapshot-oid")
            value = objects.get(oid)
            require(type(value) is tuple and len(value) == 2 and value[0] == kind and type(value[1]) is bytes,
                    "snapshot-object")
            raw = value[1]
            cap = MAX_BLOB if kind == "blob" else 32 * 1024**2
            require(len(raw) <= cap, "snapshot-object-size")
            if (oid, kind) not in verified_objects:
                digest = git_hash(kind, len(raw), git_format)
                digest.update(raw)
                require(digest.digest() == oid, "snapshot-object-identity")
                verified_objects.add((oid, kind))
            return raw

        commit = read(bytes.fromhex(manifest["commit"]), "commit")
        first, separator, headers = commit.partition(b"\n")
        require(separator and first == b"tree " + root.hex().encode("ascii") and b"\n\n" in commit
                and not any(line.startswith(b"tree ") for line in headers.split(b"\n\n", 1)[0].split(b"\n")),
                "snapshot-root")
        leaves = {}
        paths = SourcePaths()
        total = 0
        tree_bytes = 0

        def walk(oid, prefix):
            nonlocal total, tree_bytes
            raw = read(oid, "tree")
            tree_bytes += len(raw)
            require(raw and tree_bytes <= 32 * 1024**2, "snapshot-tree")
            position = 0
            previous = b""
            names = set()
            while position < len(raw):
                mode_end = raw.find(b" ", position, position + 8)
                name_end = raw.find(b"\0", mode_end + 1, mode_end + 130) if mode_end >= 0 else -1
                require(name_end > mode_end >= position and name_end + 1 + oid_width <= len(raw),
                        "snapshot-tree-layout")
                mode = raw[position:mode_end]
                name = raw[mode_end + 1:name_end]
                require(mode in (b"40000", b"100644", b"100755") and b"/" not in name and name not in names,
                        "snapshot-tree-entry")
                directory = mode == b"40000"
                order_key = name + (b"/" if directory else b"\0")
                require(order_key > previous, "snapshot-tree-order")
                previous = order_key
                names.add(name)
                position = name_end + 1 + oid_width
                child = raw[name_end + 1:position]
                path = prefix + name
                path_components(path)
                if directory:
                    walk(child, path + b"/")
                else:
                    paths.add(path)
                    content = read(child, "blob")
                    total += len(content)
                    require(len(leaves) < MAX_ENTRIES and total <= MAX_SOURCE, "snapshot-source-size")
                    if child not in blob_digests:
                        blob_digests[child] = sha(content)
                    leaves[path] = int(mode == b"100755"), child, len(content), blob_digests[child]

        walk(root, b"")
        require(leaves, "snapshot-empty")
        entries = tuple(Entry(index, path, *leaves[path]) for index, path in enumerate(sorted(leaves)))
        digest = hashlib.sha256()
        for entry in entries:
            digest.update(entry.encode())
        require(digest.hexdigest() == manifest["source"], "snapshot-source-digest")
        return cls(entries, frozenset(paths.directories), total, digest.digest(), sha(manifest_bytes))


@dataclass(frozen=True, slots=True)
class MountObservation:
    leaves: tuple[bytes, ...]
    directories: tuple[bytes, ...]
    modes: tuple[int, ...]
    read_only: bool
    no_writers: bool
    confined: bool


class SourceReceiver:
    """Verify guest bytes independently and keep the publication private until closure."""

    def __init__(self, manifest, plan):
        self.manifest = manifest
        self.plan = plan
        self.entries = []
        self.paths = SourcePaths()
        self.digests = hashlib.sha256()
        self.count = self.total = self.declared_total = 0
        self.current = None
        self.offset = 0
        self.blob_hash = self.content_hash = None

    def begin(self, body):
        count, total = body
        if self.plan is not None:
            require((count, total) == (len(self.plan.entries), self.plan.total), "source-declaration-pin")
        self.count, self.declared_total = count, total

    def entry(self, entry):
        require(self.current is None and entry.ordinal == len(self.entries) < self.count, "source-entry-order")
        self.paths.add(entry.path)
        require(not self.entries or self.entries[-1].path < entry.path, "source-path-order")
        git_format = self.manifest["gitFormat"]
        require(len(entry.oid) == OID_SIZES[git_format], "source-oid-width")
        if self.plan is not None:
            require(entry == self.plan.entries[entry.ordinal], "source-membership")
        self.total += entry.length
        require(self.total <= self.declared_total, "source-declared-size")
        self.current, self.offset = entry, 0
        self.blob_hash = git_hash("blob", entry.length, git_format)
        self.content_hash = hashlib.sha256()
        if entry.length == 0:
            self._complete()

    def data(self, chunk):
        entry = self.current
        require(entry is not None and chunk.index == entry.ordinal and chunk.offset == self.offset,
                "source-data-order")
        size = len(chunk.content)
        require(size == min(CHUNK, entry.length - self.offset), "source-chunk-size")
        self.blob_hash.update(chunk.content)
        self.content_hash.update(chunk.content)
        self.offset += size
        if self.offset == entry.length:
            self._complete()

    def _complete(self):
        entry = self.current
        require(self.content_hash.digest() == entry.digest, "source-content-digest")
        require(self.blob_hash.digest() == entry.oid, "git_oid")
        self.digests.update(entry.encode())
        self.entries.append(entry)
        self.current = self.blob_hash = self.content_hash = None

    def end(self, digest, mount):
        require(self.current is None and len(self.entries) == self.count and self.total == self.declared_total,
                "source-incomplete")
        require(self.digests.digest() == digest and digest.hex() == self.manifest["source"], "source-digest")
        expected = tuple(entry.path for entry in self.entries)
        modes = tuple(entry.mode for entry in self.entries)
        dirs = tuple(sorted(self.paths.directories))
        require(mount is not None and mount.read_only is True and mount.no_writers is True and mount.confined is True
                and mount.leaves == expected and tuple(sorted(mount.directories)) == dirs and mount.modes == modes,
                "source-publication")
        return tuple(self.entries)
