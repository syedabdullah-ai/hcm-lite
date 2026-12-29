import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import api, { demoMode } from "../api";
import { useAuth } from "../context/useAuth";

export default function Login() {
  const nav = useNavigate();
  const { login } = useAuth();
  const [form, setForm] = useState({ email: "", password: "" });
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  // Fresh install → send Admin to first-run setup
  useEffect(() => {
    api.get("/api/setup/status")
      .then(({ data }) => { if (!data.setupComplete && !data.publicDemo && !demoMode) nav("/first-run", { replace: true }); })
      .catch(() => setErr("Backend unavailable. Wait a moment and retry login."));
  }, [nav]);

  const submit = async (e) => {
    e.preventDefault();
    setErr(""); setBusy(true);
    try {
      const { data } = await api.post("/api/auth/login", form);
      login(data);
      if (data.must_change_password) return nav("/change-password", { replace: true });
      nav(data.must_enroll_face ? "/employee/enroll" : "/dashboard", { replace: true });
    } catch (e) {
      setErr(e.response?.data?.detail || e.message || "Login failed");
    } finally { setBusy(false); }
  };

  return (
    <div style={{ maxWidth: 400, margin: "min(80px, 8vh) auto", padding: 24, border: "1px solid #ddd", borderRadius: 12 }}>
      <h2>HCM Lite — Login</h2>
      {demoMode && <p role="status" className="demo-notice">Fictional portfolio demo · Sign in with owner-issued test credentials only. Do not enter real employee or personal information.</p>}
      <form onSubmit={submit} style={{ display: "flex", flexDirection: "column", gap: 10 }}>
        <input type="email" placeholder={demoMode ? "Demo email (example.com)" : "Email"} autoComplete="username" required
          value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })}
          style={{ padding: 10, borderRadius: 6, border: "1px solid #ccc" }} />
        <input type="password" placeholder="Password" autoComplete="current-password" required
          value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })}
          style={{ padding: 10, borderRadius: 6, border: "1px solid #ccc" }} />
        {err && <div style={{ color: "crimson", fontSize: 14 }}>{err}</div>}
        <button disabled={busy} style={{ padding: 12, background: "#2563eb", color: "#fff", border: 0, borderRadius: 8 }}>
          {busy ? "Logging in…" : "Login"}
        </button>
      </form>
      <p style={{ fontSize: 13, color: "#64748b", marginTop: 16 }}>
        {demoMode ? "Registration and first-run setup are owner-managed. No live GPS or biometric collection." : "First time? The app will ask you to set up the company."}
      </p>
    </div>
  );
}
