"""Durable intent for report uploads admitted by the protected local service."""

import json
import sqlite3
from contextlib import closing
from hmac import compare_digest, digest

from .junit import ReportRejected
from .local_workflow import (
    MAX_OPERATIONS,
    WorkflowFailure,
    _check_operation_limit,
    _insert_operation,
    _replay,
    _require_authority,
    _workspace_failure,
)
from .storage import immediate
from .workspace import WorkspaceError

_INTENT = "report-intent"
_REASON = "No result was recorded for this report import."
_STORAGE_REASON = "The audit store could not commit this report import."
_FIELDS = ("version", "baseline", "content", "source")


def _reference(key, binding):
    # Two callers can submit exactly the same bytes under different keys.
    return digest(binding, key.encode(), "sha256").hex()[:32]


def _field_binding(secret, data):
    body = json.dumps(
        {field: data[field] for field in _FIELDS},
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode()
    return digest(secret, body, "sha256")


def _conflict():
    return WorkflowFailure(
        409,
        "recovery-conflict",
        "Select the original file for this import or replay the exact original API request.",
    )


def _store_unavailable():
    return WorkflowFailure(
        503, "audit-store-unavailable", "The audit store is unavailable. Retry safely."
    )


def _reserve(workflow, raw, key, authorized):
    _require_authority(authorized)
    data = workflow._request("report", raw, key)
    if (
        data.keys() != {"baseline", "version", "source", "content"}
        or type(data["source"]) is not str
        or type(data["baseline"]) is not str
    ):
        # The ordinary write path owns validation of unsupported request shapes.
        return None, False
    _require_authority(authorized)
    try:
        with closing(workflow._connect()) as db, immediate(db):
            _require_authority(authorized)
            workspace, _, secret = workflow._restore(db)
            binding = digest(secret, raw, "sha256")
            if _replay(db, "report", key, binding):
                return None, False
            existing = _replay(db, _INTENT, key, binding)
            workspace._check_version(data["version"])
            baseline = workspace._select(
                data["baseline"], mutable=True
            ).context.baseline
            if existing:
                return binding, False
            # A completed report also needs a slot for its ordinary replay receipt.
            if (
                db.execute("SELECT count(*) FROM operations").fetchone()[0]
                >= MAX_OPERATIONS - 1
            ):
                raise WorkflowFailure(
                    422, "audit-limit", "The audit operation limit was reached."
                )
            source = data["source"]
            record = {
                "baseline": baseline.id,
                "version": data["version"],
                "source": source
                if 0 < len(source) <= 160
                else "Report name unavailable",
            }
            normalized = _field_binding(secret, data)
            if normalized != binding:
                record["field_binding"] = normalized.hex()
            _require_authority(authorized)
            _insert_operation(db, _INTENT, key, binding, json.dumps(record))
            _require_authority(authorized)
    except WorkspaceError as error:
        raise _workspace_failure(error) from None
    except (sqlite3.Error, OSError):
        raise _store_unavailable() from None
    except (ValueError, KeyError, TypeError, RecursionError):
        raise WorkflowFailure(
            422,
            "invalid-operation",
            "The requested audit operation could not complete.",
        ) from None
    return binding, True


def _finish(workflow, key, binding, authorized, *, failure=None, created=False):
    if not authorized():
        return
    try:
        with closing(workflow._connect()) as db, immediate(db):
            if not authorized():
                return
            row = db.execute(
                """SELECT intent.selection, receipt.selection FROM operations AS intent
                LEFT JOIN operations AS receipt ON receipt.operation='report'
                  AND receipt.key=intent.key AND receipt.binding=intent.binding
                WHERE intent.operation=? AND intent.key=? AND intent.binding=?""",
                (_INTENT, key, binding),
            ).fetchone()
            if not row:
                return
            record = json.loads(row[0])
            if row[1] is not None and "failure" in record:
                del record["failure"]
                record["recovered"] = True
            elif row[1] is None and failure == "audit-store-unavailable":
                record["failure"] = failure
            elif created and not record.get("recovered") and "failure" not in record:
                if failure is not None and row[1] is not None:
                    return
                db.execute(
                    "DELETE FROM operations WHERE operation=? AND key=?", (_INTENT, key)
                )
                _require_authority(authorized)
                return
            else:
                return
            db.execute(
                "UPDATE operations SET selection=? WHERE operation=? AND key=?",
                (json.dumps(record), _INTENT, key),
            )
            _require_authority(authorized)
    except (WorkflowFailure, sqlite3.Error, OSError):
        # A receipt committed by the main transaction remains authoritative.
        return


def _resume(workflow, raw, browser_key, reference, authorized, principal, expiry):
    _require_authority(authorized)
    data = workflow._request("report", raw, browser_key)
    if set(data) != set(_FIELDS):
        raise _conflict()
    _require_authority(authorized)
    key = None
    try:
        with closing(workflow._connect()) as db, immediate(db):
            _require_authority(authorized)
            workspace, actor, secret = workflow._restore(db)
            rows = db.execute(
                "SELECT key,binding,selection FROM operations WHERE operation=?",
                (_INTENT,),
            )
            match = next(
                (row for row in rows if _reference(row[0], row[1]) == reference), None
            )
            if match is None:
                raise _conflict()
            original_key, binding, description = match
            record = json.loads(description)
            expected = (
                bytes.fromhex(record["field_binding"])
                if "field_binding" in record
                else binding
            )
            submitted = digest(secret, raw, "sha256")
            _replay(db, _INTENT, browser_key, submitted)
            _replay(db, "report", browser_key, submitted)
            if not (
                compare_digest(binding, submitted)
                or compare_digest(expected, _field_binding(secret, data))
            ):
                raise _conflict()
            key = original_key
            if key != browser_key:
                workflow._request("report", raw, key)
            _require_authority(authorized)
            receipt = _replay(db, "report", key, binding)
            if receipt:
                view = workflow._view(workspace, receipt[1], principal)
            else:
                # _write checks the original revision and mutable baseline before import.
                _check_operation_limit(db)
                baseline = workflow._write(
                    workspace, actor, "report", data, key, principal, expiry
                )
                workflow._save(db, workspace)
                _insert_operation(db, "report", key, binding, baseline)
                record.pop("failure", None)
                record["recovered"] = True
                db.execute(
                    "UPDATE operations SET selection=? WHERE operation=? AND key=?",
                    (json.dumps(record), _INTENT, key),
                )
                view = workflow._view(workspace, baseline, principal)
                workflow._before_commit()
            _require_authority(authorized)
    except WorkspaceError as error:
        raise _workspace_failure(error) from None
    except ReportRejected as error:
        raise WorkflowFailure(
            422,
            error.code,
            "The report was rejected. Check its XML and configured limits.",
        ) from None
    except (sqlite3.Error, OSError):
        if key is not None:
            _finish(
                workflow, key, binding, authorized, failure="audit-store-unavailable"
            )
        raise _store_unavailable() from None
    except (ValueError, KeyError, TypeError, RecursionError):
        raise WorkflowFailure(
            422,
            "invalid-operation",
            "The requested audit operation could not complete.",
        ) from None
    return include_recovery(workflow, view, authorized)


def perform_report(
    workflow, raw, key, authorized, *, recovery=None, principal=None, expiry=None
):
    if recovery is not None:
        return _resume(workflow, raw, key, recovery, authorized, principal, expiry)
    binding, created = _reserve(workflow, raw, key, authorized)
    try:
        view = workflow.perform(
            "report", raw, key, authorized, principal=principal, expiry=expiry
        )
    except WorkflowFailure as error:
        if binding is not None:
            _finish(
                workflow,
                key,
                binding,
                authorized,
                failure=error.details["code"],
                created=created,
            )
        raise
    if binding is not None:
        _finish(workflow, key, binding, authorized, created=created)
    return include_recovery(workflow, view, authorized)


def include_recovery(workflow, view, authorized):
    if "audit" not in view:
        return view
    _require_authority(authorized)
    baseline = view["audit"]["baseline"]["id"]
    try:
        with closing(workflow._connect()) as db:
            records = db.execute(
                """SELECT intent.key, intent.binding, intent.selection, receipt.selection
                FROM operations AS intent LEFT JOIN operations AS receipt
                    ON receipt.operation='report' AND receipt.key=intent.key
                    AND receipt.binding=intent.binding
                WHERE intent.operation=? ORDER BY intent.rowid""",
                (_INTENT,),
            ).fetchall()
        recovery = []
        for key, binding, description, receipt in records:
            record = json.loads(description)
            if record["baseline"] == baseline:
                completed = receipt == baseline
                recovery.append(
                    {
                        "reference": _reference(key, binding),
                        "source": record["source"],
                        "reason": "A result is recorded for this report import."
                        if completed
                        else _STORAGE_REASON
                        if record.get("failure") == "audit-store-unavailable"
                        else _REASON,
                        "status": "recorded" if completed else "incomplete",
                        "retry_available": receipt is None
                        and view["current"] == baseline
                        and record["version"] == view["version"],
                    }
                )
    except (sqlite3.Error, OSError, ValueError, TypeError, KeyError):
        raise _store_unavailable() from None
    _require_authority(authorized)
    return {**view, "report_recovery": recovery} if recovery else view
