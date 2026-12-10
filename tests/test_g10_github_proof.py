"""Check that the proof harness can exercise the local route without widening egress."""

import runpy
import unittest
from pathlib import Path
from types import SimpleNamespace

import httpx
from test_github_insights import BASE, MockGitHub

ROOT = Path(__file__).resolve().parents[1]
proof = SimpleNamespace(
    **runpy.run_path(str(ROOT / "codex-evidence/implement/sg05i_g10_github_proof.py"))
)


class GitHubProofTests(unittest.TestCase):
    def run_fixture(self, fixture):
        fixture.payloads[""]["full_name"] = proof.REPOSITORY

        def respond(request):
            request.url = request.url.copy_with(
                path=request.url.path.replace(f"/repos/{proof.REPOSITORY}", BASE)
            )
            return fixture.handle(request)

        def wait(seconds):
            fixture.time += seconds

        return proof.run_proof(
            lambda: httpx.MockTransport(respond),
            cache_clock=lambda: fixture.time,
            wait=wait,
        )

    def test_two_batches_with_protected_refresh_and_no_request_on_cache_hit(self):
        fixture = MockGitHub()
        evidence = self.run_fixture(fixture)
        self.assertEqual(evidence["preflight_transport_calls"], 0)
        self.assertEqual(evidence["originless_refresh"], 403)
        self.assertEqual(evidence["foreign_origin_refresh"], 403)
        self.assertEqual(evidence["initial"]["state"], "ready")
        self.assertEqual(evidence["manual_refresh"]["state"], "ready")
        self.assertEqual(
            evidence["cache"], {"same_snapshot": True, "transport_calls": 5}
        )
        self.assertEqual(evidence["ended_session_read"], 403)
        self.assertEqual(evidence["scope_denials"], 0)
        self.assertEqual(len(fixture.requests), 10)

    def test_rate_limit_stops_without_refresh_or_retry(self):
        fixture = MockGitHub()
        fixture.responses[""] = httpx.Response(429)
        evidence = self.run_fixture(fixture)
        self.assertEqual(evidence["initial"]["reason"], "rate-limited")
        self.assertNotIn("manual_refresh", evidence)
        self.assertEqual(len(fixture.requests), 1)


class GitHubProofTransportTests(unittest.IsolatedAsyncioTestCase):
    async def test_disarmed_transport_and_changed_envelopes_never_reach_inner(self):
        calls = []

        def respond(request):
            calls.append(request)
            return httpx.Response(200)

        transport = proof.ProofTransport(lambda: httpx.MockTransport(respond))
        destination = proof.DESTINATIONS[0]
        headers = proof.HEADERS
        allowed = httpx.Request("GET", destination, headers=headers)
        async with transport:
            with self.assertRaises(httpx.RequestError):
                await transport.handle_async_request(allowed)
            transport.batch_limit = 1
            for request in (
                httpx.Request("POST", destination, headers=headers),
                httpx.Request("GET", "https://api.github.com/zen", headers=headers),
                httpx.Request("GET", destination + "?private=x", headers=headers),
                httpx.Request(
                    "GET", destination, headers={**headers, "Authorization": "fixture"}
                ),
                httpx.Request("GET", destination, headers=headers, content=b"x"),
            ):
                with self.assertRaises(httpx.RequestError):
                    await transport.handle_async_request(request)
            self.assertEqual(calls, [])
            await transport.handle_async_request(allowed)
            self.assertEqual(len(calls), 1)
            for destination in proof.DESTINATIONS[1:]:
                await transport.handle_async_request(
                    httpx.Request("GET", destination, headers=headers)
                )
            with self.assertRaises(httpx.RequestError):
                await transport.handle_async_request(allowed)
            self.assertEqual(len(calls), 5)
