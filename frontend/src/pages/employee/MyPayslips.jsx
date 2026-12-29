import { useEffect, useState } from "react";
import api from "../../api";

export default function MyPayslips() {
  const [slips, setSlips] = useState([]);
  const [err, setErr] = useState("");

  useEffect(() => {
    (async () => {
      try {
        const { data } = await api.get("/api/payroll/my-payslips");
        setSlips(data);
      } catch (e) { setErr(e.response?.data?.detail || "Failed"); }
    })();
  }, []);

  const downloadPdf = async (id) => {
    try {
      const token = localStorage.getItem("token");
      const base = api.defaults.baseURL.replace(/\/$/, "");
      const r = await fetch(`${base}/api/payroll/payslip/${id}/pdf`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!r.ok) throw new Error((await r.json()).detail || "Failed");
      const blob = await r.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `payslip_${id}.pdf`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      alert(e.message || "Download failed");
    }
  };

  return (
    <div>
      <h2>My Payslips</h2>
      {err && <p style={{ color: "crimson" }}>{err}</p>}
        {slips.length === 0 ? (
        <p style={{ color: "#888" }}>No finalized payslips yet.</p>
      ) : (
        <table style={{ width: "100%", background: "#fff", borderCollapse: "collapse" }}>
          <thead><tr style={{ background: "#f1f5f9" }}>
            <th style={th}>Month</th><th style={th}>Gross</th><th style={th}>Deductions</th><th style={th}>Tax</th><th style={th}>Net</th><th style={th}>PDF</th>
          </tr></thead>
          <tbody>
            {slips.map((s) => (
              <tr key={s.id} style={{ borderBottom: "1px solid #e5e7eb" }}>
                <td style={td}>{s.month || "—"}</td>
                <td style={td}>{s.gross?.toFixed(2)}</td>
                <td style={td}>{s.deductions?.toFixed(2)}</td>
                <td style={td}>{s.tax?.toFixed(2)}</td>
                <td style={td}><strong>{s.net?.toFixed(2)}</strong></td>
                <td style={td}>
                  <button onClick={() => downloadPdf(s.id)} style={{ padding: "4px 10px", background: "#2563eb", color: "#fff", border: 0, borderRadius: 4, cursor: "pointer" }}>
                    ⬇ PDF
                  </button>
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
