"""Trace the real Local Engineering intake on Linux against disposable synthetic objects."""

import argparse
import base64
import hashlib
import json
import os
import re
import shlex
import socket
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GIT = "/usr/bin/git"
STRACE = "/usr/bin/strace"
SPEC = b"## SG-R001\nRecords are available.\n### SG-R001-AC01\nThe records field is available.\n"
REPORT = (
    b'<testsuite><testcase classname="test_fixture" name="test_records"/></testsuite>'
)
OUTSIDE = b"g9f2-outside-sentinel"
SUBMODULE = b"g9f2-submodule-sentinel"
RUNTIME = {
    "PATH": "/usr/bin:/bin",
    "LC_ALL": "C",
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_ALLOW_PROTOCOL": "",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encoded(data):
    return base64.b64encode(data).decode("ascii")


def git(repo, *args, body=None):
    return (
        subprocess.check_output(
            [GIT, *args], cwd=repo, env=RUNTIME, input=body, timeout=10
        )
        .strip()
        .decode("ascii")
    )


def object_(repo, kind, body):
    return git(
        repo, "hash-object", "-t", kind, "--literally", "-w", "--stdin", body=body
    )


def commit(repo, tree):
    ident = b"Fixture <fixture@example.invalid> 1 +0000\n"
    return object_(
        repo,
        "commit",
        f"tree {tree}\n".encode()
        + b"author "
        + ident
        + b"committer "
        + ident
        + b"\nG9F2 fixture\n",
    )


def fixtures(root, port):
    repo = root / "repo"
    repo.mkdir()
    git(repo, "init", "-q", "--template=", "--object-format=sha1")
    outside = root / "outside-marker.txt"
    outside.write_bytes(OUTSIDE)
    (repo / "escape-link").symlink_to(outside)
    module = repo / "nested-module"
    module.mkdir()
    git(module, "init", "-q", "--template=", "--object-format=sha1")
    (module / "module-marker.txt").write_bytes(SUBMODULE)
    module_blob = object_(module, "blob", SUBMODULE)
    module_tree = git(
        module,
        "mktree",
        body=f"100644 blob {module_blob}\tmodule-marker.txt\n".encode(),
    )
    module_commit = commit(module, module_tree)
    (module / ".git/HEAD").write_text(module_commit + "\n", encoding="ascii")
    regular = object_(
        repo, "blob", b"def test_records():\n    assert 'records' in response\n"
    )
    link = object_(repo, "blob", b"../outside-marker.txt")
    clean_tree = git(
        repo,
        "mktree",
        "--missing",
        body=(
            f"120000 blob {link}\tescape-link\n160000 commit {module_commit}\tnested-module\n"
            f"100644 blob {regular}\ttest_fixture.py\n"
        ).encode(),
    )
    malformed_tree = object_(repo, "tree", b"not a tree")
    wrong_blob = object_(repo, "blob", b"valid bytes")
    blob_tree = git(
        repo, "mktree", body=f"100644 blob {wrong_blob}\tsource.txt\n".encode()
    )
    bad_blob_file = repo / ".git/objects" / wrong_blob[:2] / wrong_blob[2:]
    bad_blob_file.chmod(0o600)
    bad_blob_file.write_bytes(zlib.compress(b"blob 11\0other bytes"))
    with (repo / ".git/config").open("a", encoding="ascii") as config:
        config.write(
            f'\n[remote "origin"]\n url = http://127.0.0.1:{port}/retrieval-sentinel\n'
        )
    return {
        "valid": commit(repo, clean_tree),
        "regular": regular,
        "invalid": {
            "missing": ["1" * 40, "object_missing", "1" * 40],
            "tree": [commit(repo, malformed_tree), "malformed_tree", malformed_tree],
            "blob": [commit(repo, blob_tree), "object_digest_mismatch", wrong_blob],
        },
    }


def source_inventory(repo):
    entries = {}
    for path in sorted(repo.rglob("*")):
        name = path.relative_to(repo).as_posix()
        if path.is_symlink():
            entries[name] = ["symlink", os.readlink(path)]
        elif path.is_file():
            entries[name] = ["file", sha(path.read_bytes())]
        elif path.is_dir():
            entries[name] = ["directory"]
    return entries


def run_product(root, mode, packages, node):
    sys.path.insert(0, str(ROOT))
    sys.path.append(str(packages))
    from specguard.evidence import ReportOrigin
    from specguard.git_snapshot import LocalGitRepository
    from specguard.local_workflow import LocalWorkflow, WorkflowFailure
    from specguard.session import MAX_SECONDS, Session

    fixture = json.loads((root / "fixture.json").read_bytes())
    pin = fixture["valid"]
    selected = fixture["invalid"].get(mode)
    workflow = LocalWorkflow(
        root / "audit.db",
        LocalGitRepository(root / "repo", Path(GIT), 10),
        (pin,) if selected is None else (pin, selected[0]),
        node,
        report_origins={sha(REPORT): ReportOrigin(pin, sha(SPEC), "g9f2-report")},
    )
    session = Session()
    proof = session.exchange(session.begin().encode("ascii")).encode("ascii")

    def call(operation, data, key=None):
        return workflow.perform(
            operation,
            json.dumps(data).encode(),
            key,
            lambda: session.authorize(proof),
            principal=session.authenticated_principal(proof),
            expiry=session.issued + MAX_SECONDS,
        )

    if mode == "ac01":
        stage = {
            "baseline": None,
            "version": 0,
            "revision": pin,
            "format": "markdown",
            "content": encoded(SPEC),
        }
        view = call("stage", stage, "stage")
        baseline = view["current"]
        snapshot = workflow.snapshots[pin]
        refusal = {}
        for path, reason in (
            ("../outside-marker.txt", "invalid_snapshot_path"),
            ("escape-link", "unsupported_snapshot_entry"),
            ("nested-module/module-marker.txt", "unsupported_snapshot_entry"),
        ):
            assert snapshot.read(path).code == reason
            try:
                call("source", {"baseline": baseline, "object": path, "offset": 0})
            except WorkflowFailure as error:
                assert error.status == 422
                refusal[path] = reason
            else:
                raise AssertionError(f"Unexpected source response for {path}")
        notices = {row["path"] for row in view["audit"]["coverage"]["notices"]}
        assert {"escape-link", "nested-module"} <= notices
        view = call(
            "report",
            {
                "baseline": baseline,
                "version": view["version"],
                "source": "earlier.xml",
                "content": encoded(REPORT),
            },
            "report",
        )
        exported = call("export", {"baseline": baseline})["export"]
        assert all(marker.decode() not in exported for marker in (OUTSIDE, SUBMODULE))
        (root / "before.json").write_text(exported, encoding="ascii")
        return {
            "refusals": refusal,
            "notices": sorted(notices),
            "prior_export_sha256": sha(exported.encode()),
        }

    invalid_pin, reason, affected = selected
    previous = (root / "before.json").read_text(encoding="ascii")
    baseline = json.loads(previous)["baseline"]["id"]
    view = call("view", {"baseline": baseline})
    assert view["current"] == baseline and len(view["audit"]["reports"]) == 1
    try:
        call(
            "stage",
            {
                "baseline": baseline,
                "version": view["version"],
                "revision": invalid_pin,
                "format": "markdown",
                "content": encoded(SPEC),
            },
            f"reject-{mode}",
        )
    except WorkflowFailure as error:
        assert error.status == 422 and error.details["code"] == reason
        assert affected in error.details["message"]
    else:
        raise AssertionError(f"Unexpected activation for {mode}")
    assert call("view", {"baseline": baseline})["current"] == baseline
    assert call("export", {"baseline": baseline})["export"] == previous
    return {
        "code": reason,
        "affected": affected,
        "status": 422,
        "prior_export_sha256": sha(previous.encode()),
    }


def control(root, open_port, refused_port):
    marker = root / "outside-marker.txt"
    assert marker.read_bytes() == OUTSIDE
    assert (root / "repo/escape-link").read_bytes() == OUTSIDE
    assert (root / "repo/nested-module/module-marker.txt").read_bytes() == SUBMODULE
    (root / "control-write.txt").write_bytes(b"trusted observer control")
    for port in (open_port, refused_port):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
            result = client.connect_ex(("127.0.0.1", port))
            if port == open_port:
                assert result == 0
                client.sendall(b"g9f2-loopback-control")
            else:
                assert result == 111, result  # Linux ECONNREFUSED.


_SPAWN = re.compile(r"\b(?:clone3?|fork|vfork)(?:\(.*\)| resumed>)\s+= (\d+)\b")
_CALL = re.compile(r"^\d+\.\d+\s+(\w+)\(")
_NETWORK = {
    "socket",
    "socketpair",
    "connect",
    "bind",
    "listen",
    "accept",
    "accept4",
    "sendto",
    "sendmsg",
    "sendmmsg",
    "recvfrom",
    "recvmsg",
    "recvmmsg",
    "getsockopt",
    "setsockopt",
    "getsockname",
    "getpeername",
    "shutdown",
}


def inspect_trace(prefix):
    paths = sorted(prefix.parent.glob(prefix.name + ".*"))
    logs = {
        int(path.suffix[1:]): path.read_text(
            encoding="utf-8", errors="replace"
        ).splitlines()
        for path in paths
    }
    roots = {
        pid
        for pid, lines in logs.items()
        if any(f'execve("{GIT}"' in line and line.endswith("= 0") for line in lines)
    }
    assert roots
    found = set(roots)
    pending = list(roots)
    while pending:
        pid = pending.pop()
        for line in logs[pid]:
            match = _SPAWN.search(line)
            if match and int(match[1]) not in found:
                child = int(match[1])
                assert child in logs, (pid, child, line)
                found.add(child)
                pending.append(child)
    events = [
        (pid, match[1], line)
        for pid in sorted(found)
        for line in logs[pid]
        if (match := _CALL.match(line))
    ]
    exits = {
        pid: logs[pid][-1].split("+++ ", 1)[-1].removesuffix(" +++") for pid in found
    }
    assert all(
        status in {"exited with 0", "killed by SIGKILL"} for status in exits.values()
    ), exits
    return (
        roots,
        found,
        events,
        exits,
        {path.name: sha(path.read_bytes()) for path in paths},
    )


def open_categories(opened, root):
    categories = set()
    for _, _, line in opened:
        descriptor = re.search(r" = \d+<(/[^<>]+)(?:<[^>]+>)?>$", line)
        if not descriptor:
            continue
        path = descriptor[1]
        if path == "/etc/ld.so.cache" or path.startswith(("/usr/lib/", "/lib/")):
            categories.add("dynamic loader and libraries")
        elif path.startswith("/dev/null<") or path == "/dev/null":
            categories.add("null device")
            continue
        elif path == f"{root}/repo/.git/config":
            categories.add("selected repository config")
        elif path.startswith(f"{root}/repo/.git/objects/"):
            categories.add("selected object store")
        elif re.fullmatch(
            rf"{re.escape(str(root))}/specguard-git-[^/]+/(?:HEAD|config)", path
        ):
            categories.add("generated reader metadata")
        else:
            raise AssertionError(f"Unexpected successful Git file open: {line}")
        assert not any(
            flag in line for flag in ("O_WRONLY", "O_RDWR", "O_CREAT", "O_TRUNC")
        ), line
    return sorted(categories)


def run(args):
    assert sys.platform == "linux" and os.geteuid() != 0 and __debug__
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="specguard-g9f2-", dir="/tmp") as scratch:
        root = Path(scratch)
        with (
            socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener,
            socket.socket(socket.AF_INET, socket.SOCK_STREAM) as refused,
        ):
            listener.bind(("127.0.0.1", 0))
            listener.listen(2)
            listener.settimeout(0.15)
            refused.bind(("127.0.0.1", 0))
            port, bad_port = listener.getsockname()[1], refused.getsockname()[1]
            setup = fixtures(root, port)
            (root / "fixture.json").write_text(json.dumps(setup), encoding="ascii")
            before = source_inventory(root / "repo")
            python = str(Path(sys.executable).resolve())
            script = str(Path(__file__).resolve())
            control_command = shlex.join(
                [
                    python,
                    "-I",
                    "-B",
                    script,
                    "--control",
                    str(root),
                    str(port),
                    str(bad_port),
                ]
            )
            record = {
                "platform": os.uname().release,
                "python": sys.version.split()[0],
                "git": git(root, "--version"),
                "fixture": setup,
                "cases": {},
            }
            for mode in ("control", "ac01", "missing", "tree", "blob"):
                prefix = out / mode
                if mode == "control":
                    command = [
                        GIT,
                        "-c",
                        f"alias.observe=!exec {control_command}",
                        "observe",
                    ]
                else:
                    command = [
                        python,
                        "-I",
                        "-B",
                        script,
                        "--child",
                        str(root),
                        mode,
                        str(args.python_packages.resolve()),
                        str(args.node.resolve()),
                    ]
                capture = subprocess.run(
                    [
                        STRACE,
                        "--kill-on-exit",
                        "-ff",
                        "-ttt",
                        "-yy",
                        "-s",
                        "160",
                        "-o",
                        str(prefix),
                        "-e",
                        "trace=%file,%process,%network,%memory,read,write,pread64,pwrite64,readv,writev,sendfile,copy_file_range",
                        "--",
                        *command,
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                    timeout=40,
                    cwd=root,
                    env={**RUNTIME, "HOME": str(root), "TMPDIR": str(root)},
                )
                roots, found, events, exits, digests = inspect_trace(prefix)
                network = [
                    (pid, name, line) for pid, name, line in events if name in _NETWORK
                ]
                opened = [
                    (pid, call, line)
                    for pid, call, line in events
                    if call in {"open", "openat", "openat2", "creat"}
                ]
                read = [
                    (pid, line)
                    for pid, call, line in events
                    if call in {"read", "pread64"}
                ]
                mappings = [line for _, call, line in events if call == "mmap"]
                if mode == "control":
                    assert set(exits.values()) == {"exited with 0"}
                    with listener.accept()[0] as receiver:
                        assert receiver.recv(100) == b"g9f2-loopback-control"
                    assert found - roots, (
                        "Observer failed to join actual Git descendants"
                    )
                    assert any(
                        pid not in roots
                        and "outside-marker.txt>" in line
                        and line.endswith(f"= {len(OUTSIDE)}")
                        for pid, line in read
                    )
                    assert any(
                        pid not in roots and "module-marker.txt>" in line
                        for pid, line in read
                    )
                    assert any(
                        pid not in roots
                        and '"' + str(root / "repo/escape-link") + '"' in line
                        for pid, _, line in opened
                    )
                    assert any(
                        pid not in roots
                        and "control-write.txt>" in line
                        and " = 24" in line
                        for pid, call, line in events
                        if call == "write"
                    )
                    attempts = [
                        line
                        for pid, call, line in network
                        if pid not in roots and call == "connect"
                    ]
                    assert any(
                        f"htons({port})" in line and line.endswith("= 0")
                        for line in attempts
                    )
                    assert any(
                        f"htons({bad_port})" in line and "ECONNREFUSED" in line
                        for line in attempts
                    )
                    assert any(
                        pid not in roots and call == "socket" and "AF_INET" in line
                        for pid, call, line in network
                    )
                    result = {
                        "known_external_reads": True,
                        "known_external_write": True,
                        "connect_success_and_refusal": True,
                        "receiver_messages": 1,
                    }
                else:
                    assert not network, network
                    assert len(roots) == (2 if mode == "ac01" else 4), roots
                    assert list(exits.values()).count("killed by SIGKILL") == (
                        0 if mode == "ac01" else 1
                    ), exits
                    assert not any(
                        any(
                            name in line
                            for name in (
                                "outside-marker.txt",
                                "escape-link",
                                "nested-module",
                                "control-write.txt",
                            )
                        )
                        for _, _, line in opened
                    )
                    assert not any(
                        "/repo/" in line
                        and any(
                            flag in line
                            for flag in ("O_WRONLY", "O_RDWR", "O_CREAT", "O_TRUNC")
                        )
                        for _, _, line in opened
                    )
                    oid = setup["regular"]
                    object_path = f"/.git/objects/{oid[:2]}/{oid[2:]}>"
                    assert any(
                        object_path in line and re.search(r" = [1-9]\d*$", line)
                        for _, line in read
                    ) or any(
                        object_path in line and re.search(r" = 0x[0-9a-f]+$", line)
                        for line in mappings
                    )
                    try:
                        unexpected = listener.accept()
                    except TimeoutError:
                        pass
                    else:
                        unexpected[0].close()
                        raise AssertionError(
                            "Fixture receiver observed an unexpected connection"
                        )
                    result = json.loads(capture.stdout) | {
                        "receiver_messages": 0,
                        "pinned_object_read": True,
                        "successful_open_categories": open_categories(opened, root),
                    }
                assert source_inventory(root / "repo") == before
                record["cases"][mode] = result | {
                    "git_root_pids": sorted(roots),
                    "attributed_pids": sorted(found),
                    "attributed_exit_status": exits,
                    "open_events": len(opened),
                    "read_events": len(read),
                    "mmap_events": len(mappings),
                    "network_events": len(network),
                    "trace_sha256": digests,
                }
            record["adapter_sha256"] = sha(
                (ROOT / "specguard/git_snapshot.py").read_bytes()
            )
            (out / "receipt.json").write_text(
                json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="ascii"
            )
            print(
                json.dumps(
                    {
                        mode: {
                            "open": row["open_events"],
                            "read": row["read_events"],
                            "network": row["network_events"],
                            "pids": row["attributed_pids"],
                        }
                        for mode, row in record["cases"].items()
                    },
                    indent=2,
                )
            )


if __name__ == "__main__":
    match sys.argv[1:]:
        case ["--child", root, mode, packages, node]:
            print(json.dumps(run_product(Path(root), mode, Path(packages), Path(node))))
        case ["--control", root, listen_port, refused_port]:
            control(Path(root), int(listen_port), int(refused_port))
        case _:
            parser = argparse.ArgumentParser(description=__doc__)
            parser.add_argument("--output", required=True, type=Path)
            parser.add_argument("--python-packages", required=True, type=Path)
            parser.add_argument("--node", required=True, type=Path)
            run(parser.parse_args())
