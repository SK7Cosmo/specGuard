"""Read-only, operator-scoped GitHub metadata with an offline default."""

import asyncio
import json
import re
import time
import unicodedata
from collections import Counter
from datetime import UTC, datetime

import httpx

GITHUB_INSIGHTS_PATH = "/api/v1/github-insights"
API = "https://api.github.com"
WEB = "https://github.com"
REPOSITORY = re.compile(
    r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,37}[a-zA-Z0-9])?/[a-zA-Z0-9_.-]{1,100}"
)
SHA = re.compile(r"[0-9a-f]{40}")
UTC_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
PAGE_SIZE = 10
LANGUAGE_COUNT = 20
RESPONSE_LIMIT = 256 * 1024
BATCH_TIMEOUT = 10
FRESH_SECONDS = 60
STALE_SECONDS = 900
RETRY_SECONDS = 5
MAX_SAFE_INTEGER = 2**53 - 1

RUN_STATES = {"completed", "in_progress", "queued", "requested", "waiting", "pending"}
CONCLUSIONS = {
    "action_required",
    "cancelled",
    "failure",
    "neutral",
    "skipped",
    "stale",
    "startup_failure",
    "success",
    "timed_out",
}


def repository_identifier(value):
    if (
        not isinstance(value, str)
        or not REPOSITORY.fullmatch(value)
        or value.rsplit("/", 1)[1] in {".", ".."}
    ):
        raise ValueError("Invalid GitHub repository identifier")
    return value


class MetadataUnavailable(Exception):
    def __init__(self, reason, retry=RETRY_SECONDS):
        self.reason = reason
        self.retry = retry


def _text(value, limit):
    if not isinstance(value, str):
        raise TypeError
    text = "".join(
        " " if char.isspace() else char
        for char in value
        if char.isspace() or unicodedata.category(char) not in {"Cc", "Cf", "Cs"}
    )
    return " ".join(text.split())[:limit].rstrip()


def _integer(value, minimum=0):
    if type(value) is not int or not minimum <= value <= MAX_SAFE_INTEGER:
        raise ValueError
    return value


def _date(value):
    if not UTC_DATE.fullmatch(value):
        raise ValueError
    datetime.fromisoformat(value)
    return value


def _page(value):
    if not isinstance(value, list):
        raise TypeError
    return value[:PAGE_SIZE]


def _repository(value, expected):
    if (
        value["private"] is not False
        or value.get("visibility", "public") != "public"
        or repository_identifier(value["full_name"]).lower() != expected.lower()
    ):
        raise MetadataUnavailable("repository-unavailable")
    return {
        "name": expected,
        "url": f"{WEB}/{expected}",
        "description": _text(
            value["description"] if value["description"] is not None else "", 350
        ),
        "default_branch": _text(value["default_branch"], 160),
        "stars": _integer(value["stargazers_count"]),
        "forks": _integer(value["forks_count"]),
    }


def _commit(row, base):
    sha = row["sha"]
    if not SHA.fullmatch(sha):
        raise ValueError
    committer = row["commit"]["committer"]
    return {
        "sha": sha[:7],
        "date": _date(committer["date"]) if committer is not None else None,
        "url": f"{base}/commit/{sha}",
    }


def _pull(row, base):
    number = _integer(row["number"], 1)
    status = row["state"]
    if status not in {"open", "closed"}:
        raise ValueError
    return {
        "number": number,
        "title": _text(row["title"], 180),
        "status": "draft" if status == "open" and row.get("draft") is True else status,
        "url": f"{base}/pull/{number}",
    }


def _run(row, base):
    number = _integer(row["id"], 1)
    status = row["status"]
    conclusion = row["conclusion"]
    name = row["name"]
    return {
        "id": number,
        "name": _text(name, 120) if name is not None else "",
        "status": status if status in RUN_STATES else "unknown",
        "conclusion": conclusion
        if conclusion is None or conclusion in CONCLUSIONS
        else "unknown",
        "date": _date(row["created_at"]),
        "url": f"{base}/actions/runs/{number}",
    }


def _languages(value):
    names = Counter()
    for name, size in value.items():
        label = _text(name, 60)
        if not label:
            raise ValueError
        names[label] += _integer(size)
    _integer(names.total())
    ranked = sorted(names.items(), key=lambda item: (-item[1], item[0]))
    rows = [{"name": name, "bytes": size} for name, size in ranked[:LANGUAGE_COUNT]]
    if len(ranked) > LANGUAGE_COUNT:
        rows.append(
            {
                "name": "Other languages",
                "bytes": sum(size for _, size in ranked[LANGUAGE_COUNT:]),
            }
        )
    return rows


def _header_integer(value):
    return int(value) if re.fullmatch(r"[0-9]{1,12}", value or "") else 0


async def _get(client, url, query=None, *, empty_commits=False):
    # Ignore cookies set by any previous response in the batch.
    client.cookies.clear()
    async with client.stream("GET", url, params=query) as response:
        status = response.status_code
        if 300 <= status < 400:
            raise MetadataUnavailable("redirect")
        headers = response.headers
        if status == 429 or (
            status == 403
            and (
                headers.get("x-ratelimit-remaining") == "0" or "retry-after" in headers
            )
        ):
            reset = _header_integer(headers.get("x-ratelimit-reset")) - int(time.time())
            retry = max(60, reset, _header_integer(headers.get("retry-after")))
            raise MetadataUnavailable("rate-limited", retry)
        if status == 409 and empty_commits:
            return []
        if status != 200:
            reason = (
                "repository-unavailable"
                if status in {401, 403, 404, 451}
                else "upstream-unavailable"
            )
            raise MetadataUnavailable(reason)
        length = headers.get("content-length")
        if headers.get("content-encoding", "identity").lower() != "identity" or (
            length is not None
            and (
                not re.fullmatch(r"[0-9]{1,10}", length) or int(length) > RESPONSE_LIMIT
            )
        ):
            raise MetadataUnavailable("invalid-response")
        body = bytearray()
        async for chunk in response.aiter_bytes(chunk_size=16 * 1024):
            if len(body) + len(chunk) > RESPONSE_LIMIT:
                raise MetadataUnavailable("invalid-response")
            body.extend(chunk)
        return json.loads(body.decode("utf-8"))


class GitHubInsights:
    """Single-repository cache for a single local service process.

    The operator launcher supplies no transport. Only the controlled harness
    wires one in. Browser inputs never select the repository or transport.
    """

    def __init__(self, repository, *, transport=None, clock=time.monotonic):
        self.repository = repository_identifier(repository)
        self._transport = transport
        self._clock = clock
        self._snapshot = None
        self._fetched_at = None
        self._stored_at = 0
        self._retry_at = 0
        self._failure = None
        self._loading = False

    async def _fetch(self):
        endpoint = f"{API}/repos/{self.repository}"
        page = {"per_page": PAGE_SIZE}
        async with (
            asyncio.timeout(BATCH_TIMEOUT),
            httpx.AsyncClient(
                transport=self._transport,
                trust_env=False,
                follow_redirects=False,
                timeout=3.0,
                headers={
                    "Accept": "application/vnd.github+json",
                    "Accept-Encoding": "identity",
                    "User-Agent": "SpecGuard-GitHub-Insights",
                    "X-GitHub-Api-Version": "2026-03-10",
                },
            ) as client,
        ):
            repository = _repository(await _get(client, endpoint), self.repository)
            link = repository["url"]
            commits = await _get(
                client, f"{endpoint}/commits", page, empty_commits=True
            )
            pulls = await _get(
                client,
                f"{endpoint}/pulls",
                {
                    "state": "all",
                    "sort": "created",
                    "direction": "desc",
                    **page,
                },
            )
            runs = await _get(client, f"{endpoint}/actions/runs", page)
            languages = await _get(client, f"{endpoint}/languages")
            return {
                "repository": repository,
                "commits": [_commit(row, link) for row in _page(commits)],
                "pulls": [_pull(row, link) for row in _page(pulls)],
                "runs": [_run(row, link) for row in _page(runs["workflow_runs"])],
                "languages": _languages(languages),
            }

    def _result(self, state, reason=None):
        return {
            "state": state,
            "reason": reason,
            "repository": self.repository,
            "snapshot": self._snapshot,
            "fetched_at": self._fetched_at,
        }

    def _fallback(self, reason):
        if (
            self._snapshot is not None
            and self._clock() - self._stored_at >= STALE_SECONDS
        ):
            self._snapshot = self._fetched_at = None
        state = (
            "stale"
            if self._snapshot is not None
            else (
                "error" if reason in {"redirect", "invalid-response"} else "unavailable"
            )
        )
        return self._result(state, reason)

    async def read(self, *, refresh=False):
        if self._transport is None:
            return self._fallback("live-disabled")
        now = self._clock()
        fresh = (
            self._snapshot is not None
            and self._failure is None
            and now - self._stored_at < FRESH_SECONDS
        )
        if fresh and not refresh:
            return self._result("ready")
        if self._loading:
            return self._fallback("busy")
        if now < self._retry_at:
            return (
                self._result("ready", "cooldown")
                if fresh
                else self._fallback(self._failure or "cooldown")
            )
        self._loading = True
        retry = RETRY_SECONDS
        try:
            self._snapshot = await self._fetch()
            self._stored_at = self._clock()
            self._fetched_at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
            self._failure = None
        except MetadataUnavailable as error:
            self._failure, retry = error.reason, error.retry
        except (TimeoutError, httpx.TimeoutException):
            self._failure = "timeout"
        except httpx.HTTPError:
            self._failure = "upstream-unavailable"
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
            self._failure = "invalid-response"
        finally:
            self._retry_at = self._clock() + retry
            self._loading = False
        return self._fallback(self._failure) if self._failure else self._result("ready")
