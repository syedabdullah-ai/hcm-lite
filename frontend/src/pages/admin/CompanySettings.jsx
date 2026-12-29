import OfficeZone from "../../components/OfficeZone";
import { useEffect, useState } from "react";
import api from "../../api";

export default function CompanySettings() {
  const [form, setForm] = useState({
    company_name: "", office_start: "09:00", grace_minutes: 15,
    weekend: "Sat-Sun", office_lat: "", office_lng: "", radius_m: 150,
  });
  const [err, setErr] = useState("");
  const [saved, setSaved] = useState(null);
  const [loaded, setLoaded] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.get("/api/admin/settings").then(r => { setForm(old => ({ ...old, ...r.data })); setLoaded(true); }).catch(() => setErr("Could not load settings. Reload to retry."));
  }, []);

  const ch = (f) => (e) => setForm({ ...form, [f]: e.target.value });

  const submit = async (e) => {
    e.preventDefault(); setErr(""); setSaved(null); setBusy(true);
    try {
      await api.put("/api/admin/settings", form);
      setSaved(form);
    } catch (e) { setErr(e.response?.data?.detail || "Failed"); }
    finally { setBusy(false); }
  };

  if (!loaded) return <p role="status">{err || "Loading settings..."}</p>;

  return (
    <div style={{ maxWidth: 780 }}>
      <h2>Company Settings</h2>
      <form onSubmit={submit} style={card}>
        <h3 style={groupHead}>Company</h3>
        <Field label="Company Name" hint="Shown on dashboards, payslips and announcements.">
          <input placeholder="e.g. Saylani Mass IT" value={form.company_name} onChange={ch("company_name")} style={inp} />
        </Field>

        <h3 style={groupHead}>Working Hours</h3>
        <Field label="Office Start Time" hint="Shift starts at this time (used with the grace period below).">
          <input type="time" value={form.office_start} onChange={ch("office_start")} style={inp} />
        </Field>
        <Field label="Grace Period (minutes)" hint={`Employees arriving after start time + this many minutes are marked Late.`}>
          <input type="number" min="0" max="120" required value={form.grace_minutes} onChange={ch("grace_minutes")} style={inp} />
        </Field>
        <Field label="Weekend" hint='Weekly off days, e.g. "Sat-Sun" — these days are not counted for leave or working days.'>
          <input placeholder="Sat-Sun" value={form.weekend} onChange={ch("weekend")} style={inp} />
        </Field>

        <h3>Attendance zone</h3>
        <OfficeZone form={form} setForm={setForm} />

        {err && <div style={{ color: "crimson" }}>{err}</div>}
        {saved === form && <div style={{ color: "green" }}>✔ Saved</div>}
        <button disabled={busy || form.office_lat === ""} style={btn}>{busy ? "Saving…" : "Save Settings"}</button>
      </form>
    </div>
  );
}

function Field({ label, hint, children }) {
  return (
    <label style={{ display: "block" }}>
      <div style={{ fontSize: 13, fontWeight: 600, color: "#0f172a", marginBottom: 4 }}>{label}</div>
      {children}
      <div style={{ fontSize: 12, color: "#64748b", marginTop: 3 }}>{hint}</div>
    </label>
  );
}

const card = { background: "#fff", padding: 20, borderRadius: 12, display: "flex", flexDirection: "column", gap: 14 };
const groupHead = { margin: "6px 0 0", fontSize: 14, textTransform: "uppercase", letterSpacing: 0.5, color: "#2563eb", borderBottom: "1px solid #e2e8f0", paddingBottom: 4 };
const inp = { padding: 10, borderRadius: 6, border: "1px solid #ccc", width: "100%", boxSizing: "border-box" };
const btn = { padding: 12, background: "#2563eb", color: "#fff", border: 0, borderRadius: 8, cursor: "pointer" };