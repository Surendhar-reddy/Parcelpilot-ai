import { useState } from "react";

const TOOL_ICON = {
  search_documents: "ti-file-search",
  get_account: "ti-building",
  get_order: "ti-package",
  get_account_orders: "ti-packages",
  get_ticket: "ti-headset",
  get_open_tickets: "ti-headset",
  get_account_tickets: "ti-headset",
  calculate_cancellation_eligibility: "ti-calculator",
  calculate_service_credit: "ti-calculator",
  evaluate_sla: "ti-clock-exclamation",
  check_bulk_upload_entitlement: "ti-upload",
  check_pickup_webhook_delay: "ti-truck",
  prepare_escalation: "ti-settings-automation",
};

const CONFIDENCE_STYLE = {
  HIGH: { bg: "var(--bg-success)", color: "var(--text-success)", label: "High confidence" },
  MEDIUM: { bg: "var(--bg-warning)", color: "var(--text-warning)", label: "Needs verification" },
  LOW_ESCALATE: { bg: "var(--bg-danger)", color: "var(--text-danger)", label: "Escalation recommended" },
};

function renderText(text) {
  const escaped = (text || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
  return escaped.replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>");
}

export default function Bubble({ msg, isLast, onConfirm }) {
  const [open, setOpen] = useState(false);
  const [evOpen, setEvOpen] = useState(false);
  const isUser = msg.role === "user";

  return (
    <div style={{ display: "flex", flexDirection: "column", alignItems: isUser ? "flex-end" : "flex-start", gap: 4 }}>
      {!isUser && (
        <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 2 }}>
          <div
            style={{
              width: 20,
              height: 20,
              borderRadius: "50%",
              background: "var(--bg-accent)",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
            }}
          >
            <i className="ti ti-robot" style={{ fontSize: 11, color: "var(--text-accent)" }} aria-hidden="true"></i>
          </div>
          <span style={{ fontSize: 11, color: "var(--text-muted)" }}>Support assistant</span>
          {msg.confidence && (
            <span
              style={{
                fontSize: 10,
                padding: "1px 6px",
                borderRadius: 3,
                background: CONFIDENCE_STYLE[msg.confidence]?.bg,
                color: CONFIDENCE_STYLE[msg.confidence]?.color,
              }}
            >
              {CONFIDENCE_STYLE[msg.confidence]?.label || msg.confidence}
            </span>
          )}
        </div>
      )}
      <div
        style={{
          maxWidth: "86%",
          padding: "9px 13px",
          borderRadius: 14,
          fontSize: 13,
          lineHeight: 1.6,
          background: isUser ? "var(--fill-accent)" : "var(--surface-2)",
          color: isUser ? "var(--on-accent)" : "var(--text-primary)",
          border: isUser ? "none" : "0.5px solid var(--border)",
          borderBottomRightRadius: isUser ? 4 : 14,
          borderBottomLeftRadius: isUser ? 14 : 4,
          whiteSpace: "pre-wrap",
          wordBreak: "break-word",
        }}
        dangerouslySetInnerHTML={{ __html: renderText(msg.content) }}
      />

      {msg.accessDenied && (
        <div style={{ fontSize: 11, color: "var(--text-danger)", paddingLeft: 4 }}>
          <i className="ti ti-lock" aria-hidden="true"></i> Some requested data was outside your account's access
          and was not returned.
        </div>
      )}

      {/* Confirmation buttons */}
      {msg.pendingAction && isLast && (
        <div style={{ display: "flex", gap: 8, paddingLeft: 4 }}>
          <button
            onClick={() => onConfirm(true)}
            style={{
              fontSize: 13,
              padding: "6px 16px",
              borderRadius: 8,
              cursor: "pointer",
              background: "var(--fill-accent)",
              color: "var(--on-accent)",
              border: "none",
              fontWeight: 500,
            }}
          >
            Yes, go ahead
          </button>
          <button
            onClick={() => onConfirm(false)}
            style={{
              fontSize: 13,
              padding: "6px 14px",
              borderRadius: 8,
              cursor: "pointer",
              background: "transparent",
              color: "var(--text-secondary)",
              border: "0.5px solid var(--border)",
            }}
          >
            Cancel
          </button>
        </div>
      )}

      {/* Evidence / sources */}
      {msg.evidence?.length > 0 && (
        <div style={{ paddingLeft: 4 }}>
          <button
            onClick={() => setEvOpen((p) => !p)}
            style={{
              display: "flex",
              alignItems: "center",
              gap: 5,
              fontSize: 11,
              padding: "2px 0",
              background: "transparent",
              border: "none",
              cursor: "pointer",
              color: "var(--text-muted)",
            }}
          >
            <i className="ti ti-file-text" style={{ fontSize: 12 }} aria-hidden="true"></i>
            Based on {msg.evidence.length} source{msg.evidence.length > 1 ? "s" : ""}
            <i className={`ti ti-chevron-${evOpen ? "up" : "down"}`} style={{ fontSize: 10 }} aria-hidden="true"></i>
          </button>
          {evOpen && (
            <div style={{ display: "flex", flexDirection: "column", gap: 5, marginTop: 4 }}>
              {msg.evidence.map((e, i) => (
                <div
                  key={i}
                  style={{
                    background: "var(--surface-1)",
                    border: "0.5px solid var(--border)",
                    borderRadius: 8,
                    padding: "7px 10px",
                  }}
                >
                  <div style={{ display: "flex", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
                    <span style={{ fontSize: 11, fontWeight: 500, color: "var(--text-primary)" }}>
                      {e.document_name}
                    </span>
                    {e.customer_specific && (
                      <span
                        style={{
                          fontSize: 9,
                          padding: "1px 5px",
                          borderRadius: 3,
                          background: "var(--bg-accent)",
                          color: "var(--text-accent)",
                        }}
                      >
                        agreement override
                      </span>
                    )}
                    <span
                      style={{
                        fontSize: 9,
                        padding: "1px 5px",
                        borderRadius: 3,
                        background: e.status === "DEPRECATED" ? "var(--bg-danger)" : "var(--bg-success)",
                        color: e.status === "DEPRECATED" ? "var(--text-danger)" : "var(--text-success)",
                      }}
                    >
                      {e.status}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Tool usage indicator */}
      {msg.tools?.length > 0 && (
        <div style={{ paddingLeft: 4 }}>
          <button
            onClick={() => setOpen((p) => !p)}
            style={{
              display: "flex",
              alignItems: "center",
              gap: 5,
              fontSize: 11,
              padding: "2px 0",
              background: "transparent",
              border: "none",
              cursor: "pointer",
              color: "var(--text-muted)",
            }}
          >
            <i className="ti ti-code" style={{ fontSize: 12 }} aria-hidden="true"></i>
            {msg.tools.length} step{msg.tools.length > 1 ? "s" : ""} taken
            <i className={`ti ti-chevron-${open ? "up" : "down"}`} style={{ fontSize: 10 }} aria-hidden="true"></i>
          </button>
          {open && (
            <div style={{ display: "flex", flexDirection: "column", gap: 5, marginTop: 4 }}>
              {msg.tools.map((tc, i) => (
                <div
                  key={i}
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: 6,
                    background: "var(--surface-1)",
                    border: "0.5px solid var(--border)",
                    borderRadius: 8,
                    padding: "7px 10px",
                  }}
                >
                  <i
                    className={`ti ${TOOL_ICON[tc.tool_name] || "ti-tool"}`}
                    style={{ fontSize: 13, color: "var(--text-accent)" }}
                    aria-hidden="true"
                  ></i>
                  <span style={{ fontSize: 12, color: "var(--text-primary)" }}>{tc.label}</span>
                  <span
                    style={{
                      marginLeft: "auto",
                      fontSize: 10,
                      padding: "1px 5px",
                      borderRadius: 3,
                      background: tc.ok ? "var(--bg-success)" : "var(--bg-danger)",
                      color: tc.ok ? "var(--text-success)" : "var(--text-danger)",
                    }}
                  >
                    {tc.ok ? "ok" : "error"}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
