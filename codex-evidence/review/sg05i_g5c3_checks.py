"""Socket-free independent checks for repeated Uvicorn construction and config load."""

import io
import logging
import sys
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from specguard.server import make_server


class StartupDiagnostics(unittest.TestCase):
    def test_repeated_load_preserves_handlers_and_blocks_last_resort(self):
        safe = io.StringIO()
        fallback = io.StringIO()
        library = ("httpx", "httpcore", "httpcore.connection", "httpcore.http11")
        ingress = ("uvicorn", "uvicorn.access", "uvicorn.error", "uvicorn.asgi")
        loggers = {name: logging.getLogger(name) for name in (*library, *ingress, "")}
        safe_handler = logging.StreamHandler(safe)
        fallback_handler = logging.StreamHandler(fallback)
        self.addCleanup(safe_handler.close)
        self.addCleanup(fallback_handler.close)
        for logger in loggers.values():
            for name in ("handlers", "level", "disabled", "propagate"):
                self.addCleanup(setattr, logger, name, getattr(logger, name))
            logger.handlers = [safe_handler]
            logger.setLevel(logging.DEBUG)
            logger.disabled = logger.propagate = False
        expected = {name: tuple(loggers[name].handlers) for name in (*library, "")}
        stderr = io.StringIO()
        with (
            redirect_stderr(stderr),
            patch.object(logging, "lastResort", fallback_handler),
        ):
            for cycle in range(4):
                server = make_server(
                    SimpleNamespace(getsockname=lambda: ("127.0.0.1", 8765)),
                    lambda _: None,
                )
                server.config.load()
                self.assertIsNone(server.config.log_config)
                self.assertFalse(server.config.access_log)
                for name, handlers in expected.items():
                    logger = loggers[name]
                    self.assertEqual(tuple(logger.handlers), handlers)
                    self.assertEqual(logger.level, logging.DEBUG)
                    self.assertFalse(logger.disabled or logger.propagate)
                    logger.debug("safe lifecycle record %s/%d", name, cycle)
                for name in ingress:
                    loggers[name].warning("synthetic ingress %s/%d", name, cycle)
        self.assertFalse(safe_handler._closed)
        self.assertEqual(safe.getvalue().count("safe lifecycle record"), 20)
        self.assertNotIn("synthetic ingress", safe.getvalue())
        self.assertEqual(fallback.getvalue(), "")
        self.assertEqual(stderr.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
