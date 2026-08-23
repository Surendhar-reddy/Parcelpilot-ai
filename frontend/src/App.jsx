import { useEffect, useRef, useState } from "react";
import LoginScreen from "./components/LoginScreen";
import Bubble from "./components/Bubble";
import OrdersView from "./components/OrdersView";
import TicketsView from "./components/TicketsView";
import { login as apiLogin, sendChat, confirmAction } from "./services/api";

const QUICK = [
  "Can I cancel ORD-1001 without a fee?",
  "Do I have any open tickets?",
  "What are my SLA response times?",
  "Am I eligible for a service credit on my delayed pickup?",
];

export default function App() {
  const [session, setSession] = useState(null); // { user_id, role, account_id, display_name, token }
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [view, setView] = useState("chat"); // "chat" | "orders" | "tickets"
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, busy]);

  async function handleLogin(u) {
    try {
      const data = await apiLogin(u.user_id);
      setSession(data);
      setMessages([
        {
          role: "assistant",
          content: `Hi! I'm the ParcelPilot support assistant for **${data.display_name}**.\n\nI can help you with your orders, tickets, cancellations, service credits, and policy questions. What can I help you with today?`,
          tools: [],
        },
      ]);
    } catch (e) {
      alert(`Login failed: ${e.message}`);
    }
  }

  async function send(text) {
    if (!text?.trim() || busy) return;
    setInput("");
    setBusy(true);
    const userMsg = { role: "user", content: text };
    const next = [...messages, userMsg];
    setMessages(next);

    try {
      const apiMsgs = next.map((m) => ({ role: m.role, content: m.content }));
      const res = await sendChat(apiMsgs);
      setMessages((cur) => [
        ...cur,
        {
          role: "assistant",
          content: res.reply,
          tools: res.tool_activity,
          evidence: res.evidence,
          pendingAction: res.pending_action,
          accessDenied: res.access_denied,
          confidence: res.confidence,
        },
      ]);
    } catch (e) {
      setMessages((cur) => [
        ...cur,
        { role: "assistant", content: `Sorry, something went wrong: ${e.message}`, tools: [] },
      ]);
    } finally {
      setBusy(false);
    }
  }

  async function handleConfirm(confirmed) {
    const lastMsg = messages[messages.length - 1];
    const action = lastMsg?.pendingAction;
    if (!action) return;

    setBusy(true);
    // Freeze the confirmation buttons on the current message.
    setMessages((cur) => cur.map((m, i) => (i === cur.length - 1 ? { ...m, pendingAction: null } : m)));

    try {
      const res = await confirmAction({
        ticket_id: action.ticket_id,
        severity: action.severity,
        reason: action.reason,
        confirmation_token: action.confirmation_token,
        confirmed,
      });
      const content = confirmed
        ? res.ok
          ? `Done — ${res.message}`
          : `I couldn't complete that: ${res.message || "unknown error"}`
        : "Okay, I won't create that escalation.";
      setMessages((cur) => [...cur, { role: "assistant", content, tools: [] }]);
    } catch (e) {
      setMessages((cur) => [...cur, { role: "assistant", content: `Action failed: ${e.message}`, tools: [] }]);
    } finally {
      setBusy(false);
    }
  }

  if (!session) {
    return (
      <div className="app-shell login-shell">
        <LoginScreen onLogin={handleLogin} />
      </div>
    );
  }

  return (
    <div
      className="app-shell"
      style={{
        width: "100%",
        maxWidth: 480,
        display: "flex",
        flexDirection: "column",
        height: "100vh",
        background: "var(--surface-1)",
      }}
    >
      {/* Header */}
      <div
        className="app-header"
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          padding: "12px 16px",
          borderBottom: "0.5px solid var(--border)",
          background: "var(--surface-2)",
        }}
      >
        <div>
          <div className="app-title">ParcelPilot Support</div>
          <div className="account-name">{session.display_name}</div>
          <div style={{ fontSize: 11, color: "var(--text-muted)" }}>
            {session.role === "internal" ? "Internal ops user" : session.account_id}
          </div>
        </div>
        <button
          className="sign-out-button"
          onClick={() => setSession(null)}
          style={{ fontSize: 12, background: "transparent", border: "none", color: "var(--text-muted)", cursor: "pointer" }}
        >
          Sign out
        </button>
      </div>

      {/* Tabs */}
      <div className="view-tabs" style={{ display: "flex", borderBottom: "0.5px solid var(--border)", background: "var(--surface-2)" }}>
        {["chat", "orders", "tickets"].map((v) => (
          <button
            key={v}
            onClick={() => setView(v)}
            style={{
              flex: 1,
              padding: "10px 0",
              fontSize: 13,
              textTransform: "capitalize",
              background: "transparent",
              border: "none",
              borderBottom: view === v ? "2px solid var(--fill-accent)" : "2px solid transparent",
              color: view === v ? "var(--text-accent)" : "var(--text-secondary)",
              cursor: "pointer",
              fontWeight: view === v ? 500 : 400,
            }}
          >
            {v}
          </button>
        ))}
      </div>

      {view === "orders" && <OrdersView />}
      {view === "tickets" && <TicketsView />}

      {view === "chat" && (
        <>
          <div className="chat-messages" style={{ flex: 1, overflowY: "auto", padding: 16, display: "flex", flexDirection: "column", gap: 14 }}>
            {messages.map((m, i) => (
              <Bubble key={i} msg={m} isLast={i === messages.length - 1} onConfirm={handleConfirm} />
            ))}
            {busy && (
              <div style={{ display: "flex", gap: 4, paddingLeft: 4 }}>
                {[0, 1, 2].map((i) => (
                  <span
                    key={i}
                    style={{
                      width: 6,
                      height: 6,
                      borderRadius: "50%",
                      background: "var(--text-muted)",
                      animation: "dot 1s infinite",
                      animationDelay: `${i * 0.15}s`,
                    }}
                  />
                ))}
              </div>
            )}
            <div ref={bottomRef} />
          </div>

          {messages.length <= 1 && (
            <div style={{ display: "flex", flexWrap: "wrap", gap: 6, padding: "0 16px 10px" }}>
              {QUICK.map((q) => (
                <button
                  key={q}
                  onClick={() => send(q)}
                  style={{
                    fontSize: 12,
                    padding: "6px 10px",
                    borderRadius: 8,
                    border: "0.5px solid var(--border)",
                    background: "var(--surface-2)",
                    color: "var(--text-secondary)",
                    cursor: "pointer",
                  }}
                >
                  {q}
                </button>
              ))}
            </div>
          )}

          <div className="chat-composer" style={{ display: "flex", gap: 8, padding: 12, borderTop: "0.5px solid var(--border)" }}>
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && send(input)}
              placeholder="Ask about an order, ticket, or policy…"
              disabled={busy}
              style={{
                flex: 1,
                fontSize: 14,
                padding: "8px 12px",
                borderRadius: 8,
                border: "0.5px solid var(--border)",
                background: "var(--surface-1)",
                color: "var(--text-primary)",
                outline: "none",
              }}
            />
            <button
              aria-label="Send message"
              onClick={() => send(input)}
              disabled={busy || !input.trim()}
              style={{
                padding: "8px 14px",
                borderRadius: 8,
                cursor: "pointer",
                background: "var(--fill-accent)",
                color: "var(--on-accent)",
                border: "none",
                fontSize: 15,
              }}
            >
              <i className="ti ti-send" aria-hidden="true"></i>
            </button>
          </div>
        </>
      )}
    </div>
  );
}
