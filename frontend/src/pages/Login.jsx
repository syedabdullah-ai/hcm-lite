import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import api from "../api";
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
      .then(({ data }) => { if (!data.setupComplete) nav("/first-run", { replace: true }); })
      .catch(() => {});
  }, [nav]);

  const submit = async (e) => {
    e.preventDefault();
    setErr(""); setBusy(true);
    try {
      const { data } = await api.post("/api/auth/login", form);
      login(data);
      if (data.must_change_password) return nav("/change-password", { replace: true });
      nav("/dashboard", { replace: true });
    } catch (e) {
      setErr(e.response?.data?.detail || "Login failed");
    } finally { setBusy(false); }
  };

  return (
    <div style={{ maxWidth: 400, margin: "80px auto", padding: 24, border: "1px solid #ddd", borderRadius: 12 }}>
      <h2>HCM Lite — Login</h2>
      <form onSubmit={submit} style={{ display: "flex", flexDirection: "column", gap: 10 }}>
        <input type="email" placeholder="Email" required
          value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })}
          style={{ padding: 10, borderRadius: 6, border: "1px solid #ccc" }} />
        <input type="password" placeholder="Password" required
          value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })}
          style={{ padding: 10, borderRadius: 6, border: "1px solid #ccc" }} />
        {err && <div style={{ color: "crimson", fontSize: 14 }}>{err}</div>}
        <button disabled={busy} style={{ padding: 12, background: "#2563eb", color: "#fff", border: 0, borderRadius: 8 }}>
          {busy ? "Logging in…" : "Login"}
        </button>
      </form>
      <p style={{ fontSize: 13, color: "#64748b", marginTop: 16 }}>
        First time? The app will ask you to set up the company.
      </p>
    </div>
  );
}
