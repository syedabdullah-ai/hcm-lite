import { useEffect, useState } from "react";
import api from "../../api";

export default function AuditLog() {
  const [rows, setRows] = useState([]);
  const [err, setErr] = useState("");

  useEffect(() => {
    api.get("/api/admin/audit").then(r => setRows(r.data)).catch(() => setErr("Failed"));
  }, []);

  return (
    <div>
      <h2>Audit Log</h2>
      {err && <p style={{ color: "crimson" }}>{err}</p>}
      <table style={tbl}>
        <thead><tr style={{ background: "#f1f5f9" }}>
          <th style={th}>When</th><th style={th}>Actor</th><th style={th}>Action</th><th style={th}>Entity</th>
        </tr></thead>
        <tbody>
          {rows.map(r => (
            <tr key={r._id} style={{ borderBottom: "1px solid #e5e7eb" }}>
              <td style={td}>{new Date(r.at).toLocaleString()}</td>
              <td style={td}>{r.actor_email || r.actor_id}</td>
              <td style={td}>{r.action}</td>
              <td style={td}>{r.entity}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
const tbl = { width: "100%", background: "#fff", borderCollapse: "collapse" };
const th = { padding: 10, textAlign: "left" };
const td = { padding: 10 };