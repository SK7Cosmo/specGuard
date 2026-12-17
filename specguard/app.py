"""FastAPI shell for the operator's controlled local session check."""

import asyncio
import re
import time
from collections.abc import Callable
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from starlette.datastructures import Headers, MutableHeaders
from starlette.requests import ClientDisconnect
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.staticfiles import StaticFiles
from starlette.types import ASGIApp, Receive, Scope, Send

from .github_insights import GITHUB_INSIGHTS_PATH
from .local import LOOPBACK, LocalAddress
from .local_report_recovery import include_recovery, perform_report
from .local_workflow import (
    AI_DISPATCH,
    BODY_LIMITS,
    NATIVE_OPERATIONS,
    NATIVE_START,
    WORKFLOW_PATH,
    WRITES,
    WorkflowFailure,
)
from .session import MAX_SECONDS, Session

SESSION_PATH = "/api/v1/session"
ANALYTICS_PAGE = "/development-analytics.html"
ANALYTICS_ASSET = "/analytics/model-metrics.json"
EXPORT = Path(__file__).resolve().parents[1] / "frontend" / "out"
SAFE_HEADERS = {
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; "
    "connect-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'",
}


def denied() -> Response:
    return JSONResponse({"error": "access_denied"}, status_code=403)


def cookie_proof(headers: Headers, name: str) -> bytes:
    cookies = headers.getlist("cookie")
    if len(cookies) != 1:
        return b""
    values = []
    for pair in cookies[0].split(";"):
        key, sep, value = pair.strip().partition("=")
        if key == name and sep:
            values.append(value)
    return values[0].encode("latin-1") if len(values) == 1 else b""


class LocalBoundary:
    def __init__(
        self,
        app: ASGIApp,
        address: LocalAddress,
        workflow: bool = False,
        github_insights: bool = False,
    ):
        self.app = app
        self.address = address
        self.workflow = workflow
        self.github_insights = github_insights

    def permits(self, scope: Scope) -> bool:
        method, path = scope["method"], scope["path"]
        headers = Headers(scope=scope)
        origin = headers.getlist("origin")
        peer = scope.get("client")
        if (
            not peer
            or peer[0] != LOOPBACK
            or scope.get("scheme") != "http"
            or tuple(scope.get("server") or ()) != (LOOPBACK, self.address.port)
            or headers.getlist("host") != [self.address.authority]
        ):
            return False
        if origin != [self.address.origin] and (
            origin or method not in ("GET", "HEAD")
        ):
            return False
        if self.workflow:
            if path == WORKFLOW_PATH and method == "GET":
                return (
                    not scope["query_string"]
                    and headers.getlist("content-length") in ([], ["0"])
                    and "transfer-encoding" not in headers
                )
            operation = path.removeprefix(WORKFLOW_PATH + "/")
            if path == WORKFLOW_PATH + "/" + operation and operation in BODY_LIMITS:
                return (
                    method == "POST"
                    and not scope["query_string"]
                    and "transfer-encoding" not in headers
                )
        if "transfer-encoding" in headers or headers.getlist("content-length") not in (
            [],
            ["0"],
        ):
            return False
        if path == SESSION_PATH:
            return method in ("GET", "POST", "DELETE") and not scope["query_string"]
        if self.github_insights and path == GITHUB_INSIGHTS_PATH:
            return method in ("GET", "POST") and not scope["query_string"]
        if path in (ANALYTICS_PAGE, ANALYTICS_ASSET):
            return method in ("GET", "HEAD") and not scope["query_string"]
        return method in ("GET", "HEAD") and (
            path == "/" or path.startswith("/_next/static/")
        )

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_safe(message):
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message).update(SAFE_HEADERS)
            await send(message)

        if not self.permits(scope):
            await denied()(scope, receive, send_safe)
            return
        await self.app(scope, receive, send_safe)


def create_app(
    address: LocalAddress,
    issue_code: Callable[[str], None],
    *,
    clock: Callable[[], float] = time.monotonic,
    workflow=None,
    github_insights=None,
) -> FastAPI:
    session = Session(clock)
    cookie_name = f"sg_session_{address.port}"

    @asynccontextmanager
    async def lifespan(app):
        try:
            if workflow is not None:
                workflow.ai.clear()
                workflow.ai.clock = clock
            issue_code(session.begin())
            yield
        finally:
            session.clear()
            if workflow is not None:
                workflow.ai.clear()
                await workflow.finish_native()

    app = FastAPI(
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        redirect_slashes=False,
    )
    app.add_middleware(
        LocalBoundary,
        address=address,
        workflow=workflow is not None,
        github_insights=github_insights is not None,
    )

    @app.post(SESSION_PATH)
    async def bootstrap(request: Request):
        codes = request.headers.getlist("x-specguard-bootstrap")
        token = (
            session.exchange(codes[0].encode("latin-1")) if len(codes) == 1 else None
        )
        if token is None:
            return denied()
        response = Response(status_code=204)
        response.set_cookie(
            cookie_name, token, httponly=True, samesite="strict", path="/"
        )
        return response

    @app.get(SESSION_PATH)
    async def status(request: Request):
        if not session.authorize(cookie_proof(request.headers, cookie_name)):
            return denied()
        return {"session": "active"}

    @app.delete(SESSION_PATH)
    async def revoke(request: Request):
        if not session.authorize(cookie_proof(request.headers, cookie_name)):
            return denied()
        session.clear()
        if workflow is not None:
            workflow.ai.clear()
        response = Response(status_code=204)
        response.delete_cookie(cookie_name, httponly=True, samesite="strict", path="/")
        return response

    if github_insights is not None:

        @app.api_route(GITHUB_INSIGHTS_PATH, methods=["GET", "POST"])
        async def github_metadata(request: Request):
            proof = cookie_proof(request.headers, cookie_name)
            if not session.authorize(proof):
                return denied()
            result = await github_insights.read(refresh=request.method == "POST")
            if not session.authorize(proof):
                return denied()
            return JSONResponse(result)

    if workflow is not None:
        receiving = asyncio.Lock()

        @app.get(WORKFLOW_PATH)
        async def workflow_status(request: Request):
            if not session.authorize(cookie_proof(request.headers, cookie_name)):
                return denied()
            return {"available": True}

        @app.post(WORKFLOW_PATH + "/{operation}")
        async def workflow_operation(request: Request, operation: str):
            proof = cookie_proof(request.headers, cookie_name)

            def authorized():
                return session.authorize(proof)

            principal = session.authenticated_principal(proof)
            if principal is None:
                return denied()
            lengths = request.headers.getlist("content-length")
            formats = request.headers.getlist("content-type")
            keys = request.headers.getlist("idempotency-key")
            recovery = request.headers.getlist("x-specguard-report-recovery")
            if (
                len(lengths) != 1
                or not re.fullmatch(r"[1-9][0-9]{0,8}", lengths[0])
                or formats != ["application/json"]
                or len(keys) > 1
                or (
                    recovery
                    and (
                        operation != "report"
                        or len(recovery) != 1
                        or not re.fullmatch(r"[0-9a-f]{32}", recovery[0])
                    )
                )
                or "content-encoding" in request.headers
                or (
                    (operation in WRITES or operation in {AI_DISPATCH, NATIVE_START})
                    and not keys
                )
            ):
                return JSONResponse(
                    {
                        "code": "invalid-upload",
                        "message": "Submit a bounded JSON request.",
                    },
                    status_code=400,
                )
            limit = BODY_LIMITS[operation]
            length = int(lengths[0])
            if length > limit:
                return JSONResponse(
                    {
                        "code": "body-limit",
                        "message": "The request exceeds the upload bound.",
                    },
                    status_code=413,
                )
            if receiving.locked():
                return JSONResponse(
                    {
                        "code": "busy",
                        "message": "Finish the current audit operation and retry.",
                    },
                    status_code=429,
                )
            try:
                async with receiving:
                    body = bytearray()
                    async with asyncio.timeout(15):
                        async for chunk in request.stream():
                            if len(body) + len(chunk) > length:
                                return JSONResponse(
                                    {
                                        "code": "body-limit",
                                        "message": "The request exceeds its declared length.",
                                    },
                                    status_code=413,
                                )
                            body.extend(chunk)
                    if len(body) != length:
                        return JSONResponse(
                            {
                                "code": "invalid-upload",
                                "message": "The request is incomplete.",
                            },
                            status_code=400,
                        )
                if not authorized():
                    return denied()
                if operation == AI_DISPATCH:
                    result = await workflow.dispatch_ai(
                        operation_key=keys[0],
                        raw=bytes(body),
                        authorized=authorized,
                        principal=principal,
                    )
                elif operation in NATIVE_OPERATIONS:
                    result = await workflow.native_operation(
                        operation,
                        bytes(body),
                        keys[0] if keys else None,
                        authorized,
                        principal,
                    )
                elif operation == "report":
                    result = perform_report(
                        workflow,
                        bytes(body),
                        keys[0],
                        authorized,
                        recovery=recovery[0] if recovery else None,
                        principal=principal,
                        expiry=session.issued + MAX_SECONDS,
                    )
                else:
                    result = workflow.perform(
                        operation,
                        bytes(body),
                        keys[0] if keys else None,
                        authorized,
                        principal=principal,
                        expiry=session.issued + MAX_SECONDS,
                    )
                    if operation == "view":
                        result = include_recovery(workflow, result, authorized)
                response = JSONResponse(result)
                workflow.screen_credential(response.body)
                return response
            except WorkflowFailure as error:
                return JSONResponse(error.details, status_code=error.status)
            except (TimeoutError, OSError, ClientDisconnect):
                return JSONResponse(
                    {
                        "code": "upload-unavailable",
                        "message": "Retry the bounded upload.",
                    },
                    status_code=408,
                )

    @app.api_route("/", methods=["GET", "HEAD"])
    async def index():
        if not (EXPORT / "index.html").is_file():
            return JSONResponse({"error": "ui_unavailable"}, status_code=503)
        return FileResponse(EXPORT / "index.html")

    @app.api_route(ANALYTICS_PAGE, methods=["GET", "HEAD"], include_in_schema=False)
    async def development_analytics():
        page = EXPORT / "development-analytics.html"
        if not page.is_file():
            return JSONResponse({"error": "ui_unavailable"}, status_code=503)
        return FileResponse(page, media_type="text/html")

    @app.api_route(ANALYTICS_ASSET, methods=["GET", "HEAD"], include_in_schema=False)
    async def development_metrics():
        asset = EXPORT / "analytics" / "model-metrics.json"
        if not asset.is_file():
            return JSONResponse({"error": "analytics_unavailable"}, status_code=404)
        return FileResponse(asset, media_type="application/json")

    assets = EXPORT / "_next" / "static"
    if assets.is_dir():
        app.mount("/_next/static", StaticFiles(directory=assets))
    return app
