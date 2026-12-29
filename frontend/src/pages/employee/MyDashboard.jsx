import useLoad from "../../useLoad";
import CheckIn from "../../components/CheckIn";
import { useCallback, useState } from "react";
import { Link } from "react-router-dom";
import api from "../../api";

export default function MyDashboard() {
  const [profile, setProfile] = useState(null);
  const [localDay] = useState(() => new Date());
  const [today, setToday] = useState(null);
  const [history, setHistory] = useState([]);
  const [balance, setBalance] = useState([]);
  const [lastSlip, setLastSlip] = useState(null);
  const [announcements, setAnnouncements] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async (signal) => {
    try {
      const [me, t, hist, bal, slips, ann, notif] = await Promise.all([
        api.get("/api/auth/me", { signal }),
        api.get("/api/attendance/today", { signal }),
        api.get("/api/attendance/me", { signal }),
        api.get("/api/leave/balance", { signal }),
        api.get("/api/payroll/my-payslips", { signal }),
        api.get("/api/announcements", { signal }),
        api.get("/api/notifications", { signal }),
      ]);
      setProfile(me.data);
      setToday(t.data);
      setHistory(hist.data || []);
      setBalance(bal.data || []);
      setLastSlip(slips.data?.[0] || null);
      setAnnouncements((ann.data || []).slice(0, 3));
      setNotifications((notif.data || []).slice(0, 5));
    } catch (e) { if (signal?.aborted) return;
      setErr(e.response?.data?.detail || "Failed to load dashboard");
    }
  }, []);

  const markRead = async () => {
    try {
      await api.post("/api/notifications/read-all");
      setNotifications((n) => n.map((x) => ({ ...x, read: true })));
    } catch { /* non-fatal */ }
  };

  useLoad(load, setErr);

  // hours worked this week (Mon–Sun) from own records
  const weekHours = (() => {
    const now = localDay;
    const monday = new Date(now);
    monday.setDate(now.getDate() - ((now.getDay() + 6) % 7));
    const mondayIso = monday.toISOString().slice(0, 10);
    let h = 0;
    for (const r of history) {
      if (r.date >= mondayIso && r.check_in && r.check_out) {
        h += (new Date(r.check_out) - new Date(r.check_in)) / 3600000;
      }
    }
    return h;
  })();

  const action = async (path) => {
    setBusy(true); setErr("");
    try {
      await api.post(`/api/attendance/${path}`);
      await load();
    } catch (e) { setErr(e.response?.data?.detail || "Failed"); }
    finally { setBusy(false); }
  };

  const fmtTime = (iso) => iso ? new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "—";
  const leaveLeft = balance.reduce((s, b) => (b.quota === null ? s : s + (b.quota - b.used)), 0);

  return (
    <div>
      <h2>My Dashboard</h2>
      {err && <p style={{ color: "crimson" }}>{err}</p>}

      {/* KPI Cards */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(200px, 1fr))", gap: 12, marginBottom: 20 }}>
        <Stat title="Hours This Week" value={`${weekHours.toFixed(1)} / 40 h`} />
        <Stat title="Late Count (this month)" value={profile?.late_count || 0} />
        <Stat title="Leave Left" value={leaveLeft + " days"} />
        <Stat title="Last Payslip" value={lastSlip ? `Rs ${lastSlip.net?.toFixed(0)}` : "—"} />
      </div>

      {/* Check-in widget */}
      <div style={card}>
        <h3 style={{ margin: 0 }}>Today — {localDay.toLocaleDateString()}</h3>
        <p><strong>Check-in:</strong> {fmtTime(today?.check_in)}</p>
        <p><strong>Check-out:</strong> {fmtTime(today?.check_out)}</p>
        <p><strong>Status:</strong> {today?.status || "not checked in"}</p>
        <div style={{ display: "flex", gap: 10, marginTop: 10 }}>
          {!today?.check_in && <CheckIn onDone={load} />}
          <button disabled={busy || !today?.check_in || today?.check_out} onClick={() => action("check-out")} style={btnRed}>Check Out</button>
        </div>
      </div>

      {/* Announcements */}
      <h3 style={{ marginTop: 24 }}>Announcements</h3>
      {announcements.length === 0 ? (
        <p style={{ color: "#888" }}>No announcements</p>
      ) : announcements.map(a => (
        <div key={a.id} style={annCard}>
          <strong>{a.title}</strong>
          <p style={{ margin: "4px 0", color: "#475569" }}>{a.body}</p>
          <small style={{ color: "#94a3b8" }}>{a.author} · {new Date(a.created_at).toLocaleDateString()}</small>
        </div>
      ))}

      {/* Notifications */}
      <h3 style={{ marginTop: 24 }}>
        Notifications
        {notifications.some((n) => !n.read) && (
          <button onClick={markRead} style={{ marginLeft: 12, padding: "4px 10px", background: "#e2e8f0", border: 0, borderRadius: 6, fontSize: 12, cursor: "pointer" }}>
            Mark all read
          </button>
        )}
      </h3>
      {notifications.length === 0 ? (
        <p style={{ color: "#888" }}>No notifications</p>
      ) : notifications.map((n) => (
        <div key={n.id} style={{ ...annCard, borderLeft: n.read ? "#cbd5e1" : "#2563eb", opacity: n.read ? 0.7 : 1 }}>
          <strong>{n.title}</strong>
          <p style={{ margin: "4px 0", color: "#475569" }}>{n.body}</p>
          <small style={{ color: "#94a3b8" }}>{n.created_at ? new Date(n.created_at).toLocaleString() : ""}</small>
        </div>
      ))}

      <div style={{ marginTop: 20, display: "flex", gap: 12 }}>
        <Link to="/employee/leave" style={linkBtn}>Apply Leave</Link>
        <Link to="/employee/payslips" style={linkBtn}>My Payslips</Link>
        <Link to="/employee/profile" style={linkBtn}>My Profile</Link>
      </div>
    </div>
  );
}

function Stat({ title, value }) {
  return (
    <div style={{ background: "#fff", padding: 16, borderRadius: 12 }}>
      <div style={{ fontSize: 12, color: "#64748b" }}>{title}</div>
      <div style={{ fontSize: 24, fontWeight: 700 }}>{value}</div>
    </div>
  );
}

const card = { background: "#fff", padding: 20, borderRadius: 12, marginBottom: 16 };
const annCard = { background: "#fff", padding: 14, borderRadius: 10, marginBottom: 10, borderLeft: "4px solid #2563eb" };

const btnRed = { padding: "10px 16px", background: "#dc2626", color: "#fff", border: 0, borderRadius: 6, cursor: "pointer" };
const linkBtn = { padding: "10px 16px", background: "#e2e8f0", color: "#000", borderRadius: 6, textDecoration: "none" };