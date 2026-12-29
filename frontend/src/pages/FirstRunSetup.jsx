import OfficeZone from "../components/OfficeZone";
import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import api, { demoMode } from "../api";

export default function FirstRunSetup() {
  const nav = useNavigate();
  const [checking, setChecking] = useState(true);
  const [form, setForm] = useState({
    companyName: "",
    adminEmail: "",
    adminPassword: "",
    confirm: "",
    office_lat: "",
    office_lng: "",
    radius_m: 150,
  });
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.get("/api/setup/status")
      .then(({ data }) => { if (data.setupComplete || data.publicDemo || demoMode) nav("/login", { replace: true }); })
      .catch(() => {})
      .finally(() => setChecking(false));
  }, [nav]);

  const ch = (f) => (e) => setForm({ ...form, [f]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setErr("");
    if (form.adminPassword !== form.confirm) return setErr("Passwords do not match");
    if (form.adminPassword.length < 6) return setErr("Password must be at least 6 characters");
    setBusy(true);
    try {
      await api.post("/api/setup", {
        company_name: form.companyName,
        admin_email: form.adminEmail,
        admin_password: form.adminPassword,
        office_lat: parseFloat(form.office_lat),
        office_lng: parseFloat(form.office_lng),
        radius_m: parseInt(form.radius_m, 10),
      });
      nav("/login", { replace: true });
    } catch (e) {
      setErr(e.response?.data?.detail || "Setup failed");
    } finally { setBusy(false); }
  };

  if (demoMode) return <p role="status" style={{padding:24}}>Hosted demo setup is managed by the owner. <a href="/login">Go to login</a></p>;
  if (checking) return <div style={{ padding: 40 }}>Checking setup…</div>;

  return (
    <div style={{ maxWidth: 720, margin: "40px auto", padding: 24 }}>
      <h1>🏢 HCM Lite — First Run Setup</h1>
      <p style={{ color: "#64748b" }}>
        This install is empty. Create the company and the Admin account to begin.
      </p>
      <form onSubmit={submit} style={{ display: "flex", flexDirection: "column", gap: 10, background: "#fff", padding: 20, borderRadius: 12 }}>
        <h3 style={{ margin: "4px 0" }}>Company</h3>
        <input placeholder="Company name" required value={form.companyName} onChange={ch("companyName")} style={inp} />

        <h3 style={{ margin: "12px 0 4px" }}>Admin account</h3>
        <input type="email" placeholder="Admin email" required value={form.adminEmail} onChange={ch("adminEmail")} style={inp} />
        <input type="password" placeholder="Admin password (min 6 chars)" required value={form.adminPassword} onChange={ch("adminPassword")} style={inp} />
        <input type="password" placeholder="Confirm password" required value={form.confirm} onChange={ch("confirm")} style={inp} />

        <h3>Attendance zone</h3>
        <OfficeZone form={form} setForm={setForm} />

        {err && <div style={{ color: "crimson", fontSize: 14 }}>{err}</div>}
        <button disabled={busy || form.office_lat === ""} style={btn}>
          {busy ? "Creating…" : "Create company + Admin"}
        </button>
      </form>
    </div>
  );
}

const inp = { padding: 10, borderRadius: 6, border: "1px solid #ccc" };
const btn = { padding: 12, background: "#2563eb", color: "#fff", border: 0, borderRadius: 8, cursor: "pointer" };
