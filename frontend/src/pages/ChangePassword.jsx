import { useState } from "react";
import { useNavigate } from "react-router-dom";
import api, { demoMode } from "../api";
import { useAuth } from "../context/useAuth";

export default function ChangePassword() {
  const nav = useNavigate();
  const { user, login, logout } = useAuth();
  const [form, setForm] = useState({ new_password: "", confirm_password: "", current_password: "" });
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  if (!localStorage.getItem("token")) {
    nav("/login", { replace: true });
    return null;
  }

  const submit = async (e) => {
    e.preventDefault();
    setErr("");
    if (form.new_password !== form.confirm_password) return setErr("Passwords do not match");
    const min = demoMode ? 12 : 6;
    if (form.new_password.length < min) return setErr(`Password must be at least ${min} characters`);
    setBusy(true);
    try {
      const { data } = await api.post("/api/auth/change-password", form);
      login(data);
      nav(data.must_enroll_face ? "/employee/enroll" : "/dashboard", { replace: true });
    } catch (e) {
      setErr(e.response?.data?.detail || "Failed to change password");
    } finally { setBusy(false); }
  };

  return (
    <div style={{ maxWidth: 420, margin: "80px auto", padding: 24, border: "1px solid #ddd", borderRadius: 12 }}>
      <h2>🔒 Change your password</h2>
      <p style={{ color: "#64748b", fontSize: 14 }}>
        {user?.mustChangePassword ? "You signed in with a temporary password. Set a new one to continue." : "Confirm your current password and choose a new one."}
      </p>
      <form onSubmit={submit} style={{ display: "flex", flexDirection: "column", gap: 10 }}>
        {!user?.mustChangePassword && <input type="password" placeholder="Current password" autoComplete="current-password" required value={form.current_password} onChange={e=>setForm({...form,current_password:e.target.value})} style={inp} />}
        <input type="password" placeholder={demoMode ? "New password (min 12 chars)" : "New password (min 6 chars)"} minLength={demoMode ? 12 : 6} autoComplete="new-password" required
          value={form.new_password} onChange={(e) => setForm({ ...form, new_password: e.target.value })}
          style={inp} />
        <input type="password" placeholder="Confirm new password" required
          value={form.confirm_password} onChange={(e) => setForm({ ...form, confirm_password: e.target.value })}
          style={inp} />
        {err && <div style={{ color: "crimson", fontSize: 14 }}>{err}</div>}
        <button disabled={busy} style={{ padding: 12, background: "#2563eb", color: "#fff", border: 0, borderRadius: 8 }}>
          {busy ? "Saving…" : "Set password & continue"}
        </button>
        <button type="button" onClick={() => { logout(); nav("/login", { replace: true }); }}
          style={{ padding: 8, background: "transparent", color: "#64748b", border: 0, cursor: "pointer" }}>
          Sign out instead
        </button>
      </form>
    </div>
  );
}

const inp = { padding: 10, borderRadius: 6, border: "1px solid #ccc" };
