import { useEffect, useState } from "react";
import api from "../../api";

export default function Designations() {
  const [list, setList] = useState([]);
  const [name, setName] = useState("");
  const [err, setErr] = useState("");

  const load = () => api.get("/api/admin/designations").then(r => setList(r.data)).catch(() => {});
  useEffect(() => { load(); }, []);

  const add = async (e) => {
    e.preventDefault(); setErr("");
    try {
      await api.post("/api/admin/designations", { name });
      setName(""); load();
    } catch (e) { setErr(e.response?.data?.detail || "Failed"); }
  };

  const del = async (id) => {
    if (!confirm("Delete this designation?")) return;
    try { await api.delete(`/api/admin/designations/${id}`); load(); }
    catch (e) { alert(e.response?.data?.detail || "Failed"); }
  };

  return (
    <div style={{ maxWidth: 600 }}>
      <h2>Designations</h2>
      <form onSubmit={add} style={{ display: "flex", gap: 10, marginBottom: 16 }}>
        <input placeholder="Designation name (e.g. Software Engineer)" required value={name}
          onChange={(e) => setName(e.target.value)} style={{ ...inp, flex: 1 }} />
        <button style={btn}>Add</button>
      </form>
      {err && <p style={{ color: "crimson" }}>{err}</p>}
      <table style={tbl}>
        <thead><tr style={{ background: "#f1f5f9" }}>
          <th style={th}>ID</th><th style={th}>Name</th><th style={th}>Action</th>
        </tr></thead>
        <tbody>
          {list.map(d => (
            <tr key={d.id} style={{ borderBottom: "1px solid #e5e7eb" }}>
              <td style={td}>{d.id}</td>
              <td style={td}>{d.name}</td>
              <td style={td}><button onClick={() => del(d.id)} style={btnDanger}>Delete</button></td>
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