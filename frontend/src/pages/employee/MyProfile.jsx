import { useEffect, useState } from "react";
import api, { demoMode } from "../../api";

export default function MyProfile() {
  const [emp, setEmp] = useState(null);
  const [form, setForm] = useState({ phone: "", address: "" });
  const [err, setErr] = useState("");
  const [ok, setOk] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.get("/api/auth/me")
      .then(({ data }) => {
        setEmp(data);
        setForm({ phone: data.phone || "", address: data.address || "" });
      })
      .catch((e) => setErr(e.response?.data?.detail || "Failed to load profile"));
  }, []);

  const submit = async (e) => {
    e.preventDefault(); setErr(""); setOk(false); setBusy(true);
    try {
      await api.put(`/api/employees/${emp.id}`, form);
      setOk(true);
    } catch (e) { setErr(e.response?.data?.detail || "Failed"); }
    finally { setBusy(false); }
  };

  if (err && !emp) return <p style={{ color: "crimson" }}>{err}</p>;
  if (!emp) return <p>Loading…</p>;

  return (
    <div style={{ maxWidth: 600 }}>
      <h2>My Profile</h2>

      <div style={card}>
        <h3 style={{ margin: 0 }}>{emp.full_name}</h3>
        <p style={{ margin: "4px 0", color: "#64748b" }}>{emp.email}</p>
        <hr />
        <p><strong>Code:</strong> {emp.code}</p>
        <p><strong>Department:</strong> {emp.department || "—"}</p>
        <p><strong>Designation:</strong> {emp.designation || "—"}</p>
        <p><strong>Join Date:</strong> {emp.join_date}</p>
        <p><strong>Status:</strong> {emp.status}</p>
      </div>

      {demoMode ? <p className="demo-notice">Contact details are not collected in this public demo.</p> : <form onSubmit={submit} style={{ ...card, marginTop: 16 }}>
        <h3 style={{ margin: 0 }}>Edit Contact Info</h3>
        <input placeholder="Phone" value={form.phone}
          onChange={(e) => setForm({ ...form, phone: e.target.value })} style={inp} />
        <textarea placeholder="Address" value={form.address}
          onChange={(e) => setForm({ ...form, address: e.target.value })}
          style={{ ...inp, minHeight: 80 }} />
        {err && <div style={{ color: "crimson", fontSize: 14 }}>{err}</div>}
        {ok && <div style={{ color: "green", fontSize: 14 }}>✔ Saved</div>}
        <button disabled={busy} style={btn}>{busy ? "Saving…" : "Save"}</button>
      </form>}
    </div>
  );
}

const card = { background: "#fff", padding: 20, borderRadius: 12, display: "flex", flexDirection: "column", gap: 10 };
const inp = { padding: 10, borderRadius: 6, border: "1px solid #ccc" };
const btn = { padding: 12, background: "#2563eb", color: "#fff", border: 0, borderRadius: 8, cursor: "pointer", fontWeight: 600 };