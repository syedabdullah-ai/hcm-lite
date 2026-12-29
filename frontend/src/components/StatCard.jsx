export default function StatCard({ title, value, hint, accent = "#2563eb" }) {
  return (
    <div style={card}>
      <div style={{ fontSize: 12, color: "#64748b", textTransform: "uppercase", letterSpacing: 0.4 }}>
        {title}
      </div>
      <div style={{ fontSize: 28, fontWeight: 700, color: accent, margin: "4px 0" }}>
        {value ?? "—"}
      </div>
      {hint && <div style={{ fontSize: 12, color: "#94a3b8" }}>{hint}</div>}
    </div>
  );
}

const card = {
  background: "#fff",
  padding: 16,
  borderRadius: 12,
  border: "1px solid #e2e8f0",
  boxShadow: "0 1px 2px rgba(0,0,0,0.04)",
};
