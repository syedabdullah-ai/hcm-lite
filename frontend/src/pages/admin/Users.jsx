import { useEffect, useState } from "react";
import api, { demoMode } from "../../api";

export default function Users() {
  const [list, setList] = useState([]);
  const [form, setForm] = useState({ email: "", role: "hr", password: "" });
  const [err, setErr] = useState("");

  const load = () => api.get("/api/admin/users").then(r => setList(r.data)).catch(() => {});
  useEffect(() => { load(); }, []);

  const add = async (e) => {
    e.preventDefault(); setErr("");
    try {
      await api.post("/api/admin/users", form);
      setForm({ email: "", role: "hr", password: "" }); load();
    } catch (e) { setErr(e.response?.data?.detail || "Failed"); }
  };

  const reset = async (id) => {
    if (!confirm("Generate a new temporary password?")) return;
    try { const { data } = await api.post(`/api/admin/users/${id}/reset`); alert("Temporary password: " + data.temp_password); }
    catch (e) { alert(e.response?.data?.detail || "Failed"); }
  };

  const deactivate = async (id) => {
    if (!confirm("Deactivate this user?")) return;
    try { await api.post(`/api/admin/users/${id}/deactivate`); load(); }
    catch (e) { alert(e.response?.data?.detail || "Failed"); }
  };

  return (
    <div style={{ maxWidth: 800 }}>
      <h2>Users & Logins</h2>
      {demoMode && <p className="demo-notice">Create only fictional example.com logins with a private password (min 12 characters).</p>}
      <form onSubmit={add} style={{ display: "flex", gap: 10, marginBottom: 16, flexWrap: "wrap" }}>
        <input type="email" placeholder="Email" required value={form.email} onChange={e => setForm({ ...form, email: e.target.value })} style={inp} />
        <select value={form.role} onChange={e => setForm({ ...form, role: e.target.value })} style={inp}>
          <option value="hr">HR</option>

        </select>
        <input type="password" autoComplete="new-password" placeholder="Temp password" minLength={demoMode ? 12 : 6} required value={form.password} onChange={e => setForm({ ...form, password: e.target.value })} style={inp} />
        <button style={btn}>Create</button>
      </form>
      {err && <p style={{ color: "crimson" }}>{err}</p>}
      <table style={tbl}>
        <thead><tr style={{ background: "#f1f5f9" }}><th style={th}>Email</th><th style={th}>Role</th><th style={th}>Status</th><th style={th}>Action</th></tr></thead>
        <tbody>
          {list.map(u => (
            <tr key={u.id} style={{ borderBottom: "1px solid #e5e7eb" }}>
              <td style={td}>{u.email}</td>
              <td style={td}>{u.role}</td>
              <td style={td}>{u.active ? "Active" : "Inactive"}</td>
              <td style={td}>
                <button onClick={() => reset(u.id)} style={{ ...btnWarn, marginRight: 6 }}>Reset</button>
                {u.active && <button onClick={() => deactivate(u.id)} style={btnDanger}>Deactivate</button>}
              </td>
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
const btnWarn = { padding: "4px 10px", background: "#f59e0b", color: "#fff", border: 0, borderRadius: 4, cursor: "pointer" };
const tbl = { width: "100%", background: "#fff", borderCollapse: "collapse" };
const th = { padding: 10, textAlign: "left" };
const td = { padding: 10 };