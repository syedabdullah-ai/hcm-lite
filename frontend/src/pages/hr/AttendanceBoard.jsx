import useLoad from "../../useLoad";
import { useCallback, useState } from "react";
import api from "../../api";

export default function AttendanceBoard() {
  const [rows, setRows] = useState([]);
  const [corrections, setCorrections] = useState([]);
  const [date, setDate] = useState(() => new Date().toLocaleDateString("sv-SE"));
  const [err, setErr] = useState("");

  const load = useCallback(async (signal) => {
    try {
      const { data } = await api.get(`/api/attendance/board?date=${date}`, { signal });
      setRows(data);
    } catch (e) { if (signal?.aborted) return; setErr(e.response?.data?.detail || "Failed"); }
  }, [date]);

  const loadCorrections = useCallback(async (signal) => {
    try {
      const { data } = await api.get("/api/attendance/corrections", { signal });
      setCorrections(data);
    } catch { if (signal?.aborted) return; setErr("Could not load corrections."); }
  }, []);

  useLoad(load, setErr);
  useLoad(loadCorrections, setErr);

  const decide = async (id, decision) => {
    const comment = prompt(`Comment for ${decision}:`, "");
    if (comment === null) return;
    try {
      await api.post(`/api/attendance/corrections/${id}/decide`, { decision, comment });
      await Promise.all([load(), loadCorrections()]);
    } catch (e) { alert(e.response?.data?.detail || "Failed"); }
  };

  return (
    <div>
      <h2>Daily Attendance Board</h2>
      <input type="date" value={date} onChange={(e) => setDate(e.target.value)} style={{ padding: 8, borderRadius: 6, border: "1px solid #ccc", marginBottom: 16 }} />
      {err && <p style={{ color: "crimson" }}>{err}</p>}
      <table style={{ width: "100%", background: "#fff", borderCollapse: "collapse" }}>
        <thead><tr style={{ background: "#f1f5f9" }}>
          <th style={th}>Employee</th><th style={th}>Check In</th><th style={th}>Check Out</th><th style={th}>Status</th>
        </tr></thead>
        <tbody>
          {rows.length === 0 ? (
            <tr><td colSpan={4} style={{ padding: 20, textAlign: "center", color: "#888" }}>No records</td></tr>
          ) : rows.map((r) => (
            <tr key={r.id} style={{ borderBottom: "1px solid #e5e7eb" }}>
              <td style={td}>{r.employee_name}</td>
              <td style={td}>{r.check_in ? new Date(r.check_in).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "—"}</td>
              <td style={td}>{r.check_out ? new Date(r.check_out).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "—"}</td>
              <td style={td}>{r.status}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <h3 style={{ marginTop: 28 }}>Pending Attendance Corrections ({corrections.length})</h3>
      {corrections.length === 0 ? (
        <p style={{ color: "#888" }}>No pending correction requests</p>
      ) : (
        <table style={{ width: "100%", background: "#fff", borderCollapse: "collapse" }}>
          <thead><tr style={{ background: "#f1f5f9" }}>
            <th style={th}>Employee</th><th style={th}>Date</th><th style={th}>New In</th><th style={th}>New Out</th><th style={th}>Reason</th><th style={th}>Action</th>
          </tr></thead>
          <tbody>
            {corrections.map((c) => (
              <tr key={c.id} style={{ borderBottom: "1px solid #e5e7eb" }}>
                <td style={td}>{c.employee_name}</td>
                <td style={td}>{c.date}</td>
                <td style={td}>{c.check_in ? new Date(c.check_in).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "—"}</td>
                <td style={td}>{c.check_out ? new Date(c.check_out).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "—"}</td>
                <td style={td}>{c.reason}</td>
                <td style={td}>
                  <button onClick={() => decide(c.id, "approved")} style={{ padding: "4px 10px", background: "#16a34a", color: "#fff", border: 0, borderRadius: 4, cursor: "pointer", marginRight: 6 }}>Approve</button>
                  <button onClick={() => decide(c.id, "rejected")} style={{ padding: "4px 10px", background: "#dc2626", color: "#fff", border: 0, borderRadius: 4, cursor: "pointer" }}>Reject</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

const th = { padding: 10, textAlign: "left" };
const td = { padding: 10 };