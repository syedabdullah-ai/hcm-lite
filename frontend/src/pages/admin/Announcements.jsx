import { useEffect, useState } from "react";
import api from "../../api";

export default function Announcements() {
  const [list, setList] = useState([]);
  const [form, setForm] = useState({ title: "", body: "" });
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  const load = () => api.get("/api/announcements").then(r => setList(r.data)).catch(() => {});
  useEffect(() => { load(); }, []);

  const submit = async (e) => {
    e.preventDefault(); setErr(""); setBusy(true);
    try {
      await api.post("/api/announcements", form);
      setForm({ title: "", body: "" }); await load();
    } catch (e) { setErr(e.response?.data?.detail || "Failed"); }
    finally { setBusy(false); }
  };

  return (
    <div style={{ maxWidth: 800 }}>
      <h2>Announcements</h2>
      <form onSubmit={submit} style={card}>
        <input placeholder="Title" required value={form.title} onChange={e => setForm({ ...form, title: e.target.value })} style={inp} />
        <textarea placeholder="Body" required value={form.body} onChange={e => setForm({ ...form, body: e.target.value })} style={{ ...inp, minHeight: 80 }} />
        {err && <div style={{ color: "crimson", fontSize: 14 }}>{err}</div>}
        <button disabled={busy} style={btn}>{busy ? "Posting…" : "Post Announcement"}</button>
      </form>

      <h3 style={{ marginTop: 24 }}>Recent</h3>
      {list.map(a => (
        <div key={a.id} style={cardItem}>
          <h4 style={{ margin: 0 }}>{a.title}</h4>
          <p style={{ margin: "6px 0", color: "#475569" }}>{a.body}</p>
          <small style={{ color: "#94a3b8" }}>{a.author} · {new Date(a.created_at).toLocaleString()}</small>
        </div>
      ))}
    </div>
  );
}
const card = { background: "#fff", padding: 20, borderRadius: 12, display: "flex", flexDirection: "column", gap: 10 };
const cardItem = { background: "#fff", padding: 16, borderRadius: 12, marginBottom: 10, borderLeft: "4px solid #2563eb" };
const inp = { padding: 10, borderRadius: 6, border: "1px solid #ccc" };
const btn = { padding: 12, background: "#2563eb", color: "#fff", border: 0, borderRadius: 8, cursor: "pointer", fontWeight: 600 };