import { useEffect, useState } from "react";
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Legend, PieChart, Pie, Cell,
} from "recharts";
import api from "../../api";
import StatCard from "../../components/StatCard";

const COLORS = ["#2563eb", "#f59e0b", "#dc2626", "#16a34a", "#8b5cf6"];

export default function HRDashboard() {
  const [data, setData] = useState(null);
  const [depts, setDepts] = useState([]);
  const [filters, setFilters] = useState({ from: "", to: "", department: "" });
  const [err, setErr] = useState("");
  const [bullets, setBullets] = useState([]);
  const [summarizing, setSummarizing] = useState(false);
  const [aiErr, setAiErr] = useState("");

  const summarize = async () => {
    if (!data) return;
    setSummarizing(true); setAiErr("");
    try {
      const { data: res } = await api.post("/api/ai/summary", { kpi: data.kpi });
      setBullets(res.bullets || []);
    } catch (e) {
      setAiErr(e.response?.data?.detail || "AI summary failed");
    } finally { setSummarizing(false); }
  };

  useEffect(() => {
    api.get("/api/admin/departments").then((r) => setDepts(r.data)).catch(() => {});
  }, []);

  useEffect(() => {
    const q = new URLSearchParams();
    if (filters.from) q.set("from", filters.from);
    if (filters.to) q.set("to", filters.to);
    if (filters.department) q.set("department", filters.department);
    api.get(`/api/analytics/hr?${q.toString()}`)
      .then((r) => setData(r.data))
      .catch((e) => setErr(e.response?.data?.detail || "Failed to load dashboard"));
  }, [filters]);

  if (err) return <p style={{ color: "crimson" }}>{err}</p>;
  if (!data) return <p>Loading…</p>;

  const k = data.kpi;
  const leavePie = data.leave_utilization
    .filter((l) => l.used > 0)
    .map((l) => ({ name: l.type, value: l.used }));

  return (
    <div>
      <h2>HR Dashboard</h2>

      {/* Filters */}
      <div style={{ display: "flex", gap: 10, marginBottom: 16, flexWrap: "wrap", alignItems: "center" }}>
        <label style={{ fontSize: 13, color: "#64748b" }}>From</label>
        <input type="date" value={filters.from} onChange={(e) => setFilters({ ...filters, from: e.target.value })} style={inp} />
        <label style={{ fontSize: 13, color: "#64748b" }}>To</label>
        <input type="date" value={filters.to} onChange={(e) => setFilters({ ...filters, to: e.target.value })} style={inp} />
        <select value={filters.department} onChange={(e) => setFilters({ ...filters, department: e.target.value })} style={inp}>
          <option value="">All departments</option>
          {depts.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
        </select>
        <button onClick={() => setFilters({ from: "", to: "", department: "" })} style={btnReset}>Reset</button>
        <button onClick={summarize} disabled={summarizing} style={{ ...btnReset, background: "#2563eb", color: "#fff" }}>
          {summarizing ? "Thinking…" : "✨ Summarize"}
        </button>
        <span style={{ fontSize: 12, color: "#94a3b8" }}>
          {data.range.from} → {data.range.to}
        </span>
      </div>

      {(bullets.length > 0 || aiErr) && (
        <div style={{ ...card, marginBottom: 16, background: "#f8fafc" }}>
          <strong style={{ fontSize: 13 }}>AI insights {bullets.length ? "· AI-generated" : ""}</strong>
          {aiErr && <p style={{ color: "crimson", fontSize: 13, margin: "6px 0 0" }}>{aiErr}</p>}
          <ul style={{ margin: "8px 0 0", paddingLeft: 18, fontSize: 14 }}>
            {bullets.map((b, i) => <li key={i}>{b}</li>)}
          </ul>
        </div>
      )}

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(170px, 1fr))", gap: 12, marginBottom: 20 }}>
        <StatCard title="Headcount" value={k.headcount} />
        <StatCard title="Attendance Rate" value={`${k.attendance_rate}%`} accent={k.attendance_rate >= 90 ? "#16a34a" : "#f59e0b"} />
        <StatCard title="Late %" value={`${k.late_pct}%`} />
        <StatCard title="Absenteeism" value={`${k.absenteeism}%`} accent="#dc2626" />
        <StatCard title="Pending Leave Approvals" value={k.pending_leaves} accent={k.pending_leaves ? "#f59e0b" : "#16a34a"} />
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1.4fr 1fr", gap: 16 }}>
        <div style={card}>
          <h3 style={{ marginTop: 0 }}>Attendance Trend</h3>
          {data.trend.length === 0 ? (
            <p style={{ color: "#888" }}>No records in range</p>
          ) : (
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={data.trend}>
                <XAxis dataKey="date" fontSize={11} tickFormatter={(d) => d.slice(5)} />
                <YAxis allowDecimals={false} fontSize={12} />
                <Tooltip />
                <Legend />
                <Bar dataKey="present" stackId="a" fill="#16a34a" />
                <Bar dataKey="late" stackId="a" fill="#f59e0b" />
                <Bar dataKey="absent" stackId="a" fill="#dc2626" />
              </BarChart>
            </ResponsiveContainer>
          )}
        </div>

        <div style={card}>
          <h3 style={{ marginTop: 0 }}>Leave Used by Type</h3>
          {leavePie.length === 0 ? (
            <p style={{ color: "#888" }}>No approved leave in range</p>
          ) : (
            <ResponsiveContainer width="100%" height={260}>
              <PieChart>
                <Pie data={leavePie} dataKey="value" nameKey="name" outerRadius={85} label>
                  {leavePie.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
                </Pie>
                <Legend />
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          )}
        </div>

        <div style={card}>
          <h3 style={{ marginTop: 0 }}>Absenteeism by Department (%)</h3>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={data.absenteeism_by_dept}>
              <XAxis dataKey="department" fontSize={12} />
              <YAxis unit="%" fontSize={12} />
              <Tooltip />
              <Bar dataKey="rate" fill="#dc2626" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div style={card}>
          <h3 style={{ marginTop: 0 }}>Top 5 Late-Comers</h3>
          {data.top_late.length === 0 ? (
            <p style={{ color: "#888" }}>No late records in range</p>
          ) : (
            <table style={{ width: "100%", borderCollapse: "collapse" }}>
              <thead><tr style={{ background: "#f1f5f9" }}>
                <th style={th}>Employee</th><th style={th}>Late Days</th>
              </tr></thead>
              <tbody>
                {data.top_late.map((r) => (
                  <tr key={r.employee_id} style={{ borderBottom: "1px solid #e5e7eb" }}>
                    <td style={td}>{r.employee_name}</td>
                    <td style={td}>{r.late_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>

      <div style={{ ...card, marginTop: 16 }}>
        <h3 style={{ marginTop: 0 }}>Leave Utilization (approved ÷ quota)</h3>
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead><tr style={{ background: "#f1f5f9" }}>
            <th style={th}>Type</th><th style={th}>Used (days)</th><th style={th}>Quota / employee</th><th style={th}>%</th>
          </tr></thead>
          <tbody>
            {data.leave_utilization.map((l) => (
              <tr key={l.type} style={{ borderBottom: "1px solid #e5e7eb" }}>
                <td style={td}>{l.type}</td>
                <td style={td}>{l.used}</td>
                <td style={td}>{l.quota === null ? "∞ (unpaid)" : l.quota}</td>
                <td style={td}>{l.pct === null ? "—" : `${l.pct}%`}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

const inp = { padding: 8, borderRadius: 6, border: "1px solid #ccc", fontSize: 14 };
const btnReset = { padding: "8px 14px", background: "#e2e8f0", border: 0, borderRadius: 6, cursor: "pointer" };
const card = { background: "#fff", padding: 20, borderRadius: 12, border: "1px solid #e2e8f0" };
const th = { padding: 8, textAlign: "left" };
const td = { padding: 8 };
