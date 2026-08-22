const STATUS_STYLE = {
  BOOKED: { bg: "var(--bg-accent)", color: "var(--text-accent)", label: "Booked" },
  PICKED_UP: { bg: "var(--bg-warning)", color: "var(--text-warning)", label: "Picked up" },
  DELIVERED: { bg: "var(--bg-success)", color: "var(--text-success)", label: "Delivered" },
  DRAFT: { bg: "var(--surface-1)", color: "var(--text-secondary)", label: "Draft" },
  open: { bg: "var(--bg-warning)", color: "var(--text-warning)", label: "Open" },
  closed: { bg: "var(--bg-success)", color: "var(--text-success)", label: "Closed" },
  EXECUTED: { bg: "var(--bg-success)", color: "var(--text-success)", label: "Executed" },
  REJECTED: { bg: "var(--bg-danger)", color: "var(--text-danger)", label: "Rejected" },
};

export default function Badge({ status }) {
  const s = STATUS_STYLE[status] || { bg: "var(--surface-1)", color: "var(--text-secondary)", label: status };
  return (
    <span
      style={{
        fontSize: 11,
        padding: "2px 7px",
        borderRadius: 4,
        background: s.bg,
        color: s.color,
        fontWeight: 500,
      }}
    >
      {s.label}
    </span>
  );
}
