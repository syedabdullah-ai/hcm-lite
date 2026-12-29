import { useEffect, useState } from "react";
import api from "../../api";

export default function LeaveTypes() {
  const [list, setList] = useState([]);
  const [form, setForm] = useState({ name: "", quota: 14, unpaid: false });
  const [err, setErr] = useState("");

  const load = () => api.get("/api/admin/leave-types").then(r => setList(r.data)).catch(() => {});
  useEffect(() => { load(); }, []);

  const add = async (e) => {
    e.preventDefault(); setErr("");
    try {
      await api.post("/api/admin/leave-types", form);
      setForm({ name: "", quota: 14, unpaid: false }); load();
    } catch (e) { setErr(e.response?.data?.detail || "Failed"); }
  };

  const del = async (id) => {
    if (!confirm("Delete?")) return;
    try { await api.delete(`/api/admin/leave-types/${id}`); load(); }
    catch (e) { alert(e.response?.data?.detail || "Failed"); }
  };

  return (
    <div style={{ maxWidth: 700 }}>
      <h2>Leave Types</h2>
      <form onSubmit={add} style={{ display: "flex", gap: 10, marginBottom: 16, flexWrap: "wrap" }}>
        <input placeholder="Name (e.g. Annual)" required value={form.name}
          onChange={e => setForm({ ...form, name: e.target.value })} style={inp} />
        <input type="number" placeholder="Quota" required value={form.quota}
          onChange={e => setForm({ ...form, quota: Number(e.target.value) })} style={{ ...inp, width: 120 }} />
        <label style={{ display: "flex", alignItems: "center", gap: 6 }}>
          <input type="checkbox" checked={form.unpaid} onChange={e => setForm({ ...form, unpaid: e.target.checked })} />
          Unpaid
        </label>
        <button style={btn}>Add</button>
      </form>
      {err && <p style={{ color: "crimson" }}>{err}</p>}
      <table style={tbl}>
        <thead><tr style={{ background: "#f1f5f9" }}><th style={th}>Name</th><th style={th}>Quota</th><th style={th}>Unpaid</th><th style={th}>Action</th></tr></thead>
        <tbody>
          {list.map(l => (
            <tr key={l.id} style={{ borderBottom: "1px solid #e5e7eb" }}>
              <td style={td}>{l.name}</td><td style={td}>{l.quota}</td><td style={td}>{l.unpaid ? "Yes" : "No"}</td>
              <td style={td}><button onClick={() => del(l.id)} style={btnDanger}>Delete</button></td>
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