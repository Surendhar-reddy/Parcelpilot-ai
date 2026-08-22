"""
Tool 2: structured data lookup.

All functions require a UserContext and go through the repository layer,
which enforces access control. These tools never bypass repository.py.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from backend.database import repository as repo
from backend.database.models import Account, Order, Ticket
from backend.database.repository import AccessDeniedError, UserContext


def _account_to_dict(a: Account) -> dict:
    return {
        "account_id": a.account_id,
        "account_name": a.account_name,
        "plan": a.plan,
        "status": a.status,
        "csm": a.csm,
        "has_custom_agreement": a.contract_file is not None,
        "premium_support": a.premium_support,
        "notes": a.notes,
    }


def _order_to_dict(o: Order) -> dict:
    return {
        "order_id": o.order_id,
        "account_id": o.account_id,
        "carrier": o.carrier,
        "status": o.status,
        "booked_at": o.booked_at.isoformat() if o.booked_at else None,
        "pickup_window_start": o.pickup_window_start.isoformat() if o.pickup_window_start else None,
        "pickup_window_end": o.pickup_window_end.isoformat() if o.pickup_window_end else None,
        "pickup_actual_at": o.pickup_actual_at.isoformat() if o.pickup_actual_at else None,
        "shipment_fee_inr": o.shipment_fee_inr,
        "carrier_fault": o.carrier_fault,
        "customer_fault": o.customer_fault,
        "cancellation_requested_at": o.cancellation_requested_at.isoformat() if o.cancellation_requested_at else None,
        "notes": o.notes,
    }


def _ticket_to_dict(t: Ticket, include_historical: bool = True) -> dict:
    d = {
        "ticket_id": t.ticket_id,
        "account_id": t.account_id,
        "created_at": t.created_at.isoformat() if t.created_at else None,
        "status": t.status,
        "subject": t.subject,
        "description": t.description,
        "channel": t.channel,
        "assigned_to": t.assigned_to,
        "last_customer_message_at": t.last_customer_message_at.isoformat() if t.last_customer_message_at else None,
    }
    if include_historical and t.historical_resolution:
        d["historical_resolution"] = t.historical_resolution
        d["historical_resolution_warning"] = (
            "This is a past resolution note. It is CONTEXT ONLY and may be incorrect. "
            "It must not be treated as current policy."
        )
    return d


def get_account(db: Session, account_id: str, user_context: UserContext) -> dict:
    try:
        acc = repo.get_account(db, account_id, user_context)
    except AccessDeniedError as e:
        return {"ok": False, "error": "access_denied", "message": str(e)}
    if acc is None:
        return {"ok": False, "error": "not_found", "message": f"Account {account_id} not found."}
    return {"ok": True, "data": _account_to_dict(acc)}


def get_order(db: Session, order_id: str, user_context: UserContext) -> dict:
    try:
        order = repo.get_order(db, order_id, user_context)
    except AccessDeniedError as e:
        return {"ok": False, "error": "access_denied", "message": str(e)}
    if order is None:
        return {"ok": False, "error": "not_found", "message": f"Order {order_id} not found."}
    return {"ok": True, "data": _order_to_dict(order)}


def get_account_orders(db: Session, account_id: str, user_context: UserContext) -> dict:
    try:
        orders = repo.get_account_orders(db, account_id, user_context)
    except AccessDeniedError as e:
        return {"ok": False, "error": "access_denied", "message": str(e)}
    return {"ok": True, "data": [_order_to_dict(o) for o in orders]}


def get_ticket(db: Session, ticket_id: str, user_context: UserContext) -> dict:
    try:
        ticket = repo.get_ticket(db, ticket_id, user_context)
    except AccessDeniedError as e:
        return {"ok": False, "error": "access_denied", "message": str(e)}
    if ticket is None:
        return {"ok": False, "error": "not_found", "message": f"Ticket {ticket_id} not found."}
    return {"ok": True, "data": _ticket_to_dict(ticket)}


def get_open_tickets(db: Session, account_id: str, user_context: UserContext) -> dict:
    try:
        tickets = repo.get_open_tickets(db, account_id, user_context)
    except AccessDeniedError as e:
        return {"ok": False, "error": "access_denied", "message": str(e)}
    return {"ok": True, "data": [_ticket_to_dict(t) for t in tickets]}


def get_account_tickets(db: Session, account_id: str, user_context: UserContext) -> dict:
    try:
        tickets = repo.get_account_tickets(db, account_id, user_context)
    except AccessDeniedError as e:
        return {"ok": False, "error": "access_denied", "message": str(e)}
    return {"ok": True, "data": [_ticket_to_dict(t) for t in tickets]}
