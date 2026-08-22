"""
Structured tool-calling schemas. These are the ONLY way the LLM can invoke backend
capability -- no regex parsing of free text.

Note: execute_escalation is intentionally NOT exposed here. Execution is
only reachable via the dedicated /api/actions/confirm endpoint after the
user has explicitly confirmed in a separate request, which structurally
guarantees an action can never execute in the same turn it's proposed.
"""

TOOLS = [
    {
        "name": "search_documents",
        "description": (
            "Search current policies, SOPs, product documentation, and (for a customer "
            "user) their own signed agreement. Deprecated documents are excluded unless "
            "include_deprecated is explicitly set true (only for historical/deprecated-policy questions)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Natural-language search query."},
                "document_type": {
                    "type": "string",
                    "enum": ["customer_agreement", "support_policy", "cancellation_sop", "product_documentation"],
                    "description": "Optional filter to a specific document type.",
                },
                "include_deprecated": {
                    "type": "boolean",
                    "description": "Set true only if the user explicitly asks about an old/deprecated/historical policy.",
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_account",
        "description": "Get account details (plan, CSM, whether a custom agreement exists).",
        "input_schema": {
            "type": "object",
            "properties": {"account_id": {"type": "string"}},
            "required": ["account_id"],
        },
    },
    {
        "name": "get_order",
        "description": "Get a single order by ID.",
        "input_schema": {
            "type": "object",
            "properties": {"order_id": {"type": "string"}},
            "required": ["order_id"],
        },
    },
    {
        "name": "get_account_orders",
        "description": "List all orders for an account.",
        "input_schema": {
            "type": "object",
            "properties": {"account_id": {"type": "string"}},
            "required": ["account_id"],
        },
    },
    {
        "name": "get_ticket",
        "description": "Get a single support ticket by ID. Includes historical_resolution if present -- treat that as context only, never as current policy.",
        "input_schema": {
            "type": "object",
            "properties": {"ticket_id": {"type": "string"}},
            "required": ["ticket_id"],
        },
    },
    {
        "name": "get_open_tickets",
        "description": "List open support tickets for an account.",
        "input_schema": {
            "type": "object",
            "properties": {"account_id": {"type": "string"}},
            "required": ["account_id"],
        },
    },
    {
        "name": "get_account_tickets",
        "description": "List all support tickets (open and closed) for an account.",
        "input_schema": {
            "type": "object",
            "properties": {"account_id": {"type": "string"}},
            "required": ["account_id"],
        },
    },
    {
        "name": "calculate_cancellation_eligibility",
        "description": (
            "Deterministically calculate whether an order can be cancelled and any fee, applying "
            "customer-agreement overrides where relevant. ALWAYS use this instead of reasoning it out "
            "yourself for any cancellation fee/eligibility question."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"order_id": {"type": "string"}},
            "required": ["order_id"],
        },
    },
    {
        "name": "calculate_service_credit",
        "description": (
            "Deterministically calculate service-credit eligibility and amount for a failed/delayed "
            "pickup, applying customer-agreement overrides where relevant. ALWAYS use this instead of "
            "computing a credit amount yourself."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"order_id": {"type": "string"}},
            "required": ["order_id"],
        },
    },
    {
        "name": "evaluate_sla",
        "description": "Deterministically evaluate whether a ticket's first-response SLA target has been breached, applying customer-agreement overrides where relevant.",
        "input_schema": {
            "type": "object",
            "properties": {"ticket_id": {"type": "string"}},
            "required": ["ticket_id"],
        },
    },
    {
        "name": "check_bulk_upload_entitlement",
        "description": "Check whether a CSV row count is within the account's bulk-upload entitlement, and flag if it falls in the KI-208 known-issue failure band (a bug, not a plan limit).",
        "input_schema": {
            "type": "object",
            "properties": {
                "account_id": {"type": "string"},
                "row_count": {"type": "integer"},
            },
            "required": ["account_id", "row_count"],
        },
    },
    {
        "name": "check_pickup_webhook_delay",
        "description": (
            "Check whether an order that still shows BOOKED after a reported pickup is explained by the "
            "known KI-211 SwiftShip webhook delay (up to 20 minutes) before concluding a pickup failed. "
            "If the order record has no recorded pickup_actual_at, pass customer_reported_pickup_minutes_ago "
            "based on what the customer/ticket said (e.g. 'collected about 10 minutes ago')."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string"},
                "customer_reported_pickup_minutes_ago": {"type": "number"},
            },
            "required": ["order_id"],
        },
    },
    {
        "name": "prepare_escalation",
        "description": (
            "Prepare (but do NOT execute) an escalation for a ticket. Returns a summary of exactly what "
            "would happen. You must show this summary to the user and ask for explicit confirmation before "
            "anything is created -- you cannot execute the escalation yourself in this conversation."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "ticket_id": {"type": "string"},
                "severity": {"type": "string", "enum": ["P1", "P2", "P3"]},
                "reason": {"type": "string"},
            },
            "required": ["ticket_id", "severity", "reason"],
        },
    },
]

# Safe, user-facing activity labels (never expose raw tool names/params as chain-of-thought)
ACTIVITY_LABELS = {
    "search_documents": "Searching policies and agreements",
    "get_account": "Looking up account",
    "get_order": "Looking up order",
    "get_account_orders": "Looking up orders",
    "get_ticket": "Looking up ticket",
    "get_open_tickets": "Looking up open tickets",
    "get_account_tickets": "Looking up tickets",
    "calculate_cancellation_eligibility": "Calculating cancellation eligibility",
    "calculate_service_credit": "Calculating service credit",
    "evaluate_sla": "Checking SLA status",
    "check_bulk_upload_entitlement": "Checking product entitlement",
    "check_pickup_webhook_delay": "Checking known pickup-delay issue",
    "prepare_escalation": "Preparing escalation for your confirmation",
}
