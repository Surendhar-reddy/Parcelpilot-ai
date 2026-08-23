import { useEffect, useState } from "react";
import { listDemoUsers } from "../services/api";

const SUBLABEL = { customer: "Customer account", internal: "Internal / ops user" };

export default function LoginScreen({ onLogin }) {
  const [users, setUsers] = useState([]);
  const [error, setError] = useState(null);

  useEffect(() => {
    listDemoUsers().then(setUsers).catch((e) => setError(e.message));
  }, []);

  return (
    <div
      className="login-screen"
      style={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        minHeight: 500,
        padding: "2rem 1.5rem",
      }}
    >
      <div
        style={{
          width: 44,
          height: 44,
          borderRadius: "50%",
          background: "var(--bg-accent)",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          marginBottom: 14,
        }}
      >
        <i className="ti ti-truck-delivery" style={{ fontSize: 22, color: "var(--text-accent)" }} aria-hidden="true"></i>
      </div>
      <div className="login-kicker">Customer support workspace</div>
      <h2 style={{ fontSize: 18, fontWeight: 500, color: "var(--text-primary)", margin: "0 0 6px" }}>
        ParcelPilot Support
      </h2>
      <p
        style={{
          fontSize: 13,
          color: "var(--text-secondary)",
          margin: "0 0 24px",
          textAlign: "center",
          maxWidth: 300,
          lineHeight: 1.5,
        }}
      >
        Sign in as your account to access your shipments, tickets, and get instant support.
      </p>
      {error && <p className="login-error" style={{ color: "var(--text-danger)", fontSize: 12 }}>{error}</p>}
      <div style={{ display: "flex", flexDirection: "column", gap: 8, width: "100%", maxWidth: 340 }}>
        {users.map((u) => (
          <button
            key={u.user_id}
            onClick={() => onLogin(u)}
            style={{
              display: "flex",
              alignItems: "center",
              gap: 12,
              padding: "12px 14px",
              background: "var(--surface-2)",
              border: "0.5px solid var(--border)",
              borderRadius: 12,
              cursor: "pointer",
              textAlign: "left",
              width: "100%",
            }}
          >
            <div
              style={{
                width: 38,
                height: 38,
                borderRadius: "50%",
                background: "var(--bg-accent)",
                flexShrink: 0,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                fontSize: 13,
                fontWeight: 500,
                color: "var(--text-accent)",
              }}
            >
              {u.display_name.slice(0, 2).toUpperCase()}
            </div>
            <div>
              <div style={{ fontSize: 13, fontWeight: 500, color: "var(--text-primary)" }}>{u.display_name}</div>
              <div style={{ fontSize: 11, color: "var(--text-secondary)" }}>{SUBLABEL[u.role] || u.role}</div>
            </div>
            <i className="ti ti-chevron-right" style={{ marginLeft: "auto", color: "var(--text-muted)", fontSize: 14 }} aria-hidden="true"></i>
          </button>
        ))}
      </div>
      <p style={{ fontSize: 11, color: "var(--text-muted)", marginTop: 18, textAlign: "center" }}>
        Demo — authentication is mocked. Data access is enforced server-side, per account.
      </p>
    </div>
  );
}
