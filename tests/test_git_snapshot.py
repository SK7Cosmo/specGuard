"""Read-only snapshot oracles using disposable, offline synthetic repositories."""

import hashlib
import os
import shutil
import subprocess
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

from specguard.baseline import stage_baseline
from specguard.git_snapshot import (
    GitRejection,
    LocalGitRepository,
    Snapshot,
    _environment,
    _git,
    _Refused,
)
from specguard.specification import SpecFormat, stage_specification
from tests.test_specification import MARKDOWN

GIT = shutil.which("git")


@unittest.skipUnless(GIT, "an installed Git executable is required")
class SnapshotTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="specguard-snapshot-")
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.repo = self.root / "selected"
        self.repo.mkdir()
        self.fixture_env = {
            name: os.environ[name]
            for name in ("SystemRoot", "PATH")
            if name in os.environ
        } | {
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_PROTOCOL_FROM_USER": "0",
            "GIT_ALLOW_PROTOCOL": "",
        }
        self.git("init", "--template=", "--object-format=sha1")
        (self.root / "sentinel.txt").write_bytes(b"outside-snapshot-sentinel")
        (self.repo / "src").mkdir()
        self.source = self.repo / "src" / "app.py"
        self.source.write_bytes(b"committed-bytes\r\n")
        self.git("add", "--", "src/app.py")
        self.commit = self.record()
        self.adapter = LocalGitRepository(self.repo, Path(GIT), timeout=15)
        self.metadata = self.repo / ".git"

    def git(self, *args, data=None):
        result = subprocess.run(
            [
                GIT,
                "-c",
                "user.name=Fixture",
                "-c",
                "user.email=fixture@example.invalid",
                "-c",
                "core.autocrlf=false",
                *args,
            ],
            cwd=self.repo,
            env=self.fixture_env,
            input=data,
            capture_output=True,
            check=True,
            timeout=10,
        )
        return result.stdout.strip()

    def record(self):
        self.git("commit", "--no-verify", "-m", "Synthetic snapshot")
        return self.git("rev-parse", "HEAD").decode()

    def loose(self, kind, contents):
        envelope = kind + b" " + str(len(contents)).encode() + b"\0" + contents
        oid = hashlib.sha1(envelope).hexdigest()
        folder = self.metadata / "objects" / oid[:2]
        folder.mkdir(exist_ok=True)
        (folder / oid[2:]).write_bytes(zlib.compress(envelope))
        return oid

    def commit_with_tree(self, tree):
        return self.loose(
            b"commit",
            (
                f"tree {tree}\nauthor Fixture <fixture@example.invalid> 1 +0000\n"
                "committer Fixture <fixture@example.invalid> 1 +0000\n\nFixture\n"
            ).encode(),
        )

    def digest_tree(self):
        return {
            path.relative_to(self.repo).as_posix(): hashlib.sha256(
                path.read_bytes()
            ).digest()
            for path in self.repo.rglob("*")
            if path.is_file()
        }

    def test_pinned_bytes_and_identity_ignore_working_tree_and_ambient_git(self):
        self.source.write_bytes(b"uncommitted")
        (self.repo / "untracked.txt").write_bytes(b"untracked")
        before = self.digest_tree()
        tree = self.git("rev-parse", f"{self.commit}^{{tree}}").decode()
        with patch.dict(
            os.environ,
            {"GIT_DIR": str(self.root), "GIT_OBJECT_DIRECTORY": str(self.root)},
        ):
            snapshot = self.adapter.pin(self.commit)
        self.assertIsInstance(snapshot, Snapshot)
        self.assertEqual(snapshot.tree, tree)
        self.assertEqual(snapshot.read("src/app.py"), b"committed-bytes\r\n")
        self.assertEqual(snapshot.location("src/app.py").commit, self.commit)
        self.assertEqual(snapshot.location("src/app.py").path, "src/app.py")
        self.assertEqual(snapshot.id, self.adapter.pin(self.commit.upper()).id)
        self.assertEqual(snapshot.read("untracked.txt").code, "path_not_found")
        self.assertEqual(before, self.digest_tree())

    def test_refuses_escape_symlink_and_submodule_with_no_external_reads(self):
        link = self.git(
            "hash-object", "-w", "--stdin", data=b"../sentinel.txt"
        ).decode()
        self.git("update-index", "--add", "--cacheinfo", f"120000,{link},link")
        self.git("update-index", "--add", "--cacheinfo", f"160000,{self.commit},module")
        snapshot = self.adapter.pin(self.record())
        self.assertIsInstance(snapshot, Snapshot)
        for invalid in (
            "../sentinel.txt",
            "src/../app.py",
            "/sentinel.txt",
            "C:/sentinel.txt",
            "src\\app.py",
            "src//app.py",
            "src/./app.py",
            ".git/config",
        ):
            self.assertEqual(snapshot.read(invalid).code, "invalid_snapshot_path")
        for blocked in ("link", "link/sentinel.txt", "module", "module/src/app.py"):
            self.assertEqual(snapshot.read(blocked).code, "unsupported_snapshot_entry")
        self.assertEqual(
            (self.root / "sentinel.txt").read_bytes(), b"outside-snapshot-sentinel"
        )

    def test_bad_revision_and_missing_or_malformed_objects_keep_old_snapshot(self):
        previous = self.adapter.pin(self.commit)
        for value in ("HEAD", self.commit[:12], self.commit + "^{tree}", "-invalid"):
            self.assertEqual(self.adapter.pin(value).code, "invalid_revision")
        self.assertEqual(self.adapter.pin("e" * 40).code, "object_missing")
        missing_blob = self.loose(b"tree", b"100644 no-data\0" + b"\x99" * 20)
        malformed_tree = self.loose(b"tree", b"incomplete metadata")
        for tree, code in (
            (missing_blob, "object_missing"),
            (malformed_tree, "malformed_tree"),
        ):
            broken = self.commit_with_tree(tree)
            result = self.adapter.pin(broken)
            self.assertIsInstance(result, GitRejection)
            self.assertEqual(result.code, code)
            self.assertEqual(result.commit, broken)
        self.assertEqual(previous.read("src/app.py"), b"committed-bytes\r\n")

    def test_commit_and_blob_have_verified_object_types_and_content_digests(self):
        blob = self.loose(b"blob", b"original")
        self.assertEqual(self.adapter.pin(blob).code, "object_type")
        malformed = self.loose(b"commit", b"no commit header")
        self.assertEqual(self.adapter.pin(malformed).code, "malformed_commit")
        tree = self.loose(b"tree", b"100644 sample.txt\0" + bytes.fromhex(blob))
        selected = self.commit_with_tree(tree)
        payload = self.metadata / "objects" / blob[:2] / blob[2:]
        payload.write_bytes(zlib.compress(b"blob 8\0modified"))
        result = self.adapter.pin(selected)
        self.assertEqual(
            (result.code, result.object_id), ("object_digest_mismatch", blob)
        )

    def test_rejects_alternates_and_malformed_repository_metadata(self):
        info = self.metadata / "objects" / "info"
        outside = self.root / "unapproved-objects"
        outside.mkdir()
        alternate = info / "alternates"
        alternate.write_text(outside.as_posix(), encoding="ascii")
        result = self.adapter.pin(self.commit)
        self.assertEqual(result.code, "unsupported_object_store")
        self.assertNotIn(str(outside), repr(result))
        alternate.unlink()
        (self.metadata / "config").write_bytes(b"[broken section")
        self.assertEqual(self.adapter.pin(self.commit).code, "repository_metadata")

    def test_git_config_does_not_follow_includes_or_load_remote_settings(self):
        outside = self.root / "outside-config"
        outside.write_bytes(b"[invalid external config")
        with (self.metadata / "config").open("ab") as config:
            config.write(
                (
                    f'\n[include]\n path = "{outside.as_posix()}"\n'
                    '[remote "origin"]\n url = https://example.invalid/\n'
                ).encode()
            )
        before = self.digest_tree()
        self.assertIsInstance(self.adapter.pin(self.commit), Snapshot)
        self.assertEqual(self.adapter.pin("e" * 40).code, "object_missing")
        self.assertEqual(before, self.digest_tree())
        self.assertEqual(outside.read_bytes(), b"[invalid external config")

    def test_pack_and_baseline_use_commit_tree_bytes_and_scoped_revisions(self):
        self.git("repack", "-ad")
        self.git("prune-packed")
        snapshot = self.adapter.pin(self.commit)
        self.assertIsInstance(snapshot, Snapshot)
        spec = stage_specification(MARKDOWN, SpecFormat.MARKDOWN)
        baseline = stage_baseline("audit-one", spec, snapshot)
        self.assertEqual(baseline.id, stage_baseline("audit-one", spec, snapshot).id)
        self.assertNotEqual(baseline.id, stage_baseline("audit-two", spec, snapshot).id)
        changed = stage_specification(MARKDOWN + b"\n", SpecFormat.MARKDOWN)
        successor = stage_baseline("audit-one", changed, snapshot)
        self.assertNotEqual(baseline.id, successor.id)
        self.assertEqual(baseline.requirement_ref("SG-R001").object_id, "SG-R001")
        self.assertEqual(successor.requirement_ref("SG-R001").revision, 1)
        self.assertEqual(
            successor.criterion_ref("SG-R001-AC01").baseline_id, successor.id
        )
        start = MARKDOWN.index(b"## SG-R001")
        second = MARKDOWN.index(b"## SG-R002")
        reordered = stage_specification(
            MARKDOWN[:start] + MARKDOWN[second:] + b"\r\n" + MARKDOWN[start:second],
            SpecFormat.MARKDOWN,
        )
        self.assertEqual(
            [row.id for row in reordered.requirements], ["SG-R002", "SG-R001"]
        )
        reordered_baseline = stage_baseline("audit-one", reordered, snapshot)
        self.assertNotEqual(reordered_baseline.id, baseline.id)
        for requirement_id in ("SG-R001", "SG-R002"):
            earlier = baseline.requirement_ref(requirement_id)
            later = reordered_baseline.requirement_ref(requirement_id)
            self.assertEqual(
                (later.object_id, later.revision), (earlier.object_id, earlier.revision)
            )
        self.source.write_bytes(b"new commit")
        self.git("add", "--", "src/app.py")
        second_snapshot = self.adapter.pin(self.record())
        self.assertNotEqual(
            stage_baseline("audit-one", spec, second_snapshot).id, baseline.id
        )

    def test_blob_limit_does_not_capture_unbounded_stdout(self):
        oid = self.git(
            "hash-object", "-w", "--stdin", data=b"x" * (16 * 1024**2 + 1)
        ).decode()
        self.git("update-index", "--add", "--cacheinfo", f"100644,{oid},bounded.bin")
        result = self.adapter.pin(self.record())
        self.assertEqual(result.code, "snapshot_blob_limit")
        self.assertEqual(result.object_id, oid)

    def test_tree_entry_bounds_timeout_and_sha256_repositories(self):
        with patch("specguard.git_snapshot.MAX_TREE_ENTRIES", 1):
            self.assertEqual(self.adapter.pin(self.commit).code, "snapshot_entry_limit")
        short = LocalGitRepository(self.repo, Path(GIT), timeout=1e-12)
        self.assertEqual(short.pin(self.commit).code, "snapshot_timeout")
        self.repo = self.root / "sha256"
        self.repo.mkdir()
        self.git("init", "--template=", "--object-format=sha256")
        (self.repo / "file.txt").write_bytes(b"synthetic sha256")
        self.git("add", "--", "file.txt")
        commit = self.record()
        adapter = LocalGitRepository(self.repo, Path(GIT), timeout=15)
        snapshot = adapter.pin(commit)
        self.assertIsInstance(snapshot, Snapshot)
        self.assertEqual(len(snapshot.tree), 64)
        self.assertEqual(snapshot.read("file.txt"), b"synthetic sha256")

    def test_git_worker_timeout_before_monotonic_clock_advances(self):
        # The child waits for stdin EOF, so the worker cannot finish before
        # the timed join. Simulate a deadline within one clock tick.
        with (
            patch("specguard.git_snapshot.time.monotonic", return_value=1000.0),
            self.assertRaises(_Refused) as rejection,
        ):
            _git(
                Path(GIT),
                ["hash-object", "--stdin"],
                self.root,
                _environment(self.root),
                1000.0 + 1e-12,
                lambda stdin, stdout: stdout.read(),
                "repository_metadata",
            )
        self.assertEqual(rejection.exception.code, "snapshot_timeout")
