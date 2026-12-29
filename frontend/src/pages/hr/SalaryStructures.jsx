import { useEffect, useState } from "react";
import api from "../../api";

export default function SalaryStructures() {
  const [employees, setEmployees] = useState([]);
  const [selected, setSelected] = useState(null);
  const [form, setForm] = useState({ basic: "" });
  const [err, setErr] = useState("");
  const [ok, setOk] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.get("/api/employees?limit=200")
      .then(r => setEmployees(r.data.items || []))
      .catch(() => {});
  }, []);

  const loadStructure = async (emp) => {
    setSelected(emp);
    setForm({ basic: "" });
    setErr(""); setOk(false);
    try {
      const { data } = await api.get(`/api/payroll/structure/${emp.id}`);
      setForm({ basic: data.basic });
    } catch {
      // no structure set yet — leave blank
    }
  };

  const save = async (e) => {
    e.preventDefault();
    if (!selected) return;
    setErr(""); setOk(false); setBusy(true);
    try {
      await api.put(`/api/payroll/structure/${selected.id}`, {
        basic: Number(form.basic),
      });
      setOk(true);
    } catch (e) {
      setErr(e.response?.data?.detail || "Failed");
    } finally { setBusy(false); }
  };

  const basic = Number(form.basic) || 0;
  const gross = (basic * 1.5).toFixed(2);

  return (
    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20 }}>
      <div>
        <h2>Employees</h2>
        <div style={{ background: "#fff", borderRadius: 12, maxHeight: 500, overflowY: "auto" }}>
          {employees.map(emp => (
            <div key={emp.id} onClick={() => loadStructure(emp)}
              style={{
                padding: 12, cursor: "pointer", borderBottom: "1px solid #e5e7eb",
                background: selected?.id === emp.id ? "#eff6ff" : "transparent",
              }}>
              <strong>{emp.full_name}</strong>
              <div style={{ fontSize: 12, color: "#64748b" }}>{emp.code} · {emp.department || "—"}</div>
            </div>
          ))}
        </div>
      </div>

      <div>
        <h2>Salary Structure</h2>
        {!selected ? (
          <p style={{ color: "#888" }}>Select an employee</p>
        ) : (
          <form onSubmit={save} style={{ background: "#fff", padding: 20, borderRadius: 12, display: "flex", flexDirection: "column", gap: 10 }}>
            <h3 style={{ margin: 0 }}>{selected.full_name}</h3>
            <label style={{ fontSize: 13, color: "#64748b" }}>Basic Salary (Rs)</label>
            <input type="number" required value={form.basic}
              onChange={e => setForm({ basic: e.target.value })} style={inp} />
            {basic > 0 && (
              <div style={{ background: "#f8fafc", padding: 12, borderRadius: 8, fontSize: 14 }}>
                <div><strong>HRA (40%):</strong> Rs {(basic * 0.40).toFixed(2)}</div>
                <div><strong>Medical (10%):</strong> Rs {(basic * 0.10).toFixed(2)}</div>
                <div><strong>Gross:</strong> Rs {gross}</div>
              </div>
            )}
            {err && <div style={{ color: "crimson", fontSize: 14 }}>{err}</div>}
            {ok && <div style={{ color: "green", fontSize: 14 }}>✔ Saved</div>}
            <button disabled={busy} style={btn}>{busy ? "Saving…" : "Save Salary"}</button>
          </form>
        )}
      </div>
    </div>
  );
}

const inp = { padding: 10, borderRadius: 6, border: "1px solid #ccc" };
const btn = { padding: 12, background: "#2563eb", color: "#fff", border: 0, borderRadius: 8, cursor: "pointer", fontWeight: 600 };