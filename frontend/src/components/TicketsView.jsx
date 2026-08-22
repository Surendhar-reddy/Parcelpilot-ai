import { useEffect, useState } from "react";
import { getMyTickets } from "../services/api";
import Badge from "./Badge";

export default function TicketsView() {
  const [tickets, setTickets] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    getMyTickets().then(setTickets).catch((e) => setError(e.message));
  }, []);

  if (error) return <div style={{ padding: 16, fontSize: 13, color: "var(--text-danger)" }}>{error}</div>;
  if (!tickets) return <div style={{ padding: 16, fontSize: 13, color: "var(--text-secondary)" }}>Loading…</div>;

  return (
    <div style={{ padding: 12, display: "flex", flexDirection: "column", gap: 8, overflowY: "auto" }}>
      {tickets.map((t) => (
        <div
          key={t.ticket_id}
          style={{ background: "var(--surface-2)", border: "0.5px solid var(--border)", borderRadius: 10, padding: "10px 12px" }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 4 }}>
            <span style={{ fontSize: 13, fontWeight: 500 }}>{t.ticket_id}</span>
            <Badge status={t.status} />
          </div>
          <div style={{ fontSize: 12, color: "var(--text-primary)", marginBottom: 2 }}>{t.subject}</div>
          {t.description && <div style={{ fontSize: 11, color: "var(--text-secondary)" }}>{t.description}</div>}
          {t.historical_resolution && (
            <div
              style={{
                marginTop: 6,
                fontSize: 10,
                color: "var(--text-muted)",
                background: "var(--surface-1)",
                borderRadius: 6,
                padding: "5px 7px",
              }}
            >
              <i className="ti ti-history" aria-hidden="true"></i> Past note (context only, may be outdated):{" "}
              {t.historical_resolution}
            </div>
          )}
        </div>
      ))}
      {tickets.length === 0 && (
        <div style={{ fontSize: 13, color: "var(--text-secondary)", padding: 16, textAlign: "center" }}>
          No tickets on this account.
        </div>
      )}
    </div>
  );
}
