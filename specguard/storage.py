"""Versioned migrations for an explicitly designated local database."""

import sqlite3
import time
from contextlib import contextmanager

APPLICATION_ID = 0x53474744  # SGGD
SCHEMA_VERSION = 1
RUNNER_SCHEMA_VERSION = 5
_RUNNER_SCHEMA_V2 = {
    "runner_approvals": """CREATE TABLE runner_approvals (
    id TEXT PRIMARY KEY NOT NULL,
    principal TEXT NOT NULL,
    audit_id TEXT NOT NULL,
    baseline_id TEXT NOT NULL,
    manifest_digest TEXT NOT NULL,
    issued_ms INTEGER NOT NULL,
    expires_ms INTEGER NOT NULL CHECK (expires_ms > issued_ms),
    state TEXT NOT NULL CHECK (state IN ('approved', 'consumed', 'revoked')),
    revoked_before_intent INTEGER NOT NULL DEFAULT 0 CHECK (revoked_before_intent IN (0, 1))
) STRICT""",
    "runner_attempts": """CREATE TABLE runner_attempts (
    id TEXT PRIMARY KEY NOT NULL,
    approval_id TEXT NOT NULL UNIQUE REFERENCES runner_approvals(id),
    manifest BLOB NOT NULL,
    state TEXT NOT NULL CHECK (state IN (
        'approval-consumed', 'launch-intent', 'running', 'completed',
        'incomplete', 'cleanup-blocked', 'recovered'
    )),
    reason TEXT,
    started_ms INTEGER,
    finished_ms INTEGER,
    exit_status INTEGER CHECK (exit_status BETWEEN 0 AND 255),
    output_bytes INTEGER NOT NULL DEFAULT 0 CHECK (output_bytes BETWEEN 0 AND 10485760),
    truncated INTEGER NOT NULL DEFAULT 0 CHECK (truncated IN (0, 1))
) STRICT""",
    "runner_events": """CREATE TABLE runner_events (
    id INTEGER PRIMARY KEY,
    approval_id TEXT NOT NULL REFERENCES runner_approvals(id),
    attempt_id TEXT REFERENCES runner_attempts(id),
    principal TEXT NOT NULL,
    kind TEXT NOT NULL,
    reason TEXT,
    at_ms INTEGER NOT NULL
) STRICT""",
    "runner_one_active": """CREATE UNIQUE INDEX runner_one_active ON runner_attempts ((1))
WHERE state IN ('approval-consumed', 'launch-intent', 'running', 'cleanup-blocked')""",
    "runner_approval_scope": """CREATE INDEX runner_approval_scope
ON runner_approvals (audit_id, baseline_id)""",
    "runner_event_approval": """CREATE INDEX runner_event_approval ON runner_events (approval_id)""",
}
_RUNNER_ADDITIONS = {
    "runner_decisions": """CREATE TABLE runner_decisions (
    audit_id TEXT NOT NULL,
    decision_id TEXT NOT NULL,
    request_digest TEXT NOT NULL,
    approval_id TEXT NOT NULL UNIQUE REFERENCES runner_approvals(id),
    PRIMARY KEY (audit_id, decision_id)
) STRICT""",
    "runner_cleanup_scopes": """CREATE TABLE runner_cleanup_scopes (
    attempt_id TEXT PRIMARY KEY NOT NULL REFERENCES runner_attempts(id),
    scope BLOB NOT NULL,
    digest TEXT NOT NULL,
    evidence_id TEXT UNIQUE
) STRICT""",
}
_RUNNER_SCHEMA_V3 = _RUNNER_SCHEMA_V2 | _RUNNER_ADDITIONS
_RUNNER_GUARDS = {
    "runner_attempt_insert": """CREATE TRIGGER runner_attempt_insert BEFORE INSERT ON runner_attempts
WHEN NEW.state != 'approval-consumed' OR NEW.reason IS NOT NULL OR NEW.started_ms IS NOT NULL
 OR NEW.finished_ms IS NOT NULL OR NEW.exit_status IS NOT NULL OR NEW.output_bytes != 0 OR NEW.truncated != 0
 OR NOT EXISTS (SELECT 1 FROM runner_approvals WHERE id=NEW.approval_id AND state='consumed')
 OR EXISTS (SELECT 1 FROM runner_attempts WHERE id=NEW.id OR approval_id=NEW.approval_id
            OR state IN ('approval-consumed','launch-intent','running','cleanup-blocked'))
BEGIN SELECT RAISE(ABORT,'invalid reservation'); END""",
    "runner_attempt_transition": """CREATE TRIGGER runner_attempt_transition
BEFORE UPDATE OF state,reason,started_ms,finished_ms,exit_status,output_bytes,truncated ON runner_attempts
WHEN NOT EXISTS (SELECT 1 FROM runner_approvals WHERE id=OLD.approval_id AND state='consumed')
 OR NOT (
    (OLD.state='approval-consumed' AND NEW.state='launch-intent'
     AND EXISTS (SELECT 1 FROM runner_cleanup_scopes WHERE attempt_id=OLD.id AND evidence_id IS NULL)
     AND EXISTS (SELECT 1 FROM runner_approvals WHERE id=OLD.approval_id AND revoked_before_intent=0))
 OR (OLD.state='launch-intent' AND NEW.state='running'
     AND EXISTS (SELECT 1 FROM runner_cleanup_scopes WHERE attempt_id=OLD.id AND evidence_id IS NULL))
 OR (OLD.state='approval-consumed' AND NEW.state='incomplete'
     AND NOT EXISTS (SELECT 1 FROM runner_cleanup_scopes WHERE attempt_id=OLD.id))
 OR (OLD.state IN ('launch-intent','running') AND NEW.state='cleanup-blocked'
     AND NOT EXISTS (SELECT 1 FROM runner_cleanup_scopes WHERE attempt_id=OLD.id AND evidence_id IS NOT NULL))
 OR (EXISTS (SELECT 1 FROM runner_cleanup_scopes WHERE attempt_id=OLD.id AND evidence_id IS NOT NULL)
     AND ((OLD.state='launch-intent' AND NEW.state='incomplete')
       OR (OLD.state='running' AND NEW.state IN ('incomplete','completed'))
       OR (OLD.state='cleanup-blocked' AND NEW.state='recovered')))
 )
 OR (NEW.state='running' AND NEW.started_ms IS NULL)
 OR (NEW.state!='running' AND NEW.started_ms IS NOT OLD.started_ms)
 OR (NEW.state IN ('launch-intent','running') AND (NEW.finished_ms IS NOT NULL OR NEW.reason IS NOT NULL))
 OR (NEW.state NOT IN ('launch-intent','running') AND (NEW.finished_ms IS NULL OR NEW.reason IS NULL))
 OR (NEW.state='completed' AND (NEW.exit_status IS NULL OR NEW.reason!='exited' OR NEW.truncated!=0))
 OR (NEW.state!='completed' AND NEW.exit_status IS NOT NULL)
 OR (NEW.state IN ('launch-intent','running') AND (NEW.output_bytes!=0 OR NEW.truncated!=0))
 OR (NEW.state='incomplete' AND (NEW.reason='exited' OR NEW.truncated!=(NEW.reason='output-limit')))
 OR (OLD.state='approval-consumed' AND NEW.state='incomplete' AND (NEW.output_bytes!=0 OR NEW.reason NOT IN
    ('runner-disabled','qemu-unavailable','qemu-unsupported','kvm-unavailable','kvm-unverified',
     'image-unapproved','image-unavailable','image-mismatch','preflight-failed','approval-invalid',
     'allocation-plan-invalid','interrupted-before-launch')))
 OR (OLD.state='launch-intent' AND NEW.state='incomplete' AND
     (NEW.output_bytes!=0 OR NEW.reason NOT IN ('approval-invalid','startup-failed')))
 OR (OLD.state='running' AND NEW.state='incomplete' AND NEW.reason NOT IN
    ('timeout','cancelled','cpu-limit','memory-limit','process-limit','disk-limit','output-limit',
     'vm-exited','collection-failed','invalid-result'))
 OR (NEW.state='cleanup-blocked' AND NEW.reason NOT IN ('cleanup-unverified','interrupted-after-intent'))
 OR (NEW.state='recovered' AND (NEW.reason!=OLD.reason OR NEW.finished_ms!=OLD.finished_ms
     OR NEW.output_bytes!=OLD.output_bytes OR NEW.truncated!=OLD.truncated))
 OR (NEW.output_bytes>0 AND NEW.output_bytes>COALESCE(json_extract(CAST(OLD.manifest AS TEXT),'$[9][5]'),0))
BEGIN SELECT RAISE(ABORT,'invalid attempt transition'); END""",
    "runner_attempt_identity": """CREATE TRIGGER runner_attempt_identity BEFORE UPDATE OF id,approval_id ON runner_attempts
BEGIN SELECT RAISE(ABORT,'immutable attempt identity'); END""",
    "runner_attempt_retain": """CREATE TRIGGER runner_attempt_retain BEFORE DELETE ON runner_attempts
BEGIN SELECT RAISE(ABORT,'retained attempt'); END""",
    "runner_approval_transition": """CREATE TRIGGER runner_approval_transition BEFORE UPDATE ON runner_approvals
WHEN OLD.id!=NEW.id OR OLD.principal!=NEW.principal OR OLD.audit_id!=NEW.audit_id
 OR OLD.baseline_id!=NEW.baseline_id OR OLD.manifest_digest!=NEW.manifest_digest
 OR OLD.issued_ms!=NEW.issued_ms OR OLD.expires_ms!=NEW.expires_ms
 OR (NEW.state='consumed' AND OLD.state='approved' AND NOT EXISTS
     (SELECT 1 FROM runner_decisions WHERE approval_id=OLD.id AND audit_id=OLD.audit_id))
 OR NOT ((OLD.state='approved' AND NEW.state IN ('consumed','revoked') AND NEW.revoked_before_intent=0)
 OR (OLD.state='consumed' AND NEW.state='consumed' AND OLD.revoked_before_intent=0
     AND NEW.revoked_before_intent=1 AND EXISTS
     (SELECT 1 FROM runner_attempts WHERE approval_id=OLD.id AND state='approval-consumed')))
BEGIN SELECT RAISE(ABORT,'invalid approval transition'); END""",
    "runner_approval_insert": """CREATE TRIGGER runner_approval_insert BEFORE INSERT ON runner_approvals
WHEN NEW.state!='approved' OR NEW.revoked_before_intent!=0 OR EXISTS (SELECT 1 FROM runner_approvals WHERE id=NEW.id)
BEGIN SELECT RAISE(ABORT,'invalid approval'); END""",
    "runner_approval_retain": """CREATE TRIGGER runner_approval_retain BEFORE DELETE ON runner_approvals
BEGIN SELECT RAISE(ABORT,'retained approval'); END""",
    "runner_scope_insert": """CREATE TRIGGER runner_scope_insert BEFORE INSERT ON runner_cleanup_scopes
WHEN NEW.evidence_id IS NOT NULL OR EXISTS (SELECT 1 FROM runner_cleanup_scopes WHERE attempt_id=NEW.attempt_id)
 OR NOT EXISTS (SELECT 1 FROM runner_attempts WHERE id=NEW.attempt_id AND state='approval-consumed')
BEGIN SELECT RAISE(ABORT,'invalid cleanup scope'); END""",
    "runner_scope_update": """CREATE TRIGGER runner_scope_update BEFORE UPDATE ON runner_cleanup_scopes
WHEN NEW.attempt_id!=OLD.attempt_id OR NEW.scope!=OLD.scope OR NEW.digest!=OLD.digest
 OR OLD.evidence_id IS NOT NULL OR NEW.evidence_id IS NULL OR length(NEW.evidence_id)!=64
 OR EXISTS (SELECT 1 FROM runner_cleanup_scopes WHERE evidence_id=NEW.evidence_id)
 OR NEW.evidence_id GLOB '*[^0-9a-f]*' OR NOT EXISTS
 (SELECT 1 FROM runner_attempts WHERE id=OLD.attempt_id AND state IN ('launch-intent','running','cleanup-blocked'))
BEGIN SELECT RAISE(ABORT,'invalid cleanup evidence'); END""",
    "runner_scope_retain": """CREATE TRIGGER runner_scope_retain BEFORE DELETE ON runner_cleanup_scopes
BEGIN SELECT RAISE(ABORT,'retained cleanup scope'); END""",
}
_RUNNER_SCHEMA_V4 = _RUNNER_SCHEMA_V3 | _RUNNER_GUARDS
_RUNNER_SCHEMA = _RUNNER_SCHEMA_V4 | {
    # Recovery already requires the old count to be preserved and cleanup evidence to exist.
    "runner_attempt_transition": _RUNNER_GUARDS["runner_attempt_transition"].replace(
        " OR (NEW.output_bytes>0 AND NEW.output_bytes>",
        " OR (NEW.state!='recovered' AND NEW.output_bytes>0 AND NEW.output_bytes>",
        1,
    )
}


def inspect_schema(connection: sqlite3.Connection) -> int:
    """Recognize only SpecGuard's supported schema versions."""
    (app_id,) = connection.execute("PRAGMA application_id").fetchone()
    (version,) = connection.execute("PRAGMA user_version").fetchone()
    schema = dict(
        connection.execute("SELECT name, sql FROM sqlite_schema WHERE sql IS NOT NULL")
    )
    if schema == _RUNNER_SCHEMA and (app_id, version) == (
        APPLICATION_ID,
        RUNNER_SCHEMA_VERSION,
    ):
        return version
    if schema == _RUNNER_SCHEMA_V2 and (app_id, version) == (APPLICATION_ID, 2):
        return version
    if schema == _RUNNER_SCHEMA_V3 and (app_id, version) == (APPLICATION_ID, 3):
        return version
    if schema == _RUNNER_SCHEMA_V4 and (app_id, version) == (APPLICATION_ID, 4):
        return version
    if schema or (app_id, version) not in ((0, 0), (APPLICATION_ID, SCHEMA_VERSION)):
        raise ValueError("Unrecognized foundation schema")
    return version


@contextmanager
def immediate(connection: sqlite3.Connection):
    connection.execute("BEGIN IMMEDIATE")
    try:
        yield
        connection.commit()
    except BaseException:
        connection.rollback()
        raise


def require_runner_schema(connection: sqlite3.Connection) -> None:
    """Reopen an explicitly provisioned runner store without repairing or creating it."""
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute("PRAGMA synchronous=FULL")
    if (
        connection.execute("PRAGMA journal_mode").fetchone() != ("wal",)
        or connection.execute("PRAGMA synchronous").fetchone() != (2,)
        or connection.execute("PRAGMA foreign_keys").fetchone() != (1,)
        or inspect_schema(connection) != RUNNER_SCHEMA_VERSION
    ):
        raise ValueError("Unrecognized runner store")


def migrate(connection: sqlite3.Connection, *, runner: bool = False) -> None:
    """Claim an empty database and optionally provision the inactive runner schema."""
    if connection.in_transaction:
        raise ValueError("Migration requires its own transaction")
    inspect_schema(connection)
    connection.execute("PRAGMA foreign_keys=ON")
    (mode,) = connection.execute("PRAGMA journal_mode=WAL").fetchone()
    if mode != "wal":
        raise ValueError("Migration requires a file-backed WAL database")
    if runner:
        connection.execute("PRAGMA synchronous=FULL")
    with immediate(connection):
        version = inspect_schema(connection)
        if version == 0:
            connection.execute(f"PRAGMA application_id={APPLICATION_ID}")
            connection.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
        if runner and version == 4:
            connection.execute("DROP TRIGGER runner_attempt_transition")
            connection.execute(_RUNNER_SCHEMA["runner_attempt_transition"])
        if runner and version < 4:
            if version >= 2:
                _inspect_legacy_metadata(connection, version)
            if version < 2:
                for statement in _RUNNER_SCHEMA_V2.values():
                    connection.execute(statement)
            if version < 3:
                for statement in _RUNNER_ADDITIONS.values():
                    connection.execute(statement)
            if version in (2, 3):
                connection.execute(
                    """INSERT INTO runner_events (approval_id, principal, kind, reason, at_ms)
                    SELECT id, 'schema-migration', 'approval-invalidated', 'legacy-unkeyed-grant', ?
                    FROM runner_approvals p WHERE state='approved' AND NOT EXISTS
                    (SELECT 1 FROM runner_decisions d WHERE d.approval_id=p.id AND d.audit_id=p.audit_id)
                    ORDER BY id""",
                    (time.time_ns() // 1_000_000,),
                )
                connection.execute(
                    """UPDATE runner_approvals AS p SET state='revoked' WHERE state='approved'
                    AND NOT EXISTS (SELECT 1 FROM runner_decisions d WHERE d.approval_id=p.id AND d.audit_id=p.audit_id)"""
                )
            for name in _RUNNER_GUARDS:
                connection.execute(_RUNNER_SCHEMA[name])
        if runner and version < RUNNER_SCHEMA_VERSION:
            connection.execute(f"PRAGMA user_version={RUNNER_SCHEMA_VERSION}")


def _inspect_legacy_metadata(db, version):
    from .runner_contract import metadata_safe

    if db.execute("PRAGMA foreign_key_check").fetchone() is not None:
        raise ValueError("Legacy runner references require review")
    tables = ["runner_approvals", "runner_attempts", "runner_events"]
    if version == 3:
        tables.extend(("runner_decisions", "runner_cleanup_scopes"))
    for table in tables:
        for row in db.execute(f"SELECT * FROM {table}"):
            if not metadata_safe(*(v for v in row if isinstance(v, (str, bytes)))):
                raise ValueError("Legacy runner metadata requires review")
