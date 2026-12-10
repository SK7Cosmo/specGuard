"""Run the approved two-batch GitHub proof through the protected local route."""

import argparse
import json
import sys
import time
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT)]

from specguard.app import create_app
from specguard.github_insights import GITHUB_INSIGHTS_PATH, GitHubInsights
from specguard.local import LocalAddress

REPOSITORY = "SK7Cosmo/SpecGuard"
BASE = f"https://api.github.com/repos/{REPOSITORY}"
DESTINATIONS = (
    BASE,
    f"{BASE}/commits?per_page=10",
    f"{BASE}/pulls?state=all&sort=created&direction=desc&per_page=10",
    f"{BASE}/actions/runs?per_page=10",
    f"{BASE}/languages",
)
HEADERS = {
    "host": "api.github.com",
    "accept": "application/vnd.github+json",
    "accept-encoding": "identity",
    "connection": "keep-alive",
    "user-agent": "SpecGuard-GitHub-Insights",
    "x-github-api-version": "2026-03-10",
}
RESOURCES = ("repository", "commits", "pulls", "runs", "languages")


def direct_transport():
    return httpx.AsyncHTTPTransport(verify=True, trust_env=False, retries=0)


class ProofTransport(httpx.AsyncBaseTransport):
    def __init__(self, transport_factory):
        self.transport_factory = transport_factory
        self.attempts = []
        self.denials = 0
        self.batch_limit = 0

    async def __aenter__(self):
        self.inner = self.transport_factory()
        await self.inner.__aenter__()
        return self

    async def __aexit__(self, *exc):
        await self.inner.__aexit__(*exc)

    async def handle_async_request(self, request):
        index = len(self.attempts)
        step = index % len(DESTINATIONS)
        if (
            index >= min(self.batch_limit, 2) * len(DESTINATIONS)
            or request.method != "GET"
            or str(request.url) != DESTINATIONS[step]
            or sorted(request.headers.multi_items()) != sorted(HEADERS.items())
            or request.content != b""
        ):
            self.denials += 1
            raise httpx.RequestError("outside GitHub proof scope")
        record = {"batch": 1 + index // len(DESTINATIONS), "resource": RESOURCES[step]}
        self.attempts.append(record)
        start = time.monotonic()
        try:
            response = await self.inner.handle_async_request(request)
            record["status"] = response.status_code
            return response
        finally:
            record["headers_elapsed_ms"] = round((time.monotonic() - start) * 1000)


def summarize(response):
    result = {"http_status": response.status_code}
    if response.status_code == 200:
        body = response.json()
        result.update(state=body["state"], reason=body["reason"])
        if snapshot := body["snapshot"]:
            result["configured_repository_matched"] = (
                snapshot["repository"]["name"] == REPOSITORY
            )
            result["projected_counts"] = {
                key: len(snapshot[key]) for key in RESOURCES[1:]
            }
            result["reported_language_bytes"] = sum(
                item["bytes"] for item in snapshot["languages"]
            )
    return result


def run_proof(transport_factory, *, cache_clock=time.monotonic, wait=time.sleep):
    transport = ProofTransport(transport_factory)
    service = GitHubInsights(REPOSITORY, transport=transport, clock=cache_clock)
    address = LocalAddress(8765)
    origin = {"Origin": address.origin}
    codes = []
    path = GITHUB_INSIGHTS_PATH
    evidence = {"transport_calls": transport.attempts}
    app = create_app(address, codes.append, github_insights=service)
    with TestClient(
        app, base_url=address.origin, client=("127.0.0.1", 10000)
    ) as client:
        evidence["unauthenticated_read"] = client.get(path).status_code
        evidence["bootstrap"] = client.post(
            "/api/v1/session",
            headers={**origin, "X-SpecGuard-Bootstrap": codes[0]},
        ).status_code
        evidence["originless_refresh"] = client.post(path).status_code
        evidence["foreign_origin_refresh"] = client.post(
            path, headers={"Origin": "https://invalid.example"}
        ).status_code
        evidence["preflight_transport_calls"] = len(transport.attempts)
        if (
            evidence["unauthenticated_read"] == 403
            and evidence["bootstrap"] == 204
            and evidence["originless_refresh"] == 403
            and evidence["foreign_origin_refresh"] == 403
            and not transport.attempts
            and not transport.denials
        ):
            transport.batch_limit = 1
            first = client.get(path)
            evidence["initial"] = summarize(first)
            if evidence["initial"].get("state") == "ready":
                cached = client.get(path)
                evidence["cache"] = {
                    "same_snapshot": cached.json() == first.json(),
                    "transport_calls": len(transport.attempts),
                }
                if (
                    evidence["cache"]
                    == {
                        "same_snapshot": True,
                        "transport_calls": len(DESTINATIONS),
                    }
                    and not transport.denials
                ):
                    wait(5.1)
                    transport.batch_limit = 2
                    evidence["manual_refresh"] = summarize(
                        client.post(path, headers=origin)
                    )
        transport.batch_limit = 0
        evidence["end_session"] = client.delete(
            "/api/v1/session", headers=origin
        ).status_code
        evidence["ended_session_read"] = client.get(path).status_code
    evidence["scope_denials"] = transport.denials
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authorized-live-proof", action="store_true")
    if not parser.parse_args().authorized_live_proof:
        parser.error(
            "This execution requires separate authorization for GitHub egress."
        )
    evidence = run_proof(direct_transport)
    print(json.dumps(evidence, indent=2))
    return int(
        evidence.get("manual_refresh", {}).get("state") != "ready"
        or len(evidence["transport_calls"]) != 10
        or evidence.get("cache") != {"same_snapshot": True, "transport_calls": 5}
        or evidence["end_session"] != 204
        or evidence["ended_session_read"] != 403
        or evidence["scope_denials"] != 0
    )


if __name__ == "__main__":
    raise SystemExit(main())
