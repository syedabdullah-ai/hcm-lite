import useLoad from "../../useLoad";
import { useCallback, useState } from "react";
import api from "../../api";

export default function LeaveApprovals() {
  const [inbox, setInbox] = useState([]);
  const [err, setErr] = useState("");

  const load = useCallback(async (signal) => {
    try {
      const { data } = await api.get("/api/leave/inbox", { signal });
      setInbox(data);
    } catch (e) { if (signal?.aborted) return; setErr(e.response?.data?.detail || "Failed"); }
  }, []);

  useLoad(load, setErr);

  const decide = async (id, decision) => {
    const comment = prompt(`Comment for ${decision}:`, "");
    if (comment === null) return;
    try {
      await api.post(`/api/leave/${id}/decide`, { decision, comment });
      await load();
    } catch (e) { alert(e.response?.data?.detail || "Failed"); }
  };

  return (
    <div>
      <h2>Leave Approvals</h2>
      {err && <p style={{ color: "crimson" }}>{err}</p>}
      <table style={{ width: "100%", background: "#fff", borderCollapse: "collapse" }}>
        <thead><tr style={{ background: "#f1f5f9" }}>
          <th style={th}>Employee</th><th style={th}>Type</th><th style={th}>From</th><th style={th}>To</th><th style={th}>Days</th><th style={th}>Reason</th><th style={th}>Action</th>
        </tr></thead>
        <tbody>
          {inbox.length === 0 ? (
            <tr><td colSpan={7} style={{ padding: 20, textAlign: "center", color: "#888" }}>No pending requests</td></tr>
          ) : inbox.map((r) => (
            <tr key={r.id} style={{ borderBottom: "1px solid #e5e7eb" }}>
              <td style={td}>{r.employee?.full_name || r.employee_id}</td>
              <td style={td}>{r.leave_type?.name}</td>
              <td style={td}>{r.start_date}</td>
              <td style={td}>{r.end_date}</td>
              <td style={td}>{r.days}</td>
              <td style={td}>{r.reason || "—"}</td>
              <td style={td}>
                <button onClick={() => decide(r.id, "approved")} style={{ padding: "4px 10px", background: "#16a34a", color: "#fff", border: 0, borderRadius: 4, cursor: "pointer", marginRight: 6 }}>Approve</button>
                <button onClick={() => decide(r.id, "rejected")} style={{ padding: "4px 10px", background: "#dc2626", color: "#fff", border: 0, borderRadius: 4, cursor: "pointer" }}>Reject</button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const th = { padding: 10, textAlign: "left" };
const td = { padding: 10 };