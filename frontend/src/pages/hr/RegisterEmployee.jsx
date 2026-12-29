import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import api, { demoMode } from "../../api";

export default function RegisterEmployee() {
  const nav = useNavigate();
  const [form, setForm] = useState(() => ({
    full_name: "", email: "", code: "", department_id: "", designation_id: "",
    join_date: new Date().toLocaleDateString("sv-SE"), basic_salary: "", phone: "", address: "",
    gender: "",
  }));
  const [depts, setDepts] = useState([]);
  const [desigs, setDesigs] = useState([]);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    Promise.all([api.get("/api/admin/departments"), api.get("/api/admin/designations")])
      .then(([d, g]) => { setDepts(d.data); setDesigs(g.data); })
      .catch(() => {});
  }, []);

  const submit = async (e) => {
    e.preventDefault(); setErr(""); setBusy(true);
    try {
      const { data } = await api.post("/api/employees", form);
      alert(`Employee created! Temporary password: ${data.temp_password}`);
      nav("/hr/employees");
    } catch (e) {
      setErr(e.response?.data?.detail || "Failed");
    } finally { setBusy(false); }
  };

  const ch = (f) => (e) => setForm({ ...form, [f]: e.target.value });

  return (
    <div style={{ maxWidth: 600 }}>
      <h2>Register Employee</h2>
      {demoMode && <p className="demo-notice">Use a fictional name beginning “Demo ”, a DEMO- code, and an example.com email. Do not enter real employee data.</p>}
      <form onSubmit={submit} style={{ display: "flex", flexDirection: "column", gap: 10, background: "#fff", padding: 20, borderRadius: 12 }}>
        <input placeholder={demoMode ? "Demo Fictional Name" : "Full Name"} required value={form.full_name} onChange={ch("full_name")} style={inp} />
        <input type="email" placeholder={demoMode ? "fictional@example.com" : "Email"} required value={form.email} onChange={ch("email")} style={inp} />
        <input placeholder={demoMode ? "DEMO-002" : "Employee Code (e.g. EMP001)"} required value={form.code} onChange={ch("code")} style={inp} />
        <select required value={form.department_id} onChange={ch("department_id")} style={inp}>
          <option value="">Select Department</option>
          {depts.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}
        </select>
        <select required value={form.designation_id} onChange={ch("designation_id")} style={inp}>
          <option value="">Select Designation</option>
          {desigs.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}
        </select>
        <input type="date" required value={form.join_date} onChange={ch("join_date")} style={inp} />
        {!demoMode && <select value={form.gender} onChange={ch("gender")} style={inp}>
          <option value="">Gender (optional)</option>
          <option value="Male">Male</option>
          <option value="Female">Female</option>
          <option value="Other">Other</option>
        </select>}
        <input type="number" placeholder="Basic Salary" required value={form.basic_salary} onChange={ch("basic_salary")} style={inp} />
        {!demoMode && <><input placeholder="Phone (optional)" value={form.phone} onChange={ch("phone")} style={inp} />
        <textarea placeholder="Address (optional)" value={form.address} onChange={ch("address")} style={{ ...inp, minHeight: 60 }} /></>}
        {err && <div style={{ color: "crimson", fontSize: 14 }}>{err}</div>}
        <button disabled={busy} style={{ padding: 12, background: "#2563eb", color: "#fff", border: 0, borderRadius: 8 }}>
          {busy ? "Creating…" : "Create Employee + Login"}
        </button>
      </form>
    </div>
  );
}

const inp = { padding: 10, borderRadius: 6, border: "1px solid #ccc" };