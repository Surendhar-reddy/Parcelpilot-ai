"""
Deterministic policy/calculation engine.

Every constant below is transcribed directly from the supplied candidate
data pack (cited in each function's docstring). The LLM never performs
these calculations -- it only narrates the structured result returned
here. This satisfies the assessment's requirement that money/policy
outcomes be deterministic Python, not LLM arithmetic or LLM policy
interpretation.

All "now" comparisons use the dataset reference time (from dataset_meta),
passed in by the caller -- never datetime.now().
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

# ---------------------------------------------------------------------------
# Constants transcribed from source documents
# ---------------------------------------------------------------------------

# Cancellation & Service Credit SOP v4, section 1 (default rule, all accounts
# unless a customer agreement overrides it):
SOP_FREE_CANCELLATION_WINDOW_MINUTES = 30
SOP_LATE_CANCELLATION_FEE_INR = 250.0

# Cancellation & Service Credit SOP v4, section 2 (default failed-pickup credit):
SOP_DEFAULT_DELAY_THRESHOLD_HOURS = 2
SOP_DEFAULT_CREDIT_CAP_INR = 500.0
SOP_DEFAULT_CREDIT_PCT_OF_FEE = 0.10

# Cancellation & Service Credit SOP v4, section 3:
SOP_MANAGER_APPROVAL_THRESHOLD_INR = 1000.0

# Northstar Logistics Enterprise Agreement, section 2:
# "Northstar may cancel any BOOKED shipment before pickup with no
#  cancellation fee, regardless of how long ago the shipment was booked."
NORTHSTAR_ACCOUNT_ID = "ACCT-001"
NORTHSTAR_WAIVES_CANCELLATION_FEE_IF_NOT_PICKED_UP = True

# Northstar Logistics Enterprise Agreement, section 3:
NORTHSTAR_MONTHLY_CREDIT_CAP_INR = 5000.0

# LumenWorks Service Agreement, section 3:
# "If a pickup is more than 4 hours past the end of the scheduled pickup
#  window, the carrier is at fault, and the customer is not at fault,
#  LumenWorks receives a fixed INR 300 service credit. This clause
#  replaces the default failed-pickup credit amount and timing threshold."
LUMENWORKS_ACCOUNT_ID = "ACCT-002"
LUMENWORKS_DELAY_THRESHOLD_HOURS = 4
LUMENWORKS_FIXED_CREDIT_INR = 300.0

# Support Policy v3, section 3 (default first-response targets, minutes/hours
# normalized; "business hours/days" are treated as elapsed wall-clock hours
# for this assessment's synthetic same-day scenarios, documented as a
# simplification in ARCHITECTURE.md / known limitations):
DEFAULT_SLA_TARGETS = {
    # plan: {severity: minutes}
    "Enterprise": {"P1": 30, "P2": 120, "P3": 24 * 60},
    "Growth": {"P1": 120, "P2": 240, "P3": 2 * 24 * 60},
    "Standard": {"P1": 240, "P2": 24 * 60, "P3": 2 * 24 * 60},
}

# Northstar Enterprise Agreement, section 1 (overrides Support Policy v3 defaults):
NORTHSTAR_SLA_TARGETS_MINUTES = {"P1": 15, "P2": 60, "P3": 8 * 60}

# LumenWorks Service Agreement, section 1 (overrides Support Policy v3 defaults):
LUMENWORKS_SLA_TARGETS_MINUTES = {"P1": 120, "P2": 240, "P3": 2 * 24 * 60}

# Product Operations Guide, section 1:
BULK_UPLOAD_ROW_LIMIT = 5000
BULK_UPLOAD_ELIGIBLE_PLANS = {"Growth", "Enterprise"}

# Product Operations Guide, KI-208 (known issue, not a plan limit):
KI208_FAILURE_THRESHOLD_ROWS = 3000

# Product Operations Guide, KI-211 (SwiftShip pickup webhook delay):
KI211_CARRIER = "SwiftShip"
KI211_WEBHOOK_DELAY_MINUTES = 20

# Support Policy v3, section 2 (severity definitions used for classification hints):
P1_KEYWORDS = ["outage", "all shipment creation", "security", "credential", "breach", "exposure"]


# ---------------------------------------------------------------------------
# Result types
# ---------------------------------------------------------------------------

@dataclass
class CancellationResult:
    order_id: str
    account_id: str
    order_status: str
    eligible: bool
    fee_inr: float
    rule_applied: str
    source_documents: list[str]
    requires_manager_approval: bool = False
    notes: str = ""


@dataclass
class ServiceCreditResult:
    order_id: str
    account_id: str
    eligible: bool
    credit_amount_inr: float
    rule_applied: str
    source_documents: list[str]
    requires_manager_approval: bool = False
    missing_facts: list[str] = field(default_factory=list)
    notes: str = ""


@dataclass
class SLAResult:
    ticket_id: str
    account_id: str
    severity: str
    target_minutes: int
    elapsed_minutes: int
    breached: bool
    rule_applied: str
    source_documents: list[str]


# ---------------------------------------------------------------------------
# Cancellation eligibility
# ---------------------------------------------------------------------------

def calculate_cancellation_eligibility(
    *,
    order_id: str,
    account_id: str,
    order_status: str,
    booked_at: Optional[datetime],
    cancellation_requested_at: Optional[datetime],
    reference_time: datetime,
) -> CancellationResult:
    """Cancellation & Service Credit SOP v4, section 1, with Northstar's
    Enterprise Agreement section 2 override applied when account_id matches.
    """
    request_time = cancellation_requested_at or reference_time

    if order_status == "DELIVERED":
        return CancellationResult(
            order_id=order_id, account_id=account_id, order_status=order_status,
            eligible=False, fee_inr=0.0,
            rule_applied="SOP v4 §1: DELIVERED orders cannot be cancelled.",
            source_documents=["Cancellation & Service Credit SOP v4"],
        )

    if order_status == "PICKED_UP":
        return CancellationResult(
            order_id=order_id, account_id=account_id, order_status=order_status,
            eligible=False, fee_inr=0.0,
            rule_applied="SOP v4 §1: PICKED_UP orders cannot be cancelled; use return-to-origin workflow instead.",
            source_documents=["Cancellation & Service Credit SOP v4"],
            notes="Return-to-origin applies once picked up, per both the SOP and the Northstar agreement §2.",
        )

    if order_status == "DRAFT":
        return CancellationResult(
            order_id=order_id, account_id=account_id, order_status=order_status,
            eligible=True, fee_inr=0.0,
            rule_applied="SOP v4 §1: DRAFT orders may be cancelled with no fee.",
            source_documents=["Cancellation & Service Credit SOP v4"],
        )

    if order_status != "BOOKED":
        return CancellationResult(
            order_id=order_id, account_id=account_id, order_status=order_status,
            eligible=False, fee_inr=0.0,
            rule_applied=f"No defined cancellation rule for order status '{order_status}'.",
            source_documents=["Cancellation & Service Credit SOP v4"],
            notes="Escalate: unrecognized order status.",
        )

    # order_status == "BOOKED", not yet PICKED_UP
    if account_id == NORTHSTAR_ACCOUNT_ID and NORTHSTAR_WAIVES_CANCELLATION_FEE_IF_NOT_PICKED_UP:
        return CancellationResult(
            order_id=order_id, account_id=account_id, order_status=order_status,
            eligible=True, fee_inr=0.0,
            rule_applied=(
                "Northstar Enterprise Agreement §2 overrides SOP v4 §1: Northstar may cancel any "
                "BOOKED shipment before pickup with NO cancellation fee, regardless of elapsed time."
            ),
            source_documents=[
                "Northstar Logistics Enterprise Agreement",
                "Cancellation & Service Credit SOP v4 (superseded for this account/topic)",
            ],
        )

    if booked_at is None:
        return CancellationResult(
            order_id=order_id, account_id=account_id, order_status=order_status,
            eligible=True, fee_inr=SOP_LATE_CANCELLATION_FEE_INR,
            rule_applied="SOP v4 §1 applies but booked_at is missing; cannot verify the 30-minute free window.",
            source_documents=["Cancellation & Service Credit SOP v4"],
            notes="Escalate: missing booked_at timestamp.",
        )

    elapsed_minutes = (request_time - booked_at).total_seconds() / 60.0
    if elapsed_minutes <= SOP_FREE_CANCELLATION_WINDOW_MINUTES:
        return CancellationResult(
            order_id=order_id, account_id=account_id, order_status=order_status,
            eligible=True, fee_inr=0.0,
            rule_applied=(
                f"SOP v4 §1: cancellation requested {elapsed_minutes:.0f} min after booking, "
                f"within the {SOP_FREE_CANCELLATION_WINDOW_MINUTES}-min free window."
            ),
            source_documents=["Cancellation & Service Credit SOP v4"],
        )

    return CancellationResult(
        order_id=order_id, account_id=account_id, order_status=order_status,
        eligible=True, fee_inr=SOP_LATE_CANCELLATION_FEE_INR,
        rule_applied=(
            f"SOP v4 §1: cancellation requested {elapsed_minutes:.0f} min after booking, past the "
            f"{SOP_FREE_CANCELLATION_WINDOW_MINUTES}-min free window; INR {SOP_LATE_CANCELLATION_FEE_INR:.0f} fee applies "
            f"(no customer agreement waives this fee for this account)."
        ),
        source_documents=["Cancellation & Service Credit SOP v4"],
    )


# ---------------------------------------------------------------------------
# Service credit
# ---------------------------------------------------------------------------

def calculate_service_credit(
    *,
    order_id: str,
    account_id: str,
    pickup_window_end: Optional[datetime],
    pickup_actual_at: Optional[datetime],
    carrier_fault: Optional[bool],
    customer_fault: Optional[bool],
    shipment_fee_inr: Optional[float],
    reference_time: datetime,
) -> ServiceCreditResult:
    """Cancellation & Service Credit SOP v4, section 2, with LumenWorks'
    Service Agreement section 3 override applied when account_id matches.
    """
    missing = []
    if carrier_fault is None:
        missing.append("carrier_fault")
    if customer_fault is None:
        missing.append("customer_fault")
    if pickup_window_end is None:
        missing.append("pickup_window_end")

    if missing:
        return ServiceCreditResult(
            order_id=order_id, account_id=account_id, eligible=False, credit_amount_inr=0.0,
            rule_applied="SOP v4 §3: do not promise a credit when carrier fault, pickup timing, or customer fault is unknown.",
            source_documents=["Cancellation & Service Credit SOP v4"],
            missing_facts=missing,
            notes="Escalate: cannot determine eligibility with missing operational facts.",
        )

    if customer_fault:
        return ServiceCreditResult(
            order_id=order_id, account_id=account_id, eligible=False, credit_amount_inr=0.0,
            rule_applied="SOP v4 §2: customer-caused issue disqualifies the order from a failed-pickup credit.",
            source_documents=["Cancellation & Service Credit SOP v4"],
        )

    if not carrier_fault:
        return ServiceCreditResult(
            order_id=order_id, account_id=account_id, eligible=False, credit_amount_inr=0.0,
            rule_applied="SOP v4 §2: carrier is not at fault, so no failed-pickup credit applies.",
            source_documents=["Cancellation & Service Credit SOP v4"],
        )

    # Determine "now" for the delay calc: pickup_actual_at if it happened,
    # otherwise the dataset reference time (pickup still outstanding).
    check_time = pickup_actual_at or reference_time
    delay_hours = (check_time - pickup_window_end).total_seconds() / 3600.0

    if account_id == LUMENWORKS_ACCOUNT_ID:
        if delay_hours > LUMENWORKS_DELAY_THRESHOLD_HOURS:
            return ServiceCreditResult(
                order_id=order_id, account_id=account_id, eligible=True,
                credit_amount_inr=LUMENWORKS_FIXED_CREDIT_INR,
                rule_applied=(
                    f"LumenWorks Service Agreement §3 overrides SOP v4 §2: pickup is {delay_hours:.1f}h past "
                    f"the window end (> {LUMENWORKS_DELAY_THRESHOLD_HOURS}h threshold), carrier at fault, "
                    f"customer not at fault -> fixed INR {LUMENWORKS_FIXED_CREDIT_INR:.0f} credit."
                ),
                source_documents=[
                    "LumenWorks Service Agreement",
                    "Cancellation & Service Credit SOP v4 (superseded for this account/topic)",
                ],
                requires_manager_approval=LUMENWORKS_FIXED_CREDIT_INR > SOP_MANAGER_APPROVAL_THRESHOLD_INR,
            )
        return ServiceCreditResult(
            order_id=order_id, account_id=account_id, eligible=False, credit_amount_inr=0.0,
            rule_applied=(
                f"LumenWorks Service Agreement §3: pickup is {delay_hours:.1f}h past the window end, "
                f"below the {LUMENWORKS_DELAY_THRESHOLD_HOURS}h threshold required for the fixed credit."
            ),
            source_documents=["LumenWorks Service Agreement"],
        )

    # Default SOP rule (all other accounts, including Northstar unless its
    # agreement is later extended to cover this topic -- it currently is not).
    if delay_hours > SOP_DEFAULT_DELAY_THRESHOLD_HOURS:
        fee = shipment_fee_inr or 0.0
        amount = min(SOP_DEFAULT_CREDIT_CAP_INR, SOP_DEFAULT_CREDIT_PCT_OF_FEE * fee)
        return ServiceCreditResult(
            order_id=order_id, account_id=account_id, eligible=True, credit_amount_inr=round(amount, 2),
            rule_applied=(
                f"SOP v4 §2: pickup is {delay_hours:.1f}h past the window end "
                f"(> {SOP_DEFAULT_DELAY_THRESHOLD_HOURS}h), carrier at fault, customer not at fault -> "
                f"credit = lower of INR {SOP_DEFAULT_CREDIT_CAP_INR:.0f} or "
                f"{SOP_DEFAULT_CREDIT_PCT_OF_FEE*100:.0f}% of shipment fee (INR {fee:.0f}) = INR {amount:.2f}."
            ),
            source_documents=["Cancellation & Service Credit SOP v4"],
            requires_manager_approval=amount > SOP_MANAGER_APPROVAL_THRESHOLD_INR,
        )

    return ServiceCreditResult(
        order_id=order_id, account_id=account_id, eligible=False, credit_amount_inr=0.0,
        rule_applied=(
            f"SOP v4 §2: pickup is {delay_hours:.1f}h past the window end, below the "
            f"{SOP_DEFAULT_DELAY_THRESHOLD_HOURS}h threshold required for a credit."
        ),
        source_documents=["Cancellation & Service Credit SOP v4"],
    )


# ---------------------------------------------------------------------------
# SLA evaluation
# ---------------------------------------------------------------------------

def classify_severity(subject: str, description: str) -> str:
    """Heuristic P1/P2/P3 classifier based on Support Policy v3 §2
    definitions. Used only to SUGGEST a severity for evaluate_sla when
    one isn't already assigned -- final classification for an actual
    escalation should be confirmed with the user, not silently assumed.
    """
    text = f"{subject} {description}".lower()
    if any(kw in text for kw in P1_KEYWORDS):
        return "P1"
    if "unavailable" in text or "degraded" in text or "fails" in text or "fail" in text:
        return "P2"
    return "P3"


def evaluate_sla(
    *,
    ticket_id: str,
    account_id: str,
    plan: str,
    severity: str,
    created_at: datetime,
    reference_time: datetime,
) -> SLAResult:
    """Support Policy v3 §3 default targets, with Northstar/LumenWorks
    agreement §1 overrides applied when account_id matches.
    """
    if account_id == NORTHSTAR_ACCOUNT_ID:
        targets = NORTHSTAR_SLA_TARGETS_MINUTES
        source = ["Northstar Logistics Enterprise Agreement"]
        rule_note = "Northstar Enterprise Agreement §1 overrides Support Policy v3 defaults."
    elif account_id == LUMENWORKS_ACCOUNT_ID:
        targets = LUMENWORKS_SLA_TARGETS_MINUTES
        source = ["LumenWorks Service Agreement"]
        rule_note = "LumenWorks Service Agreement §1 overrides Support Policy v3 defaults."
    else:
        targets = DEFAULT_SLA_TARGETS.get(plan, DEFAULT_SLA_TARGETS["Standard"])
        source = ["Support Policy v3"]
        rule_note = f"Support Policy v3 §3 default targets for {plan} plan apply (no customer-specific override)."

    target_minutes = targets.get(severity, targets["P3"])
    elapsed_minutes = int((reference_time - created_at).total_seconds() / 60)
    breached = elapsed_minutes > target_minutes

    return SLAResult(
        ticket_id=ticket_id, account_id=account_id, severity=severity,
        target_minutes=target_minutes, elapsed_minutes=elapsed_minutes, breached=breached,
        rule_applied=f"{rule_note} {severity} target = {target_minutes} min; elapsed = {elapsed_minutes} min.",
        source_documents=source,
    )


# ---------------------------------------------------------------------------
# Known-issue-aware product checks
# ---------------------------------------------------------------------------

def check_bulk_upload_entitlement(plan: str, row_count: int) -> dict:
    """Product Operations Guide §1 (entitlement) + KI-208 (known issue).
    Distinguishes the actual product limit from a known-issue failure band.
    """
    if plan not in BULK_UPLOAD_ELIGIBLE_PLANS:
        return {
            "entitled": False,
            "explanation": f"Bulk Upload is not included on the {plan} plan.",
            "source_documents": ["Product Operations Guide and Known Issues"],
        }
    if row_count > BULK_UPLOAD_ROW_LIMIT:
        return {
            "entitled": False,
            "explanation": f"{row_count} rows exceeds the supported product limit of {BULK_UPLOAD_ROW_LIMIT} rows.",
            "source_documents": ["Product Operations Guide and Known Issues"],
        }
    if row_count > KI208_FAILURE_THRESHOLD_ROWS:
        return {
            "entitled": True,
            "known_issue": "KI-208",
            "explanation": (
                f"{row_count} rows is within the {BULK_UPLOAD_ROW_LIMIT}-row product entitlement, but KI-208 "
                f"(open, investigating) causes intermittent failures above ~{KI208_FAILURE_THRESHOLD_ROWS} rows. "
                f"This is a known issue, not a plan limit. Workaround: split the upload into files below "
                f"{KI208_FAILURE_THRESHOLD_ROWS} rows, or create shipments individually."
            ),
            "source_documents": ["Product Operations Guide and Known Issues"],
        }
    return {
        "entitled": True,
        "explanation": f"{row_count} rows is within the {BULK_UPLOAD_ROW_LIMIT}-row entitlement with no known issue at this volume.",
        "source_documents": ["Product Operations Guide and Known Issues"],
    }


def check_pickup_webhook_delay(
    carrier: str,
    order_status: str,
    pickup_actual_or_reported_at: Optional[datetime],
    reference_time: datetime,
) -> dict:
    """Product Operations Guide, KI-211: SwiftShip pickup confirmation
    webhooks can arrive up to 20 minutes late. Do not conclude a pickup
    failed while still inside that window.
    """
    if carrier != KI211_CARRIER or order_status != "BOOKED":
        return {
            "known_issue_applicable": False,
            "explanation": "KI-211 only applies to SwiftShip orders still showing BOOKED.",
            "source_documents": ["Product Operations Guide and Known Issues"],
        }

    if pickup_actual_or_reported_at is None:
        return {
            "known_issue_applicable": True,
            "within_delay_window": None,
            "explanation": (
                "Carrier/customer-reported pickup time not provided; cannot determine whether the "
                f"{KI211_WEBHOOK_DELAY_MINUTES}-minute KI-211 webhook delay window has elapsed. Verify with carrier."
            ),
            "source_documents": ["Product Operations Guide and Known Issues"],
        }

    elapsed_minutes = (reference_time - pickup_actual_or_reported_at).total_seconds() / 60.0
    within_window = elapsed_minutes <= KI211_WEBHOOK_DELAY_MINUTES

    return {
        "known_issue_applicable": True,
        "within_delay_window": within_window,
        "elapsed_minutes": round(elapsed_minutes, 1),
        "explanation": (
            f"{elapsed_minutes:.0f} minutes since reported pickup; KI-211 webhook delay window is "
            f"{KI211_WEBHOOK_DELAY_MINUTES} minutes. "
            + (
                "Still within the known delay window -- do not conclude the pickup failed; verify carrier status "
                "or wait."
                if within_window else
                "Delay window has elapsed -- if status still shows BOOKED, this is no longer explained by "
                "KI-211 and should be investigated as a possible real failure."
            )
        ),
        "source_documents": ["Product Operations Guide and Known Issues"],
    }
