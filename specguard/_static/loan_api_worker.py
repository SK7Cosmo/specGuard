"""Fixed worker for the reviewed Windows Loan API suite."""

import importlib.metadata
import re
import socket
import sys
import threading
import tomllib
from pathlib import Path


def main():
    # The parent releases this gate only after applying the Windows Job limits.
    if sys.stdin.buffer.read(1) != b"1":
        return 70
    if sys.version_info[:3] != (3, 12, 7):
        print("The Loan API worker requires CPython 3.12.7.")
        return 70
    dependencies = sys.argv[1]
    lock = tomllib.loads(Path("uv.lock").read_text(encoding="utf-8"))
    expected = {
        package["name"]: package["version"]
        for package in lock["package"]
        if "registry" in package["source"]
    }
    installed = {
        re.sub(
            r"[-_.]+", "-", distribution.metadata["Name"]
        ).lower(): distribution.version
        for distribution in importlib.metadata.distributions(path=[dependencies])
    }
    if installed != expected:
        print("The provisioned Loan API dependency versions do not match uv.lock.")
        return 70

    # Windows asyncio may use a private TCP socketpair for its wakeup pipe.
    # Permit only the reviewed stdlib socketpair's numeric loopback operations.
    socketpair = socket.socketpair
    local = threading.local()

    def private_pair(*args, **kwargs):
        local.pair = True
        try:
            return socketpair(*args, **kwargs)
        finally:
            local.pair = False

    def network_guard(event, args):
        if event in ("socket.bind", "socket.connect"):
            address = args[1]
            if (
                getattr(local, "pair", False)
                and isinstance(address, tuple)
                and address[0] in ("127.0.0.1", "::1")
                and (event != "socket.bind" or address[1] == 0)
            ):
                return
        if event in (
            "socket.bind",
            "socket.connect",
            "socket.sendto",
            "socket.sendmsg",
            "socket.getaddrinfo",
            "socket.gethostbyname",
            "socket.gethostbyaddr",
            "socket.getnameinfo",
        ):
            raise PermissionError("Network access is disabled in the Loan API worker.")

    socket.socketpair = private_pair
    sys.addaudithook(network_guard)
    # -I -S excludes startup hooks and user site packages. Add the pinned
    # workspace before the approved dependencies so the sample resolves there.
    sys.path.extend((str(Path.cwd()), dependencies))
    import pytest

    return pytest.main(
        [
            "-q",
            "--tb=short",
            "--disable-warnings",
            "-p",
            "no:cacheprovider",
            "--junitxml=loan-api-junit.xml",
        ]
    )


if __name__ == "__main__":
    raise SystemExit(main())
