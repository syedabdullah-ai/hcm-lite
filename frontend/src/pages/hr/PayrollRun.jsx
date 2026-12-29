import useLoad from "../../useLoad";
import { useCallback, useState } from "react";
import api from "../../api";

export default function PayrollRun() {
  const [runs, setRuns] = useState([]);
  const [month, setMonth] = useState(() => new Date().toLocaleDateString("sv-SE").slice(0, 7));
  const [detail, setDetail] = useState(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async (signal) => {
    try {
      const { data } = await api.get("/api/payroll/runs", { signal });
      setRuns(data);
    } catch (e) { if (signal?.aborted) return; setErr(e.response?.data?.detail || "Failed"); }
  }, []);

  useLoad(load, setErr);

  const runMonth = async () => {
    if (!confirm(`Generate payroll for ${month}?`)) return;
    setBusy(true); setErr("");
    try {
      await api.post("/api/payroll/run", { month });
      await load();
    } catch (e) { setErr(e.response?.data?.detail || "Failed"); }
    finally { setBusy(false); }
  };

  const viewRun = async (id) => {
    try {
      const { data } = await api.get(`/api/payroll/run/${id}`);
      setDetail(data);
    } catch (e) { alert(e.response?.data?.detail || "Failed"); }
  };

  return (
    <div>
      <h2>Payroll Run</h2>
      {err && <p style={{ color: "crimson" }}>{err}</p>}

      <div style={{ display: "flex", gap: 10, marginBottom: 20 }}>
        <input type="month" value={month} onChange={(e) => setMonth(e.target.value)}
          style={{ padding: 10, borderRadius: 6, border: "1px solid #ccc" }} />
        <button onClick={runMonth} disabled={busy} style={{ padding: "10px 20px", background: "#2563eb", color: "#fff", border: 0, borderRadius: 6, cursor: "pointer" }}>
          {busy ? "Generating…" : "Generate Payroll"}
        </button>
      </div>

      <h3>Previous Runs</h3>
      <table style={{ width: "100%", background: "#fff", borderCollapse: "collapse" }}>
        <thead><tr style={{ background: "#f1f5f9" }}>
          <th style={th}>Month</th><th style={th}>Status</th><th style={th}>Gross</th><th style={th}>Net</th><th style={th}></th>
        </tr></thead>
        <tbody>
          {runs.map((r) => (
            <tr key={r.id} style={{ borderBottom: "1px solid #e5e7eb" }}>
              <td style={td}>{r.month}</td>
              <td style={td}>
                <span style={{ padding: "2px 8px", borderRadius: 4, fontSize: 12, background: r.status === "finalized" ? "#dcfce7" : "#fef9c3" }}>{r.status}</span>
              </td>
              <td style={td}>Rs {r.total_gross?.toFixed(2)}</td>
              <td style={td}>Rs {r.total_net?.toFixed(2)}</td>
              <td style={td}>
                <button onClick={() => viewRun(r.id)} style={{ padding: "4px 10px", background: "#2563eb", color: "#fff", border: 0, borderRadius: 4, cursor: "pointer" }}>View</button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      {detail && (
        <div style={{ marginTop: 24, background: "#fff", padding: 20, borderRadius: 12 }}>
          <h3>Payroll — {detail.month} ({detail.status})</h3>
          <table style={{ width: "100%", borderCollapse: "collapse" }}>
            <thead><tr style={{ background: "#f8fafc" }}>
              <th style={th}>Employee</th><th style={th}>Gross</th><th style={th}>Deductions</th><th style={th}>Tax</th><th style={th}>Net</th>
            </tr></thead>
            <tbody>
              {detail.payslips.map((s, i) => (
                <tr key={i} style={{ borderBottom: "1px solid #e5e7eb" }}>
                  <td style={td}>{s.employee_name}</td>
                  <td style={td}>{s.gross.toFixed(2)}</td>
                  <td style={td}>{s.deductions.toFixed(2)}</td>
                  <td style={td}>{s.tax.toFixed(2)}</td>
                  <td style={td}><strong>{s.net.toFixed(2)}</strong></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

const th = { padding: 10, textAlign: "left" };
const td = { padding: 10 };