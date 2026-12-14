# SG-05I-G5 Local Engineering consent and transport

**Status** Implemented for synthetic Local Engineering. The developer accepted the schema contract on 2026-12-02. Targeted transport review and controlled HTTPS proof are pending. Real provider dispatch remains gated.

## Consent and send commit

The [approved SG-SUB-04B.3 decision](SG-SUB-04B.3-public-synthetic-ai-assurance.md) replaces this historical transport and send-commit method for the supported public/synthetic scope. The historical schema and observations remain applicable to their original records.

The approved baseline requires consent to the current exact payload and destination. Approval is bounded by the originating session's absolute deadline, idle expiry and revocation. It binds the audit ID, baseline, audit version, actor, preview, request bytes, endpoint, model and policy. The UI obtains a new preview ID when it rebuilds the request. A restart requires new active consent.

SQLite commits the single-use reservation and operation binding before dialing. The candidate frames the entire verified POST with h11. OpenSSL has two in-memory BIOs and no network writer. Only the handshake can flush control output before the application supplies any HTTP bytes. A successful handshake must finish with an empty output BIO. The application calls `SSLObject.write` once with the complete HTTP message. Either WANT result, a short return, or missing output aborts the connection. Any pending bytes from an unsuccessful encode are discarded on close, including control-only output. There is no retry, TLS shutdown flush, or later request fragment.

A successful full encode yields one immutable batch still owned by the application. After the final writable wait, the same event-loop turn validates the durable graph bytes and digest, audit, revision, actor, session, consent deadline, reservation, operation binding and prepared envelope. SQLite writer exclusion spans that validation and the single synchronous Proactor transport write of the whole batch. This transition is the first irrevocable request-bearing submission. Handshake IO and encoding an in-memory batch do not consume the send authorization. Response processing only reads. A response that requires further TLS output fails closed.

An accepted batch can remain in a local queue or reach the peer only partially. If submission raises after entry the durable outcome remains uncertain. Post-submission revocation can withhold proposals. Cancellation or restart cannot restore the spent approval, and an exact replay can only inspect the reservation or result. The service assumes a single event loop owns the session and cooperative SQLite writers use the private audit file. Actual remote receipt requires separate evidence. [Controlled HTTPS protocol](../design/SG-05I-G5-https-verification.md)

## HTTP and TLS contract

The pinned HTTP/1.1 POST uses the exact Groq URL and serialized body. Eight headers must occur once. `Host`, `Authorization`, `Content-Type` and `Content-Length` match the fixed origin, configured bearer, body format and byte count. `Accept: application/json`, `Accept-Encoding: identity`, `Connection: close` and `User-Agent: SpecGuard/0.1` are fixed. Header names are case-insensitive and ordering is immaterial. Values, multiplicity and the complete field set are verified on the HTTPX preparation and detached input used for h11 serialization.

The frozen candidate targets Windows CPython 3.12.7, OpenSSL 3.0.15, the standard Proactor event loop and its exact socket transport. HTTPX 0.28.1 prepares the request, h11 0.16.0 frames and parses HTTP/1.1, and HTTPcore 1.0.9's AnyIO backend with AnyIO 4.16.0 connects to the fixed numeric IPv4 peer. The fresh TLS client context uses Certifi roots, verified hostname, minimum TLS 1.2 and an HTTP/1.1 ALPN offer. Connection reuse, redirects, ambient proxies, key logging and retries are disabled. A different backend or runtime requires review. Only the implementation's concrete asyncio/AnyIO types provide the reviewed synchronous writer and writable signal. The disabled socket-free plaintext fixture is unavailable to the activation path.

Peer headers and reason phrases stay in h11. The exchange bypasses the HTTPX send/redirect/cookie middleware and the HTTPcore tracing pool. No shared logger is modified. Both the adapter and exchange return bounded error categories with fresh tracebacks and no dependency exception chain. HTTP status, timeout, invalid response, consent denial and a generic transport failure remain available. The existing 3 s connect, 5 s write, 20 s read, 30 s overall, 1 MiB body and 4,096-chunk limits apply. A per-request connection owner has no shared pool or pool wait. [Candidate](../../specguard/groq_https.py) · [Exchange](../../specguard/groq.py)

## Graph, exports and recovery

**Decision accepted by the developer on 2026-12-02 in SG-05I-G5F2.** Non-AI graphs retain v1 and non-AI exports retain v2. AI-bearing graphs upgrade one way to v2 and AI-bearing exports use v3. Readers must reject unsupported versions. Migration is atomic and restart-safe and must retain historical consent, revision lineage, artifacts and reviewed provenance. Silent downgrade, truncation and loss of evidence are prohibited. Acceptance covers this schema and reader contract. D11 remains OPEN and real provider activation requires separate authorization.

| Format | Reader contract |
|---|---|
| SQLite graph v1 | Established non-AI six-field graph tuple. The current service reads and retains this layout and SQLite `user_version=1` until the first AI history is written. Opening a valid non-AI database leaves its BLOB and digest intact. |
| Unversioned G5 draft | The startup migrator recognizes the earlier v1 seven-field tuple and validates its AI records. The one-way upgrade writes the envelope, digest and SQLite version within one transaction. The application synthesizes no past deadline or transport observation. |
| SQLite graph v2 | `user_version=2` with an explicit `graph_schema: 2` envelope, six-field core record, and required, nonempty `ai_schema: 1` section. The reader verifies the stored digest, format and section shape, scoped audit/revision records and bounded history. Unknown versions, duplicate keys and inconsistent graph shapes are refused. |
| Audit JSON v2 | Established Local Engineering projection for a selected baseline with no AI activity. |
| Audit JSON v3 | Required `ai_activity` for the selected baseline. A v3 consumer must handle this section and refuse unknown versions. The export retains historical decisions, digests and timestamps, effective absolute approval deadline when recorded, request outcome and reviewed suggestion span and attribution. The export identifies this authorization as historical. An in-flight reservation without recorded completion exports `outcome-unavailable`. |

The history stores public identifiers and bounded provenance. Exact requests, session credentials and provider envelopes stay transient. An older reader refuses graph v2 at open or decode. Recover an interrupted migration by reopening the same database with a G5F-aware reader. SQLite rolls back an uncommitted graph BLOB, digest and version together. Recovery from an older backup must preserve the complete SQLite database and its version. Stale-backup reconciliation and actual crash/WAL proof remain D11 work. Stripping AI history or resetting the version to allow an older reader would discard evidence and is outside the supported recovery path.

## SG-05I-G10 authorization

Controlled HTTPS execution was deferred. The owner conditionally approved one consent-bound Groq request at confirmed USD 0.00 free-tier cost after reviewed D01, D04, D08, D10 and D11 evidence permits dispatch. The exact endpoint, model, credential handling, token limit, retention and zero-retry scope are in the G10 record. The provider transport remains disabled and the original independent two-receiver proof remains outstanding. [G10 authorization and prerequisites](../../codex-evidence/implement/SG-05I-G10.md#authorization)
