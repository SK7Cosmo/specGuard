"""Disabled one-connection HTTPS candidate for the fixed Groq destination."""

import asyncio
import ssl
import sys
from asyncio.proactor_events import _ProactorSocketTransport
from importlib.metadata import version
from ipaddress import IPv4Address
from types import SimpleNamespace

import certifi
import h11
import httpcore
import httpx
from anyio._backends._asyncio import SocketStream, StreamProtocol
from httpcore._backends.anyio import AnyIOStream

from .ai import SendDenied, TransportPolicy
from .ai_payload import MAX_CHUNKS, Rejected
from .groq import _HOST, ENDPOINT, GroqExchange, _confidential_exchange

_DISPATCH_APPROVED = False
_APPROVED_GROQ_ADDRESS = None
_NETWORK_VERSIONS = (
    ("anyio", "4.16.0"),
    ("httpcore", "1.0.9"),
    ("httpx", "0.28.1"),
    ("h11", "0.16.0"),
)
_POLICY = TransportPolicy(ENDPOINT)


class _BufferedTLS:
    """OpenSSL has only memory BIOs. Only the caller owns the network writer."""

    def __init__(self, raw, context):
        self.raw = raw
        self.incoming = ssl.MemoryBIO()
        self.outgoing = ssl.MemoryBIO()
        self.tls = context.wrap_bio(self.incoming, self.outgoing, server_hostname=_HOST)

    async def _receive_record(self):
        data = await self.raw.read(16384, _POLICY.read_timeout)
        if data:
            self.incoming.write(data)
        else:
            self.incoming.write_eof()

    async def handshake(self):
        # No application plaintext has been supplied in this phase.
        async with asyncio.timeout(_POLICY.connect_timeout):
            while True:
                need_input = False
                try:
                    self.tls.do_handshake()
                except ssl.SSLWantReadError:
                    need_input = True
                except ssl.SSLWantWriteError:
                    if not self.outgoing.pending:
                        raise SendDenied from None
                else:
                    break
                await self._flush_handshake()
                if need_input:
                    await self._receive_record()
            await self._flush_handshake()

    async def _flush_handshake(self):
        if self.outgoing.pending:
            await self.raw.write(self.outgoing.read(), _POLICY.write_timeout)

    def encode_request(self, request):
        if self.outgoing.pending or not request:
            raise SendDenied
        # One complete h11 request in, one immutable batch out. Abort on
        # either WANT, even if OpenSSL has generated control or partial data.
        # No failing output is flushed and there is no retry or TLS shutdown.
        try:
            accepted = self.tls.write(request)
        except (ssl.SSLWantReadError, ssl.SSLWantWriteError):
            raise SendDenied from None
        if accepted != len(request) or not self.outgoing.pending:
            raise SendDenied
        return self.outgoing.read()

    async def read(self):
        while True:
            try:
                data = self.tls.read(16384)
            except ssl.SSLWantReadError:
                if self.outgoing.pending or self.incoming.eof:
                    raise Rejected("invalid-response") from None
                await self._receive_record()
            else:
                if self.outgoing.pending:
                    raise Rejected("invalid-response")
                return data


def _supported_socket(stream):
    # No public asyncio API identifies the concrete backend or its writable
    # event. Limit the two private dependencies to the exact reviewed build.
    if (
        sys.implementation.name != "cpython"
        or sys.platform != "win32"
        or sys.version_info[:3] != (3, 12, 7)
        or ssl.OPENSSL_VERSION_INFO != (3, 0, 0, 15, 0)
        or type(asyncio.get_running_loop()) is not asyncio.ProactorEventLoop
        or type(stream) is not AnyIOStream
    ):
        raise SendDenied
    sock = stream._stream
    if (
        type(sock) is not SocketStream
        or type(sock._protocol) is not StreamProtocol
        or type(sock._transport) is not _ProactorSocketTransport
        or sock._transport._loop is not asyncio.get_running_loop()
        or sock._transport.get_protocol() is not sock._protocol
    ):
        raise SendDenied
    return sock


class _PinnedAddress(httpcore.AnyIOBackend):
    """Single-use connection owner; the caller closes the raw stream on all exits."""

    def __init__(self, address, accept_first_write):
        self.address = IPv4Address(address)
        if not self.address.is_global or self.address.is_multicast:
            raise ValueError("unapproved-provider-address")
        self.accept_first_write = accept_first_write
        self._ssl_context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        self._ssl_context.minimum_version = ssl.TLSVersion.TLSv1_2
        self._ssl_context.load_verify_locations(cafile=certifi.where())
        self._ssl_context.set_alpn_protocols(["http/1.1"])

    async def connect_tcp(self, host, port, **options):
        if (host, port) != (_HOST, 443):
            raise SendDenied
        raw = await super().connect_tcp(str(self.address), port, **options)
        try:
            peer = raw.get_extra_info("server_addr")
            if not peer or tuple(peer[:2]) != (str(self.address), port):
                raise SendDenied
            if isinstance(raw, AnyIOStream) or _DISPATCH_APPROVED:
                _supported_socket(raw)
            elif not (
                raw.get_extra_info("socket") is None
                and type(getattr(raw, "writer", None)) is SocketStream
                and type(raw.writer._transport) is SimpleNamespace
            ):
                raise SendDenied
            return raw
        except BaseException:
            await raw.aclose()
            raise

    async def connect_unix_socket(self, *args, **kwargs):
        raise SendDenied

    async def submit(self, raw, request):
        context = self._ssl_context
        if (
            context.keylog_filename is not None
            or not context.check_hostname
            or context.verify_mode != ssl.CERT_REQUIRED
        ):
            raise SendDenied
        if type(raw) is not AnyIOStream:
            # The historical socket-free oracles use a plaintext stand-in for
            # TLS and exercise the installed AnyIO pre-write wait.
            if _DISPATCH_APPROVED:
                raise SendDenied
            secure = await raw.start_tls(context, _HOST, _POLICY.connect_timeout)
            tls = secure.get_extra_info("ssl_object")
            if (
                secure is not raw
                or tls.context is not context
                or tls.server_hostname != _HOST
            ):
                raise SendDenied
            sink = raw.writer._transport
            write = sink.write

            def submit_once(data):
                if data is not request:
                    raise SendDenied
                self.accept_first_write(lambda: write(data))

            sink.write = submit_once
            try:
                await secure.write(request, _POLICY.write_timeout)
            finally:
                sink.write = write
            return lambda: secure.read(16384, _POLICY.read_timeout)

        sock = _supported_socket(raw)
        transport = sock._transport
        secured = _BufferedTLS(raw, context)
        await secured.handshake()
        if (
            context.keylog_filename is not None
            or secured.tls.context is not context
            or secured.tls.server_hostname != _HOST
            or secured.tls.selected_alpn_protocol() not in (None, "http/1.1")
        ):
            raise SendDenied
        batch = secured.encode_request(request)
        async with asyncio.timeout(_POLICY.write_timeout):
            await sock._protocol.write_event.wait()
            if (
                _supported_socket(raw) is not sock
                or sock._transport is not transport
                or sock._closed
                or sock._protocol.exception is not None
                or sock._transport.is_closing()
            ):
                raise SendDenied
            self.accept_first_write(
                lambda: _ProactorSocketTransport.write(transport, batch)
            )
        return secured.read


async def _read_reply(connection, read):
    body = bytearray()
    status = None
    chunks = 0
    while True:
        event = connection.next_event()
        if event is h11.NEED_DATA:
            data = await read()
            connection.receive_data(data)
        elif isinstance(event, h11.Response):
            status = event.status_code
            if not 200 <= status < 300:
                return httpx.Response(status)
            encodings = [v for k, v in event.headers if k == b"content-encoding"]
            if encodings not in ([], [b"identity"]):
                raise Rejected("invalid-response")
        elif isinstance(event, h11.Data):
            chunks += 1
            if (
                chunks > MAX_CHUNKS
                or len(body) + len(event.data) > _POLICY.max_response_bytes
            ):
                raise Rejected("response-limit")
            body.extend(event.data)
        elif isinstance(event, h11.EndOfMessage) and status is not None:
            return httpx.Response(status, content=bytes(body))
        else:
            raise Rejected("invalid-response")


class _PinnedHTTPS(httpx.AsyncBaseTransport):
    def __init__(self, address, handoff):
        if any(version(package) != pin for package, pin in _NETWORK_VERSIONS):
            raise SendDenied
        self.prepared = None
        self.pool = _PinnedAddress(
            address, lambda submit: handoff(self.prepared, submit)
        )

    @_confidential_exchange
    async def handle_async_request(self, prepared):
        if (
            self.prepared is not None
            or str(prepared.url) != ENDPOINT
            or prepared.method != "POST"
        ):
            raise SendDenied
        self.prepared = httpx.Request(
            prepared.method,
            prepared.url,
            headers=prepared.headers.raw,
            content=prepared.content,
        )
        if self.prepared.headers.raw != prepared.headers.raw:
            raise SendDenied
        # h11 is a sans-I/O codec. Peer headers and reason phrases never
        # enter HTTPX client logging, redirect handling or HTTPcore Trace.
        connection = h11.Connection(h11.CLIENT)
        start = h11.Request(
            method=b"POST",
            target=self.prepared.url.raw_path,
            headers=self.prepared.headers.raw,
        )
        request = b"".join(
            connection.send(event)
            for event in (
                start,
                h11.Data(data=self.prepared.content),
                h11.EndOfMessage(),
            )
        )
        try:
            raw = await self.pool.connect_tcp(
                _HOST, 443, timeout=_POLICY.connect_timeout
            )
            try:
                read = await self.pool.submit(raw, request)
                return await _read_reply(connection, read)
            finally:
                await raw.aclose()
        except httpcore.TimeoutException:
            raise TimeoutError from None
        except h11.RemoteProtocolError:
            raise Rejected("invalid-response") from None


def approved_groq_address():
    """Resolve the source-pinned peer before any live credential lookup."""
    if not _DISPATCH_APPROVED or _APPROVED_GROQ_ADDRESS is None:
        raise ValueError("Live Groq dispatch is not authorized")
    address = IPv4Address(_APPROVED_GROQ_ADDRESS)
    if not address.is_global or address.is_multicast:
        raise ValueError("Invalid approved Groq address")
    return str(address)


def production_groq_exchange(wire, *, approved_address):
    """Create the pinned transport only after an explicit activation change."""
    if not _DISPATCH_APPROVED:
        raise SendDenied
    return GroqExchange(wire, lambda handoff: _PinnedHTTPS(approved_address, handoff))
