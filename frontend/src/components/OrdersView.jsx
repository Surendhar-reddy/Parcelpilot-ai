import { useEffect, useState } from "react";
import { getMyOrders } from "../services/api";
import Badge from "./Badge";

export default function OrdersView() {
  const [orders, setOrders] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    getMyOrders().then(setOrders).catch((e) => setError(e.message));
  }, []);

  if (error) return <div style={{ padding: 16, fontSize: 13, color: "var(--text-danger)" }}>{error}</div>;
  if (!orders) return <div style={{ padding: 16, fontSize: 13, color: "var(--text-secondary)" }}>Loading…</div>;

  return (
    <div style={{ padding: 12, display: "flex", flexDirection: "column", gap: 8, overflowY: "auto" }}>
      {orders.map((o) => (
        <div
          key={o.order_id}
          style={{ background: "var(--surface-2)", border: "0.5px solid var(--border)", borderRadius: 10, padding: "10px 12px" }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 4 }}>
            <span style={{ fontSize: 13, fontWeight: 500 }}>{o.order_id}</span>
            <Badge status={o.status} />
          </div>
          <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>Carrier: {o.carrier}</div>
          {o.shipment_fee_inr != null && (
            <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>Fee: ₹{o.shipment_fee_inr}</div>
          )}
          {o.booked_at && <div style={{ fontSize: 11, color: "var(--text-muted)" }}>Booked: {o.booked_at}</div>}
        </div>
      ))}
      {orders.length === 0 && (
        <div style={{ fontSize: 13, color: "var(--text-secondary)", padding: 16, textAlign: "center" }}>
          No orders on this account.
        </div>
      )}
    </div>
  );
}
