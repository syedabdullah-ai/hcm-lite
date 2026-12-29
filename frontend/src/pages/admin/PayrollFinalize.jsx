import { useEffect, useState } from "react";
import api from "../../api";

export default function PayrollFinalize() {
  const [runs, setRuns] = useState([]);
  const [err, setErr] = useState("");

  const load = () => api.get("/api/payroll/runs").then(r => setRuns(r.data)).catch(() => setErr("Failed"));
  useEffect(() => { load(); }, []);

  const finalize = async (id, revision) => {
    if (!confirm("Finalize? Payroll will be LOCKED and cannot be edited.")) return;
    try {
      await api.post(`/api/payroll/run/${id}/finalize`, {revision});
      await load();
    } catch (e) { alert(e.response?.data?.detail || "Failed"); }
  };

  return (
    <div style={{ maxWidth: 800 }}>
      <h2>Owner/Admin Payroll Approval</h2>
      <p style={{ color: "#64748b", fontSize: 14 }}>HR prepares and calculates payroll. Admin independently approves the aggregate totals; approved runs are locked.</p>
      {err && <p style={{ color: "crimson" }}>{err}</p>}
      <table style={tbl}>
        <thead><tr style={{ background: "#f1f5f9" }}>
          <th style={th}>Month</th><th style={th}>Status</th><th style={th}>Gross</th><th style={th}>Net</th><th style={th}>Action</th>
        </tr></thead>
        <tbody>
          {runs.map(r => (
            <tr key={r.id} style={{ borderBottom: "1px solid #e5e7eb" }}>
              <td style={td}>{r.month}</td>
              <td style={td}>
                <span style={{ padding: "2px 8px", borderRadius: 4, fontSize: 12, background: r.status === "finalized" ? "#dcfce7" : "#fef9c3" }}>{r.status}</span>
              </td>
              <td style={td}>{r.total_gross?.toFixed(2)}</td>
              <td style={td}>{r.total_net?.toFixed(2)}</td>
              <td style={td}>
                {r.status === "draft" && <button onClick={() => finalize(r.id,r.revision??0)} style={btnGreen}>Finalize</button>}
                {r.status === "finalized" && <span style={{ color: "#16a34a", fontSize: 13 }}>✔ Locked</span>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
const btnGreen = { padding: "4px 10px", background: "#16a34a", color: "#fff", border: 0, borderRadius: 4, cursor: "pointer" };
const tbl = { width: "100%", background: "#fff", borderCollapse: "collapse" };
const th = { padding: 10, textAlign: "left" };
const td = { padding: 10 };