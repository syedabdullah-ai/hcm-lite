import { useEffect, useState } from "react";
import api from "../api";

export default function AnnouncementBanner() {
  const [items, setItems] = useState([]);
  const [idx, setIdx] = useState(0);

  useEffect(() => {
    api.get("/api/announcements")
      .then(({ data }) => setItems(Array.isArray(data) ? data : []))
      .catch(() => {});
  }, []);

  if (items.length === 0) return null;
  const a = items[idx];
  if (!a) return null;

  return (
    <div style={banner}>
      <strong>📢 {a.title}</strong>
      <span style={{ margin: "0 12px", color: "#334155" }}>{a.body}</span>
      <small style={{ color: "#64748b" }}>
        {a.author ? `${a.author} · ` : ""}
        {a.created_at ? new Date(a.created_at).toLocaleDateString() : ""}
      </small>
      <span style={{ marginLeft: "auto", display: "flex", gap: 6 }}>
        <button style={navBtn} onClick={() => setIdx((i) => (i - 1 + items.length) % items.length)}>‹</button>
        <button style={navBtn} onClick={() => setIdx((i) => (i + 1) % items.length)}>›</button>
      </span>
    </div>
  );
}

const banner = {
  display: "flex",
  alignItems: "center",
  gap: 8,
  flexWrap: "wrap",
  background: "#fef9c3",
  border: "1px solid #fde047",
  borderRadius: 10,
  padding: "10px 14px",
  marginBottom: 16,
  fontSize: 14,
};
const navBtn = {
  border: "1px solid #cbd5e1",
  background: "#fff",
  borderRadius: 6,
  padding: "2px 8",
  cursor: "pointer",
};
