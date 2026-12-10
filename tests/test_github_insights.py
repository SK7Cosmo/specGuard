import asyncio
import json
import unittest
from copy import deepcopy
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from specguard.app import create_app
from specguard.github_insights import GITHUB_INSIGHTS_PATH, GitHubInsights
from specguard.local import LocalAddress
from specguard.session import MAX_SECONDS

REPO = "fixture-org/insights.sample"
BASE = f"/repos/{REPO}"
DATE = "2026-01-15T08:23:00Z"
SHA = "1234567890abcdef" * 2 + "12345678"
OFFSITE = "https://example.invalid/ignored"

PAYLOADS = {
    "": {
        "full_name": REPO,
        "private": False,
        "visibility": "public",
        "description": "Example <strong>text</strong>\u202e\u0000",
        "default_branch": "main",
        "stargazers_count": 12,
        "forks_count": 3,
        "html_url": OFFSITE,
    },
    "/commits": [
        {
            "sha": SHA,
            "commit": {"committer": {"date": DATE}, "message": "excluded"},
            "html_url": OFFSITE,
        },
    ],
    "/pulls": [
        {
            "number": 7,
            "title": "First pull request",
            "state": "open",
            "draft": True,
            "html_url": OFFSITE,
        },
        {"number": 6, "title": "Completed work", "state": "closed", "draft": False},
    ],
    "/actions/runs": {
        "workflow_runs": [
            {
                "id": 9,
                "name": "CI",
                "status": "completed",
                "conclusion": "success",
                "created_at": DATE,
            },
            {
                "id": 8,
                "name": "CI",
                "status": "in_progress",
                "conclusion": None,
                "created_at": DATE,
            },
        ],
    },
    "/languages": {"Python": 800, "TypeScript": 200},
}


class MockGitHub:
    def __init__(self):
        self.requests = []
        self.payloads = deepcopy(PAYLOADS)
        self.responses = {}
        self.time = 0

    def handle(self, request):
        self.requests.append(request)
        path = request.url.path.removeprefix(BASE)
        if path in self.responses:
            response = self.responses[path]
            if isinstance(response, Exception):
                raise response
            return response
        return httpx.Response(
            200,
            content=json.dumps(self.payloads[path]).encode(),
            headers={"Set-Cookie": "ignored=marker"},
        )

    def service(self, handler=None):
        return GitHubInsights(
            REPO,
            transport=httpx.MockTransport(handler or self.handle),
            clock=lambda: self.time,
        )


class GitHubMetadataTests(unittest.IsolatedAsyncioTestCase):
    async def test_public_snapshot_projects_only_safe_fields_and_builds_links(self):
        fixture = MockGitHub()
        result = await fixture.service().read()
        self.assertEqual(result["state"], "ready")
        data = result["snapshot"]
        self.assertEqual(
            data["repository"],
            {
                "name": REPO,
                "description": "Example <strong>text</strong>",
                "default_branch": "main",
                "stars": 12,
                "forks": 3,
                "url": f"https://github.com/{REPO}",
            },
        )
        self.assertEqual(
            data["commits"],
            [
                {
                    "sha": SHA[:7],
                    "date": DATE,
                    "url": f"https://github.com/{REPO}/commit/{SHA}",
                },
            ],
        )
        self.assertEqual([row["status"] for row in data["pulls"]], ["draft", "closed"])
        self.assertEqual(data["pulls"][0]["url"], f"https://github.com/{REPO}/pull/7")
        self.assertEqual([row["conclusion"] for row in data["runs"]], ["success", None])
        self.assertEqual(
            data["runs"][0]["url"], f"https://github.com/{REPO}/actions/runs/9"
        )
        self.assertEqual(
            data["languages"],
            [{"name": "Python", "bytes": 800}, {"name": "TypeScript", "bytes": 200}],
        )
        self.assertNotIn(OFFSITE, repr(result))
        self.assertNotIn("excluded", repr(result))

    def test_rejects_invalid_repository_identifiers(self):
        for value in (
            None,
            "a",
            "a/..",
            "a/.",
            "-a/b",
            "a-/b",
            "a//b",
            "a/b/c",
            "a/b?x=1",
            "a/b#x",
            "a/b\n",
            "a/%2e%2e",
            "a/a\\b",
            "https://example.invalid/repo",
            f"{'a' * 40}/b",
            "a/" + "b" * 101,
        ):
            with (
                self.subTest(value=value),
                self.assertRaisesRegex(
                    ValueError, "^Invalid GitHub repository identifier$"
                ),
            ):
                GitHubInsights(value)

    async def test_only_five_fixed_credential_free_gets(self):
        fixture = MockGitHub()
        with patch.dict(
            "os.environ",
            {"HTTPS_PROXY": OFFSITE, "GITHUB_TOKEN": "synthetic-credential"},
        ):
            await fixture.service().read()
        self.assertEqual(
            [str(request.url) for request in fixture.requests],
            [
                f"https://api.github.com{BASE}{suffix}"
                for suffix in (
                    "",
                    "/commits?per_page=10",
                    "/pulls?state=all&sort=created&direction=desc&per_page=10",
                    "/actions/runs?per_page=10",
                    "/languages",
                )
            ],
        )
        for request in fixture.requests:
            self.assertEqual(request.method, "GET")
            self.assertEqual(request.content, b"")
            self.assertTrue(
                {
                    "authorization",
                    "proxy-authorization",
                    "cookie",
                    "referer",
                }.isdisjoint(request.headers)
            )
            self.assertNotIn("synthetic-credential", repr(request.headers))

    async def test_redirects_including_same_host_are_rejected(self):
        for destination in (
            OFFSITE,
            f"https://api.github.com{BASE}/commits",
            f"{BASE}/commits",
        ):
            with self.subTest(destination=destination):
                fixture = MockGitHub()
                fixture.responses[""] = httpx.Response(
                    302, headers={"Location": destination}
                )
                result = await fixture.service().read()
                self.assertEqual(result["reason"], "redirect")
                self.assertIsNone(result["snapshot"])
                self.assertEqual(len(fixture.requests), 1)

    async def test_missing_private_and_mismatched_public_repos_stop_before_lists(self):
        for change in (
            {"private": True},
            {"visibility": "internal"},
            {"full_name": "different/repository"},
        ):
            fixture = MockGitHub()
            fixture.payloads[""].update(change)
            self.assertEqual((await fixture.service().read())["state"], "unavailable")
            self.assertEqual(len(fixture.requests), 1)
        fixture = MockGitHub()
        fixture.responses[""] = httpx.Response(404, text="upstream diagnostic marker")
        self.assertEqual(
            (await fixture.service().read())["reason"], "repository-unavailable"
        )

    async def test_empty_repository_and_empty_lists(self):
        fixture = MockGitHub()
        fixture.responses["/commits"] = httpx.Response(409)
        fixture.payloads.update(
            {"/pulls": [], "/actions/runs": {"workflow_runs": []}, "/languages": {}}
        )
        result = await fixture.service().read()
        self.assertEqual(result["state"], "ready")
        self.assertTrue(
            all(
                result["snapshot"][key] == []
                for key in ("commits", "pulls", "runs", "languages")
            )
        )

    async def test_rate_limit_backoff_and_unavailable_status(self):
        for status, headers in [
            (429, {"Retry-After": "120"}),
            (403, {"X-RateLimit-Remaining": "0"}),
        ]:
            fixture = MockGitHub()
            fixture.responses[""] = httpx.Response(
                status, headers=headers, text="upstream diagnostic marker"
            )
            service = fixture.service()
            self.assertEqual((await service.read())["reason"], "rate-limited")
            fixture.time = 59
            self.assertEqual(
                (await service.read(refresh=True))["reason"], "rate-limited"
            )
            if status == 429:
                fixture.time = 119
                await service.read(refresh=True)
            self.assertEqual(len(fixture.requests), 1)
            fixture.time = 121
            fixture.responses.clear()
            self.assertEqual((await service.read(refresh=True))["state"], "ready")
        fixture = MockGitHub()
        fixture.responses[""] = httpx.Response(503, text="upstream diagnostic marker")
        result = await fixture.service().read()
        self.assertEqual(
            (result["state"], result["reason"]), ("unavailable", "upstream-unavailable")
        )
        self.assertNotIn("upstream diagnostic marker", repr(result))

    async def test_timeout_connection_and_invalid_responses_are_sanitized(self):
        responses = (
            (httpx.ReadTimeout("offline marker"), "timeout"),
            (httpx.ConnectError("offline marker"), "upstream-unavailable"),
            (
                httpx.Response(200, content=b"bad JSON offline marker"),
                "invalid-response",
            ),
            (
                httpx.Response(
                    200, content=b'{"bad":' + b"[" * 1500 + b"]" * 1500 + b"}"
                ),
                "invalid-response",
            ),
            (
                httpx.Response(
                    200,
                    content=b" " * (256 * 1024 + 1),
                    headers={"Content-Length": "1"},
                ),
                "invalid-response",
            ),
            (
                httpx.Response(200, content=b"", headers={"Content-Encoding": "gzip"}),
                "invalid-response",
            ),
            (httpx.Response(200, json=[]), "invalid-response"),
        )
        for response, expected in responses:
            with self.subTest(expected=expected):
                fixture = MockGitHub()
                fixture.responses[""] = response
                result = await fixture.service().read()
                self.assertEqual(result["reason"], expected)
                self.assertIsNone(result["snapshot"])
                self.assertNotIn("offline marker", repr(result))

        async def stalled(request):
            await asyncio.sleep(3600)

        with patch("specguard.github_insights.BATCH_TIMEOUT", 0.01):
            self.assertEqual(
                (await fixture.service(stalled).read())["reason"], "timeout"
            )

    async def test_output_limits_and_atomic_malformed_batch(self):
        fixture = MockGitHub()
        fixture.payloads[""]["description"] = "a" * 1000 + "\ud800"
        fixture.payloads["/languages"] = {f"L{i}": i for i in range(100)}
        result = await fixture.service().read()
        self.assertEqual(len(result["snapshot"]["repository"]["description"]), 350)
        self.assertEqual(len(result["snapshot"]["languages"]), 21)
        self.assertEqual(
            sum(row["bytes"] for row in result["snapshot"]["languages"]),
            sum(range(100)),
        )
        fixture.payloads["/commits"][0]["sha"] = "invalid SHA"
        result = await fixture.service().read()
        self.assertEqual(
            (result["reason"], result["snapshot"]), ("invalid-response", None)
        )

    async def test_bounded_cache_manual_refresh_and_offline_stale_expiry(self):
        fixture = MockGitHub()
        service = fixture.service()
        first = await service.read()
        fixture.payloads[""]["stargazers_count"] = 13
        self.assertEqual(await service.read(), first)
        self.assertEqual(len(fixture.requests), 5)
        fixture.time = 5
        fresh = await service.read(refresh=True)
        self.assertEqual(fresh["snapshot"]["repository"]["stars"], 13)
        self.assertEqual((await service.read(refresh=True))["reason"], "cooldown")
        self.assertEqual(len(fixture.requests), 10)
        fixture.time = 66
        fixture.responses["/languages"] = httpx.ConnectError("offline marker")
        stale = await service.read()
        self.assertEqual(
            (stale["state"], stale["reason"]), ("stale", "upstream-unavailable")
        )
        self.assertEqual(stale["snapshot"], fresh["snapshot"])
        self.assertEqual(stale["fetched_at"], fresh["fetched_at"])
        self.assertEqual(len(fixture.requests), 15)
        fixture.time = 906
        expired = await service.read()
        self.assertEqual((expired["state"], expired["snapshot"]), ("unavailable", None))
        fixture.responses.clear()
        fixture.time += 5
        self.assertEqual((await service.read(refresh=True))["state"], "ready")
        self.assertEqual((await GitHubInsights(REPO).read())["reason"], "live-disabled")

    async def test_one_in_flight_batch(self):
        fixture = MockGitHub()
        started = asyncio.Event()
        finish = asyncio.Event()

        async def hold(request):
            started.set()
            await finish.wait()
            return fixture.handle(request)

        service = fixture.service(hold)
        first = asyncio.create_task(service.read())
        await started.wait()
        try:
            self.assertEqual((await service.read(refresh=True))["reason"], "busy")
            self.assertEqual(len(fixture.requests), 0)
        finally:
            finish.set()
            self.assertEqual((await first)["state"], "ready")
        self.assertEqual(len(fixture.requests), 5)


class GitHubInsightsAuthorityTests(unittest.TestCase):
    def test_local_authority_and_refresh_are_checked_before_transport(self):
        fixture = MockGitHub()
        address = LocalAddress(8765)
        codes = []
        app = create_app(address, codes.append, github_insights=fixture.service())
        with TestClient(
            app, base_url=address.origin, client=("127.0.0.1", 10000)
        ) as client:
            path = GITHUB_INSIGHTS_PATH
            origin = {"Origin": address.origin}
            self.assertEqual(client.get(path).status_code, 403)
            self.assertEqual(client.post(path, headers=origin).status_code, 403)
            self.assertEqual(
                client.post(
                    "/api/v1/session",
                    headers={
                        **origin,
                        "X-SpecGuard-Bootstrap": codes[0],
                    },
                ).status_code,
                204,
            )
            for response in (
                client.get(path, params={"repo": REPO}),
                client.get(path, headers={"Host": "example.invalid"}),
                client.get(path, headers={"Origin": OFFSITE}),
                client.post(path),
                client.post(path, headers=origin, content=b"{}"),
                client.delete(path, headers=origin),
            ):
                self.assertEqual(response.status_code, 403)
            self.assertEqual(fixture.requests, [])
            result = client.get(path)
            self.assertEqual(result.json()["state"], "ready")
            self.assertEqual(result.headers["Cache-Control"], "no-store")
            fixture.time = 5
            self.assertEqual(client.post(path, headers=origin).json()["state"], "ready")
            self.assertEqual(len(fixture.requests), 10)
            self.assertEqual(
                client.delete("/api/v1/session", headers=origin).status_code, 204
            )
            self.assertEqual(client.get(path).status_code, 403)
            self.assertEqual(len(fixture.requests), 10)

    def test_route_is_disabled_in_session_only_profile(self):
        address = LocalAddress(8765)
        codes = []
        with TestClient(
            create_app(address, codes.append),
            base_url=address.origin,
            client=("127.0.0.1", 10000),
        ) as client:
            self.assertEqual(
                client.post(
                    "/api/v1/session",
                    headers={
                        "Origin": address.origin,
                        "X-SpecGuard-Bootstrap": codes[0],
                    },
                ).status_code,
                204,
            )
            self.assertEqual(client.get(GITHUB_INSIGHTS_PATH).status_code, 403)

    def test_session_is_rechecked_before_disclosing_in_flight_metadata(self):
        fixture = MockGitHub()
        address = LocalAddress(8765)
        codes = []

        def expire(request):
            if request.url.path.endswith("/languages"):
                fixture.time = MAX_SECONDS + 1
            return fixture.handle(request)

        app = create_app(
            address,
            codes.append,
            clock=lambda: fixture.time,
            github_insights=fixture.service(expire),
        )
        with TestClient(
            app, base_url=address.origin, client=("127.0.0.1", 10000)
        ) as client:
            self.assertEqual(
                client.post(
                    "/api/v1/session",
                    headers={
                        "Origin": address.origin,
                        "X-SpecGuard-Bootstrap": codes[0],
                    },
                ).status_code,
                204,
            )
            response = client.get(GITHUB_INSIGHTS_PATH)
            self.assertEqual(
                (response.status_code, response.json()),
                (403, {"error": "access_denied"}),
            )
            self.assertEqual(len(fixture.requests), 5)
