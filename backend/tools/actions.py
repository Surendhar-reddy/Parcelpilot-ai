"""
Tool 4: state-changing action (mocked).

Flow enforced by the orchestrator (agent/orchestrator.py), not by this
module alone:

  ANALYZE -> PREPARE_ACTION -> PENDING_CONFIRMATION -> CONFIRM -> EXECUTE -> AUDIT

`prepare_escalation` NEVER writes to the database. It only returns a
structured description of what WOULD happen. `execute_escalation` is the
only function that mutates state, and the orchestrator only calls it
after the end user has explicitly confirmed in a separate turn.
"""
from __future__ import annotations

import random
import secrets
import string
import time

from sqlalchemy.orm import Session

from backend.database import repository as repo
from backend.database.repository import AccessDeniedError, UserContext

VALID_SEVERITIES = {"P1", "P2", "P3"}
CONFIRMATION_TTL_SECONDS = 600
_PENDING_ESCALATIONS: dict[str, dict[str, object]] = {}


def prepare_escalation(
    db: Session,
    ticket_id: str,
    severity: str,
    reason: str,
    user_context: UserContext,
) -> dict:
    """Prepares (does not execute) an escalation. Returns exactly what
    will happen so the frontend can render it and ask for confirmation.
    """
    try:
        ticket = repo.get_ticket(db, ticket_id, user_context)
    except AccessDeniedError as e:
        return {"ok": False, "error": "access_denied", "message": str(e)}
    if ticket is None:
        return {"ok": False, "error": "not_found", "message": f"Ticket {ticket_id} not found."}
    if severity not in VALID_SEVERITIES:
        return {"ok": False, "error": "invalid_input", "message": "Severity must be P1, P2, or P3."}

    confirmation_token = secrets.token_urlsafe(32)
    _PENDING_ESCALATIONS[confirmation_token] = {
        "user_id": user_context.user_id,
        "ticket_id": ticket_id,
        "severity": severity,
        "reason": reason,
        "expires_at": time.monotonic() + CONFIRMATION_TTL_SECONDS,
    }
    action = {
        "action_type": "create_escalation",
        "ticket_id": ticket_id,
        "account_id": ticket.account_id,
        "severity": severity,
        "reason": reason,
        "confirmation_token": confirmation_token,
    }
    return {
        "ok": True,
        "status": "PENDING_CONFIRMATION",
        "action": action,
        "summary": (
            f"I can create a {severity} escalation for {ticket_id} "
            f"({ticket.subject}). Reason: {reason}. Shall I go ahead?"
        ),
    }


def execute_escalation(
    db: Session,
    ticket_id: str,
    severity: str,
    reason: str,
    user_context: UserContext,
) -> dict:
    """Executes a previously-confirmed escalation. Re-validates permissions
    and conditions before writing anything (the ticket must still exist and
    still be accessible to this user -- state may have changed between
    prepare and confirm).
    """
    try:
        ticket = repo.get_ticket(db, ticket_id, user_context)
    except AccessDeniedError as e:
        return {"ok": False, "error": "access_denied", "message": str(e)}
    if ticket is None:
        return {"ok": False, "error": "not_found", "message": f"Ticket {ticket_id} not found."}
    if severity not in VALID_SEVERITIES:
        return {"ok": False, "error": "invalid_input", "message": "Severity must be P1, P2, or P3."}

    escalation_id = "ESC-" + "".join(random.choices(string.digits, k=4))
    ref_time = repo.get_dataset_reference_time(db)

    result = {
        "escalation_id": escalation_id,
        "ticket_id": ticket_id,
        "severity": severity,
        "reason": reason,
        "status": "created",
        "created_at": ref_time.isoformat(),
    }

    import json
    repo.record_action(
        db,
        action_type="create_escalation",
        account_id=ticket.account_id,
        target_id=ticket_id,
        requested_by=user_context.user_id,
        payload_json=json.dumps({"severity": severity, "reason": reason}),
        result_json=json.dumps(result),
        status="EXECUTED",
        created_at=ref_time,
    )

    return {
        "ok": True,
        "status": "EXECUTED",
        "result": result,
        "message": f"Escalation {escalation_id} created for {ticket_id}.",
    }


def consume_pending_escalation(
    confirmation_token: str,
    ticket_id: str,
    severity: str,
    reason: str,
    user_context: UserContext,
) -> bool:
    pending = _PENDING_ESCALATIONS.get(confirmation_token)
    valid = bool(
        pending
        and float(pending["expires_at"]) > time.monotonic()
        and pending["user_id"] == user_context.user_id
        and pending["ticket_id"] == ticket_id
        and pending["severity"] == severity
        and pending["reason"] == reason
    )
    if valid:
        _PENDING_ESCALATIONS.pop(confirmation_token, None)
    return valid
