"""
SQLAlchemy models.

These mirror the ACTUAL workbook schema from ParcelPilot_Assessment_Data.xlsx.
No invented fields (no balance, tier, items_count, ticket.order_id, etc.)
Only fields explicitly documented as derived application fields are added,
and are clearly marked as such below.
"""
from __future__ import annotations

from sqlalchemy import (
    Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text,
)
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


class Account(Base):
    __tablename__ = "accounts"

    account_id = Column(String, primary_key=True)
    account_name = Column(String, nullable=False)
    plan = Column(String, nullable=False)
    status = Column(String, nullable=False)
    csm = Column(String, nullable=True)
    contract_file = Column(String, nullable=True)  # filename in candidate_data, or NULL
    premium_support = Column(Boolean, nullable=False, default=False)
    notes = Column(Text, nullable=True)

    orders = relationship("Order", back_populates="account")
    tickets = relationship("Ticket", back_populates="account")


class Order(Base):
    __tablename__ = "orders"

    order_id = Column(String, primary_key=True)
    account_id = Column(String, ForeignKey("accounts.account_id"), nullable=False)
    carrier = Column(String, nullable=False)
    status = Column(String, nullable=False)  # DRAFT / BOOKED / PICKED_UP / DELIVERED
    booked_at = Column(DateTime, nullable=True)
    pickup_window_start = Column(DateTime, nullable=True)
    pickup_window_end = Column(DateTime, nullable=True)
    pickup_actual_at = Column(DateTime, nullable=True)
    shipment_fee_inr = Column(Float, nullable=True)
    carrier_fault = Column(Boolean, nullable=True)
    customer_fault = Column(Boolean, nullable=True)
    cancellation_requested_at = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)

    account = relationship("Account", back_populates="orders")


class Ticket(Base):
    __tablename__ = "tickets"

    ticket_id = Column(String, primary_key=True)
    account_id = Column(String, ForeignKey("accounts.account_id"), nullable=False)
    created_at = Column(DateTime, nullable=True)
    status = Column(String, nullable=False)  # open / closed
    subject = Column(String, nullable=True)
    description = Column(Text, nullable=True)
    channel = Column(String, nullable=True)
    assigned_to = Column(String, nullable=True)
    last_customer_message_at = Column(DateTime, nullable=True)
    # Historical resolution text. IMPORTANT: this is CONTEXT ONLY and may be
    # incorrect. It must never be treated as authoritative current policy.
    historical_resolution = Column(Text, nullable=True)

    account = relationship("Account", back_populates="tickets")


class DatasetMeta(Base):
    """Key/value store for dataset-level metadata read from the README sheet,
    e.g. the dataset snapshot/reference time and currency. This table is the
    single source of truth for "now" in all business calculations -- the
    real system clock (datetime.now()) must never be used for assessment
    scenario evaluation.
    """
    __tablename__ = "dataset_meta"

    key = Column(String, primary_key=True)
    value = Column(String, nullable=False)


class ActionAudit(Base):
    """Audit log of every state-changing action the agent executes.
    Derived/application table -- not part of the original workbook, but
    explicitly required by the assessment's action-confirmation flow.
    """
    __tablename__ = "action_audit"

    id = Column(Integer, primary_key=True, autoincrement=True)
    action_type = Column(String, nullable=False)       # e.g. "create_escalation"
    account_id = Column(String, nullable=False)
    target_id = Column(String, nullable=True)          # ticket_id / order_id
    requested_by = Column(String, nullable=True)        # user id
    payload_json = Column(Text, nullable=False)         # what was executed
    result_json = Column(Text, nullable=False)          # mocked result
    status = Column(String, nullable=False)             # EXECUTED / REJECTED
    created_at = Column(DateTime, nullable=False)
