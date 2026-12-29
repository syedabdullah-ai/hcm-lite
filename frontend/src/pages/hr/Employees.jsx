import useLoad from "../../useLoad";
import { useCallback, useState } from "react";
import { Link } from "react-router-dom";
import api from "../../api";
import { useAuth } from "../../context/useAuth";

export default function Employees() {
  const { user } = useAuth();
  const [data, setData] = useState({ items: [], total: 0 });
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const [err, setErr] = useState("");

  const load = useCallback(async (signal) => {
    try {
      const res = await api.get(`/api/employees?q=${encodeURIComponent(q)}&page=${page}&limit=20`, { signal });
      setData(res.data);
    } catch (e) { if (signal?.aborted) return; setErr(e.response?.data?.detail || "Failed"); }
  }, [q, page]);

  useLoad(load, setErr);

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 }}>
        <h2>Employees ({data.total})</h2>
        {user?.role === "admin" && <div style={{ display: "flex", gap: 10 }}>
          <Link to="/hr/employees/register" style={btnPrimary}>+ Register</Link>
          <Link to="/hr/csv" style={btnSecondary}>CSV Import</Link>
        </div>}
      </div>

      <input placeholder="Search by name, email, code…" value={q}
        onChange={(e) => { setQ(e.target.value); setPage(1); }}
        style={{ padding: 10, borderRadius: 6, border: "1px solid #ccc", width: "100%", marginBottom: 16 }} />

      {err && <p style={{ color: "crimson" }}>{err}</p>}

      <table style={{ width: "100%", background: "#fff", borderCollapse: "collapse" }}>
        <thead><tr style={{ background: "#f1f5f9" }}>
          <th style={th}>Code</th><th style={th}>Name</th><th style={th}>Email</th><th style={th}>Department</th><th style={th}>Status</th>
        </tr></thead>
        <tbody>
          {data.items.map((e) => (
            <tr key={e.id} style={{ borderBottom: "1px solid #e5e7eb" }}>
              <td style={td}>{e.code}</td>
              <td style={td}><Link to={`/hr/employees/${e.id}`}>{e.full_name}</Link></td>
              <td style={td}>{e.email}</td>
              <td style={td}>{e.department || "—"}</td>
              <td style={td}>{e.status}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <div style={{ marginTop: 16, display: "flex", gap: 10 }}>
        <button disabled={page === 1} onClick={() => setPage(p => p - 1)} style={btnSecondary}>Prev</button>
        <span style={{ padding: 8 }}>Page {page}</span>
        <button disabled={page * 20 >= data.total} onClick={() => setPage(p => p + 1)} style={btnSecondary}>Next</button>
      </div>
    </div>
  );
}

const th = { padding: 10, textAlign: "left" };
const td = { padding: 10 };
const btnPrimary = { padding: "8px 16px", background: "#2563eb", color: "#fff", borderRadius: 6, textDecoration: "none" };
const btnSecondary = { padding: "8px 16px", background: "#e2e8f0", color: "#000", borderRadius: 6, border: 0, cursor: "pointer", textDecoration: "none" };