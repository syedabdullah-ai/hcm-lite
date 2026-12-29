import { useEffect, useState } from "react";
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, PieChart, Pie, Cell, Legend,
} from "recharts";
import api from "../../api";
import StatCard from "../../components/StatCard";

const COLORS = ["#2563eb", "#16a34a", "#f59e0b", "#dc2626", "#8b5cf6", "#0ea5e9"];

export default function AdminDashboard() {
  const [data, setData] = useState(null);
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
    api.get("/api/analytics/admin")
      .then((r) => setData(r.data))
      .catch((e) => setErr(e.response?.data?.detail || "Failed to load dashboard"));
  }, []);

  if (err) return <p style={{ color: "crimson" }}>{err}</p>;
  if (!data) return <p>Loading…</p>;

  const k = data.kpi;
  const gender = Object.entries(data.gender_split)
    .filter(([, v]) => v > 0)
    .map(([name, value]) => ({ name: name[0].toUpperCase() + name.slice(1), value }));

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <h2>Company Dashboard</h2>
        <button onClick={summarize} disabled={summarizing}
          style={{ padding: "10px 18px", background: "#2563eb", color: "#fff", border: 0, borderRadius: 8, cursor: "pointer" }}>
          {summarizing ? "Thinking…" : "✨ Summarize"}
        </button>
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

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(200px, 1fr))", gap: 12, marginBottom: 20 }}>
        <StatCard title="Headcount" value={k.headcount} />
        <StatCard title="Attrition YTD" value={`${k.attrition_ytd}%`} accent={k.attrition_ytd > 10 ? "#dc2626" : "#16a34a"} />
        <StatCard title="Payroll Cost (YTD)" value={`Rs ${k.payroll_cost.toLocaleString()}`} />
        <StatCard title="Avg Salary (gross)" value={k.avg_salary == null ? "Private cohort" : `Rs ${Math.round(k.avg_salary).toLocaleString()}`} />
        <StatCard title="Avg Tenure" value={`${k.avg_tenure_months.toFixed(1)} mo`} />
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16 }}>
        <div style={card}>
          <h3 style={{ marginTop: 0 }}>Headcount by Department</h3>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={data.headcount_by_dept}>
              <XAxis dataKey="department" fontSize={12} />
              <YAxis allowDecimals={false} fontSize={12} />
              <Tooltip />
              <Bar dataKey="headcount" fill="#2563eb" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div style={card}>
          <h3 style={{ marginTop: 0 }}>Payroll Cost by Month</h3>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={data.payroll_by_month}>
              <XAxis dataKey="month" fontSize={12} />
              <YAxis fontSize={12} />
              <Tooltip formatter={(v) => `Rs ${Number(v).toLocaleString()}`} />
              <Bar dataKey="gross" fill="#16a34a" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div style={card}>
          <h3 style={{ marginTop: 0 }}>Avg Gross by Designation</h3>
          {data.avg_salary_by_designation.length===0 && <p className="hint">Small private cohorts are hidden.</p>}
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={data.avg_salary_by_designation}>
              <XAxis dataKey="designation" fontSize={12} />
              <YAxis fontSize={12} />
              <Tooltip formatter={(v) => `Rs ${Number(v).toLocaleString()}`} />
              <Bar dataKey="avg_gross" fill="#8b5cf6" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div style={card}>
          <h3 style={{ marginTop: 0 }}>Gender Split</h3>
          {gender.length === 0 ? (
            <p style={{ color: "#888" }}>No gender data yet</p>
          ) : (
            <ResponsiveContainer width="100%" height={240}>
              <PieChart>
                <Pie data={gender} dataKey="value" nameKey="name" outerRadius={80} label>
                  {gender.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
                </Pie>
                <Legend />
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>

      <div style={{ ...card, marginTop: 16 }}>
        <h3 style={{ marginTop: 0 }}>Recent Activity (Audit Feed)</h3>
        {data.audit_feed.length === 0 ? (
          <p style={{ color: "#888" }}>No activity yet</p>
        ) : (
          <ul style={{ margin: 0, paddingLeft: 18, fontSize: 14 }}>
            {data.audit_feed.map((a, i) => (
              <li key={i} style={{ marginBottom: 4 }}>
                <strong>{a.action}</strong> on {a.entity}
                {a.actor_email ? ` by ${a.actor_email}` : ""}
                {a.at ? ` · ${new Date(a.at).toLocaleString()}` : ""}
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}

const card = { background: "#fff", padding: 20, borderRadius: 12, border: "1px solid #e2e8f0" };
