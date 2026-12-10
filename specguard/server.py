"""One loopback socket, one lifespan, and a fixed diagnostic boundary."""

import logging
import socket
import time
from collections.abc import Callable

import uvicorn

from .app import create_app
from .local import LOOPBACK, LocalAddress

_INGRESS_LOGGERS = ("uvicorn", "uvicorn.error", "uvicorn.asgi")
_DISCARD_INGRESS = logging.NullHandler()


def bind_listener(port: int) -> socket.socket:
    if type(port) is not int or not 0 <= port <= 65535:
        raise ValueError("Invalid local listener port")
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        listener.bind((LOOPBACK, port))
        return listener
    except BaseException:
        listener.close()
        raise


def make_server(
    listener: socket.socket,
    issue_code: Callable[[str], None],
    *,
    clock: Callable[[], float] = time.monotonic,
    workflow=None,
    github_insights=None,
) -> uvicorn.Server:
    host, port = listener.getsockname()
    if host != LOOPBACK:
        raise ValueError("A loopback listener is required")
    app = create_app(
        LocalAddress(port),
        issue_code,
        clock=clock,
        workflow=workflow,
        github_insights=github_insights,
    )
    # Ingress diagnostics can contain request bytes. Configure only the
    # Uvicorn loggers used by this loopback server. dictConfig also closes
    # registered handlers elsewhere in the process, so bypass it.
    for name in _INGRESS_LOGGERS:
        logger = logging.getLogger(name)
        logger.propagate = False
        logger.handlers = [_DISCARD_INGRESS]
    # Uvicorn removes access handlers to skip access logging in h11. Disable
    # this logger as well so a warning cannot reach logging.lastResort.
    logging.getLogger("uvicorn.access").disabled = True
    return uvicorn.Server(
        uvicorn.Config(
            app,
            host=host,
            port=port,
            http="h11",
            ws="none",
            proxy_headers=False,
            server_header=False,
            access_log=False,
            log_config=None,
            lifespan="on",
        )
    )
