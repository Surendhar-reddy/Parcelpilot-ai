"""
Repository layer.

THIS is the enforcement point for access control -- not the frontend,
not the system prompt. Every function that returns account/order/ticket
data requires a UserContext and checks it before returning anything.

role == "customer"  -> may only access rows for user_context.account_id
role == "internal"  -> may access all accounts (support/ops staff)
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from backend.database.models import Account, Order, Ticket, DatasetMeta, ActionAudit


class AccessDeniedError(Exception):
    pass


@dataclass(frozen=True)
class UserContext:
    user_id: str
    role: str            # "customer" | "internal"
    account_id: Optional[str]  # required for role == "customer"; None for internal
    display_name: str = ""


def _check_account_access(user_context: UserContext, account_id: str) -> None:
    if user_context.role == "internal":
        return
    if user_context.role == "customer" and user_context.account_id == account_id:
        return
    raise AccessDeniedError(
        f"User {user_context.user_id} (role={user_context.role}) is not authorized "
        f"to access data for account {account_id}."
    )


# ---------- Accounts ----------

def get_account(db: Session, account_id: str, user_context: UserContext) -> Optional[Account]:
    _check_account_access(user_context, account_id)
    return db.get(Account, account_id)


def list_accounts(db: Session, user_context: UserContext) -> list[Account]:
    if user_context.role != "internal":
        raise AccessDeniedError("Only internal users may list all accounts.")
    return db.query(Account).all()


# ---------- Orders ----------

def get_order(db: Session, order_id: str, user_context: UserContext) -> Optional[Order]:
    order = db.get(Order, order_id)
    if order is None:
        return None
    _check_account_access(user_context, order.account_id)
    return order


def get_account_orders(db: Session, account_id: str, user_context: UserContext) -> list[Order]:
    _check_account_access(user_context, account_id)
    return db.query(Order).filter(Order.account_id == account_id).all()


def list_all_orders(db: Session, user_context: UserContext) -> list[Order]:
    if user_context.role != "internal":
        raise AccessDeniedError("Only internal users may list all orders.")
    return db.query(Order).all()


# ---------- Tickets ----------

def get_ticket(db: Session, ticket_id: str, user_context: UserContext) -> Optional[Ticket]:
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        return None
    _check_account_access(user_context, ticket.account_id)
    return ticket


def get_open_tickets(db: Session, account_id: str, user_context: UserContext) -> list[Ticket]:
    _check_account_access(user_context, account_id)
    return (
        db.query(Ticket)
        .filter(Ticket.account_id == account_id, Ticket.status == "open")
        .all()
    )


def get_account_tickets(db: Session, account_id: str, user_context: UserContext) -> list[Ticket]:
    _check_account_access(user_context, account_id)
    return db.query(Ticket).filter(Ticket.account_id == account_id).all()


def list_all_tickets(db: Session, user_context: UserContext) -> list[Ticket]:
    if user_context.role != "internal":
        raise AccessDeniedError("Only internal users may list all tickets.")
    return db.query(Ticket).all()


# ---------- Dataset meta / reference time ----------

def get_dataset_reference_time(db: Session) -> datetime:
    row = db.get(DatasetMeta, "snapshot_datetime")
    if row is None:
        raise RuntimeError(
            "Dataset reference time not found in dataset_meta. Run ingestion first."
        )
    return datetime.fromisoformat(row.value)


def get_dataset_meta(db: Session, key: str) -> Optional[str]:
    row = db.get(DatasetMeta, key)
    return row.value if row else None


# ---------- Action audit ----------

def record_action(
    db: Session,
    *,
    action_type: str,
    account_id: str,
    target_id: Optional[str],
    requested_by: str,
    payload_json: str,
    result_json: str,
    status: str,
    created_at: datetime,
) -> ActionAudit:
    audit = ActionAudit(
        action_type=action_type,
        account_id=account_id,
        target_id=target_id,
        requested_by=requested_by,
        payload_json=payload_json,
        result_json=result_json,
        status=status,
        created_at=created_at,
    )
    db.add(audit)
    db.commit()
    db.refresh(audit)
    return audit
