"""
Mock authentication, appropriate for an assessment demo.

CRITICAL: the frontend sends only an opaque session token. The server
resolves that token to a UserContext (role + account_id) from a
server-side session store. The frontend never sends -- and the backend
never trusts -- a client-supplied account_id for authorization purposes.
"""
from __future__ import annotations

import secrets
from dataclasses import dataclass

from fastapi import Header, HTTPException

from backend.database.repository import UserContext

# Demo users, keyed by user_id. In a real system this would be a users table
# with real credential verification; out of scope for this assessment.
DEMO_USERS = {
    "cust_northstar": UserContext(user_id="cust_northstar", role="customer", account_id="ACCT-001", display_name="Northstar Logistics"),
    "cust_lumenworks": UserContext(user_id="cust_lumenworks", role="customer", account_id="ACCT-002", display_name="LumenWorks"),
    "cust_beacon": UserContext(user_id="cust_beacon", role="customer", account_id="ACCT-003", display_name="Beacon Retail"),
    "cust_axis": UserContext(user_id="cust_axis", role="customer", account_id="ACCT-004", display_name="Axis Labs"),
    "internal_ops": UserContext(user_id="internal_ops", role="internal", account_id=None, display_name="ParcelPilot Ops"),
}

# token -> UserContext, server-side only.
_SESSIONS: dict[str, UserContext] = {}


def login(user_id: str) -> tuple[str, UserContext]:
    if user_id not in DEMO_USERS:
        raise HTTPException(status_code=401, detail="Unknown demo user.")
    token = secrets.token_urlsafe(24)
    ctx = DEMO_USERS[user_id]
    _SESSIONS[token] = ctx
    return token, ctx


def resolve_session(authorization: str | None = Header(default=None)) -> UserContext:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid Authorization header.")
    token = authorization.removeprefix("Bearer ").strip()
    ctx = _SESSIONS.get(token)
    if ctx is None:
        raise HTTPException(status_code=401, detail="Invalid or expired session.")
    return ctx
