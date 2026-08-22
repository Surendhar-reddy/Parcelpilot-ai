"""
Tool 3: deterministic policy/calculation tools.

Each function: looks up operational facts (via repository, access-control
enforced) -> identifies account -> calls the deterministic calculation
engine -> attaches a reliability assessment -> returns structured evidence.
The LLM narrates this; it never computes fees/credits/SLA itself.
"""
from __future__ import annotations

from dataclasses import asdict

from sqlalchemy.orm import Session

from backend.database import repository as repo
from backend.database.repository import AccessDeniedError, UserContext
from backend.services import calculations as calc
from backend.services import reliability


def calculate_cancellation_eligibility(db: Session, order_id: str, user_context: UserContext) -> dict:
    try:
        order = repo.get_order(db, order_id, user_context)
    except AccessDeniedError as e:
        return {"ok": False, "error": "access_denied", "message": str(e)}
    if order is None:
        return {"ok": False, "error": "not_found", "message": f"Order {order_id} not found."}

    ref_time = repo.get_dataset_reference_time(db)
    result = calc.calculate_cancellation_eligibility(
        order_id=order.order_id,
        account_id=order.account_id,
        order_status=order.status,
        booked_at=order.booked_at,
        cancellation_requested_at=order.cancellation_requested_at,
        reference_time=ref_time,
    )

    rel = reliability.assess(
        has_authoritative_evidence=True,
        has_conflicting_evidence=order.account_id == calc.NORTHSTAR_ACCOUNT_ID,
        missing_critical_facts=(order.status == "BOOKED" and order.booked_at is None
                                 and order.account_id != calc.NORTHSTAR_ACCOUNT_ID),
    )

    return {
        "ok": True,
        "data": {**asdict(result), "confidence": rel.confidence, "confidence_reason": rel.reason},
    }


def calculate_service_credit(db: Session, order_id: str, user_context: UserContext) -> dict:
    try:
        order = repo.get_order(db, order_id, user_context)
    except AccessDeniedError as e:
        return {"ok": False, "error": "access_denied", "message": str(e)}
    if order is None:
        return {"ok": False, "error": "not_found", "message": f"Order {order_id} not found."}

    ref_time = repo.get_dataset_reference_time(db)
    result = calc.calculate_service_credit(
        order_id=order.order_id,
        account_id=order.account_id,
        pickup_window_end=order.pickup_window_end,
        pickup_actual_at=order.pickup_actual_at,
        carrier_fault=order.carrier_fault,
        customer_fault=order.customer_fault,
        shipment_fee_inr=order.shipment_fee_inr,
        reference_time=ref_time,
    )

    rel = reliability.assess(
        has_authoritative_evidence=True,
        has_conflicting_evidence=order.account_id == calc.LUMENWORKS_ACCOUNT_ID,
        missing_critical_facts=bool(result.missing_facts),
        requires_manager_approval=result.requires_manager_approval,
    )

    return {
        "ok": True,
        "data": {**asdict(result), "confidence": rel.confidence, "confidence_reason": rel.reason},
    }


def evaluate_sla(db: Session, ticket_id: str, user_context: UserContext) -> dict:
    try:
        ticket = repo.get_ticket(db, ticket_id, user_context)
    except AccessDeniedError as e:
        return {"ok": False, "error": "access_denied", "message": str(e)}
    if ticket is None:
        return {"ok": False, "error": "not_found", "message": f"Ticket {ticket_id} not found."}

    try:
        account = repo.get_account(db, ticket.account_id, user_context)
    except AccessDeniedError as e:
        return {"ok": False, "error": "access_denied", "message": str(e)}

    ref_time = repo.get_dataset_reference_time(db)
    severity = calc.classify_severity(ticket.subject or "", ticket.description or "")

    result = calc.evaluate_sla(
        ticket_id=ticket.ticket_id,
        account_id=ticket.account_id,
        plan=account.plan,
        severity=severity,
        created_at=ticket.created_at,
        reference_time=ref_time,
    )

    rel = reliability.assess(
        has_authoritative_evidence=True,
        has_conflicting_evidence=ticket.account_id in (calc.NORTHSTAR_ACCOUNT_ID, calc.LUMENWORKS_ACCOUNT_ID),
        missing_critical_facts=ticket.created_at is None,
    )

    return {
        "ok": True,
        "data": {
            **asdict(result),
            "classified_severity": severity,
            "severity_classification_note": (
                "Severity was heuristically classified from the ticket subject/description per "
                "Support Policy v3 §2 definitions; confirm with the user before treating as final for an action."
            ),
            "confidence": rel.confidence,
            "confidence_reason": rel.reason,
        },
    }


def check_bulk_upload_entitlement(db: Session, account_id: str, row_count: int, user_context: UserContext) -> dict:
    try:
        account = repo.get_account(db, account_id, user_context)
    except AccessDeniedError as e:
        return {"ok": False, "error": "access_denied", "message": str(e)}
    if account is None:
        return {"ok": False, "error": "not_found", "message": f"Account {account_id} not found."}

    result = calc.check_bulk_upload_entitlement(account.plan, row_count)
    return {"ok": True, "data": result}


def check_pickup_webhook_delay(
    db: Session,
    order_id: str,
    user_context: UserContext,
    customer_reported_pickup_minutes_ago: float | None = None,
) -> dict:
    """customer_reported_pickup_minutes_ago lets the agent pass a
    customer-reported pickup time (e.g. "driver collected it ~10 minutes
    ago" from a ticket description) when the order record's
    pickup_actual_at is still None -- which is expected, since the whole
    point of KI-211 is that the system hasn't recorded confirmation yet.
    Structured order data (pickup_actual_at) takes precedence if present.
    """
    try:
        order = repo.get_order(db, order_id, user_context)
    except AccessDeniedError as e:
        return {"ok": False, "error": "access_denied", "message": str(e)}
    if order is None:
        return {"ok": False, "error": "not_found", "message": f"Order {order_id} not found."}

    ref_time = repo.get_dataset_reference_time(db)

    reported_at = order.pickup_actual_at
    if reported_at is None and customer_reported_pickup_minutes_ago is not None:
        from datetime import timedelta
        reported_at = ref_time - timedelta(minutes=customer_reported_pickup_minutes_ago)

    result = calc.check_pickup_webhook_delay(
        carrier=order.carrier,
        order_status=order.status,
        pickup_actual_or_reported_at=reported_at,
        reference_time=ref_time,
    )
    return {"ok": True, "data": result}
