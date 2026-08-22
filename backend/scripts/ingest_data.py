"""
Ingests ParcelPilot_Assessment_Data.xlsx into SQLite.

- Reads all sheets (README, accounts, orders, tickets) as-is.
- Does NOT invent fields; preserves the workbook schema exactly.
- Extracts the dataset snapshot/reference time from the README sheet and
  stores it in dataset_meta -- this is the reference time used for every
  time-based calculation in the app, never the real system clock.
- Validates expected row counts (accounts=4, orders=6, tickets=7) and
  raises if they don't match, so a bad data pack fails loudly at ingest
  time rather than silently producing wrong answers later.

Run:
    python -m backend.scripts.ingest_data
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # repo root

from backend.config import settings
from backend.database.models import Account, Order, Ticket, DatasetMeta
from backend.database.session import SessionLocal, init_db

EXPECTED_COUNTS = {"accounts": 4, "orders": 6, "tickets": 7}


def _parse_dt(value):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, str) and not value.strip():
        return None
    return pd.to_datetime(value).to_pydatetime()


def _parse_bool(value):
    if isinstance(value, bool):
        return value
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    return bool(value)


def _clean(value):
    if isinstance(value, float) and pd.isna(value):
        return None
    return value


def parse_readme(xlsx_path: Path) -> dict:
    df = pd.read_excel(xlsx_path, sheet_name="README", header=None)
    meta = {}
    for _, row in df.iterrows():
        key, val = row[0], row[1]
        if pd.isna(key):
            continue
        meta[str(key).strip()] = None if pd.isna(val) else str(val).strip()
    return meta


def parse_snapshot_datetime(raw: str) -> datetime:
    """'2026-08-16 11:00 Asia/Kolkata' -> naive datetime, tz label stored separately.

    We keep this naive (Asia/Kolkata wall-clock time) because every timestamp
    in the orders/tickets sheets is also a naive Asia/Kolkata wall-clock time.
    Comparing naive-to-naive within a single consistent timezone convention
    is simpler and less error-prone for this assessment than mixing
    timezone-aware and naive values.
    """
    parts = raw.split()
    dt_str = " ".join(parts[:2])  # "2026-08-16 11:00"
    return datetime.fromisoformat(dt_str)


def run_ingestion(drop: bool = True) -> dict:
    xlsx_path = settings.resolved_candidate_data_dir / "ParcelPilot_Assessment_Data.xlsx"
    if not xlsx_path.exists():
        raise FileNotFoundError(f"Workbook not found at {xlsx_path}")

    readme = parse_readme(xlsx_path)
    snapshot_raw = readme.get("Dataset snapshot")
    if not snapshot_raw:
        raise RuntimeError("README sheet missing 'Dataset snapshot' row.")
    snapshot_dt = parse_snapshot_datetime(snapshot_raw)
    currency = readme.get("Currency", "INR")

    accounts_df = pd.read_excel(xlsx_path, sheet_name="accounts")
    orders_df = pd.read_excel(xlsx_path, sheet_name="orders")
    tickets_df = pd.read_excel(xlsx_path, sheet_name="tickets")

    counts = {
        "accounts": len(accounts_df),
        "orders": len(orders_df),
        "tickets": len(tickets_df),
    }
    for sheet, expected in EXPECTED_COUNTS.items():
        if counts[sheet] != expected:
            raise RuntimeError(
                f"Row count mismatch for '{sheet}': expected {expected}, got {counts[sheet]}. "
                f"Refusing to ingest -- verify the data pack."
            )

    init_db(drop=drop)
    db = SessionLocal()
    try:
        for _, r in accounts_df.iterrows():
            db.add(Account(
                account_id=r["account_id"],
                account_name=r["account_name"],
                plan=r["plan"],
                status=r["status"],
                csm=_clean(r.get("csm")),
                contract_file=_clean(r.get("contract_file")),
                premium_support=bool(_parse_bool(r.get("premium_support"))),
                notes=_clean(r.get("notes")),
            ))

        for _, r in orders_df.iterrows():
            db.add(Order(
                order_id=r["order_id"],
                account_id=r["account_id"],
                carrier=r["carrier"],
                status=r["status"],
                booked_at=_parse_dt(r.get("booked_at")),
                pickup_window_start=_parse_dt(r.get("pickup_window_start")),
                pickup_window_end=_parse_dt(r.get("pickup_window_end")),
                pickup_actual_at=_parse_dt(r.get("pickup_actual_at")),
                shipment_fee_inr=_clean(r.get("shipment_fee_inr")),
                carrier_fault=_parse_bool(r.get("carrier_fault")),
                customer_fault=_parse_bool(r.get("customer_fault")),
                cancellation_requested_at=_parse_dt(r.get("cancellation_requested_at")),
                notes=_clean(r.get("notes")),
            ))

        for _, r in tickets_df.iterrows():
            db.add(Ticket(
                ticket_id=r["ticket_id"],
                account_id=r["account_id"],
                created_at=_parse_dt(r.get("created_at")),
                status=r["status"],
                subject=_clean(r.get("subject")),
                description=_clean(r.get("description")),
                channel=_clean(r.get("channel")),
                assigned_to=_clean(r.get("assigned_to")),
                last_customer_message_at=_parse_dt(r.get("last_customer_message_at")),
                historical_resolution=_clean(r.get("historical_resolution")),
            ))

        db.add(DatasetMeta(key="snapshot_datetime", value=snapshot_dt.isoformat()))
        db.add(DatasetMeta(key="snapshot_raw", value=snapshot_raw))
        db.add(DatasetMeta(key="currency", value=currency))
        db.commit()
    finally:
        db.close()

    return {"counts": counts, "snapshot_datetime": snapshot_dt.isoformat(), "currency": currency}


if __name__ == "__main__":
    result = run_ingestion(drop=True)
    print("Structured data ingestion complete.")
    print(f"  accounts: {result['counts']['accounts']}")
    print(f"  orders:   {result['counts']['orders']}")
    print(f"  tickets:  {result['counts']['tickets']}")
    print(f"  dataset reference time: {result['snapshot_datetime']}")
    print(f"  currency: {result['currency']}")
