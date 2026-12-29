import { useEffect, useState } from "react";
import api from "../../api";

export default function Holidays() {
  const [list, setList] = useState([]);
  const [form, setForm] = useState({ date: "", name: "" });
  const [err, setErr] = useState("");

  const load = () => api.get("/api/admin/holidays").then(r => setList(r.data)).catch(() => {});
  useEffect(() => { load(); }, []);

  const add = async (e) => {
    e.preventDefault(); setErr("");
    try {
      await api.post("/api/admin/holidays", form);
      setForm({ date: "", name: "" }); load();
    } catch (e) { setErr(e.response?.data?.detail || "Failed"); }
  };

  const del = async (id) => {
    if (!confirm("Delete?")) return;
    try { await api.delete(`/api/admin/holidays/${id}`); load(); } catch {}
  };

  return (
    <div style={{ maxWidth: 600 }}>
      <h2>Public Holidays</h2>
      <form onSubmit={add} style={{ display: "flex", gap: 10, marginBottom: 16 }}>
        <input type="date" required value={form.date} onChange={e => setForm({ ...form, date: e.target.value })} style={inp} />
        <input placeholder="Holiday name" required value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} style={{ ...inp, flex: 1 }} />
        <button style={btn}>Add</button>
      </form>
      {err && <p style={{ color: "crimson" }}>{err}</p>}
      <table style={tbl}>
        <thead><tr style={{ background: "#f1f5f9" }}><th style={th}>Date</th><th style={th}>Name</th><th style={th}>Action</th></tr></thead>
        <tbody>
          {list.map(h => (
            <tr key={h.id} style={{ borderBottom: "1px solid #e5e7eb" }}>
              <td style={td}>{h.date}</td><td style={td}>{h.name}</td>
              <td style={td}><button onClick={() => del(h.id)} style={btnDanger}>Delete</button></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
const inp = { padding: 10, borderRadius: 6, border: "1px solid #ccc" };
const btn = { padding: "10px 16px", background: "#2563eb", color: "#fff", border: 0, borderRadius: 6, cursor: "pointer" };
const btnDanger = { padding: "4px 10px", background: "#dc2626", color: "#fff", border: 0, borderRadius: 4, cursor: "pointer" };
const tbl = { width: "100%", background: "#fff", borderCollapse: "collapse" };
const th = { padding: 10, textAlign: "left" };
const td = { padding: 10 };