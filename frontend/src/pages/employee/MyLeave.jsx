import useLoad from "../../useLoad";
import { useCallback, useState } from "react";
import api from "../../api";
import SmartLeave from "../../components/SmartLeave";

export default function MyLeave() {
  const [types, setTypes] = useState([]);
  const [balance, setBalance] = useState([]);
  const [history, setHistory] = useState([]);
  const [form, setForm] = useState({ leave_type_id: "", start_date: "", end_date: "", reason: "" });
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async (signal) => {
    const [t, b, h] = await Promise.all([
      api.get("/api/leave/types", { signal }),
      api.get("/api/leave/balance", { signal }),
      api.get("/api/leave/my", { signal }),
    ]);
    setTypes(t.data);
    setBalance(b.data);
    setHistory(h.data);
    if (t.data.length) setForm(f => f.leave_type_id ? f : { ...f, leave_type_id: t.data[0].id });
  }, []);

  useLoad(load, setErr);

  const apply = async (e) => {
    e.preventDefault();
    setErr(""); setBusy(true);
    try {
      await api.post("/api/leave/apply", form);
      setForm({ ...form, start_date: "", end_date: "", reason: "" });
      await load();
    } catch (e) {
      setErr(e.response?.data?.detail || "Failed");
    } finally { setBusy(false); }
  };

  const cancel = async (id) => {
    if (!confirm("Cancel this leave request?")) return;
    try { await api.delete(`/api/leave/${id}`); await load(); }
    catch (e) { alert(e.response?.data?.detail || "Failed"); }
  };

  return (
    <div>
      <h2>My Leave</h2>

      {/* Balance */}
      <div style={{ display: "flex", gap: 12, marginBottom: 20, flexWrap: "wrap" }}>
        {balance.map((b) => (
          <div key={b.type} style={{ background: "#fff", padding: 16, borderRadius: 10, minWidth: 160 }}>
            <div style={{ fontSize: 13, color: "#64748b" }}>{b.type}</div>
            <div style={{ fontSize: 24, fontWeight: 600 }}>{b.quota === null ? "∞" : b.quota - b.used}</div>
            <div style={{ fontSize: 12, color: "#94a3b8" }}>
              {b.quota === null ? "unpaid · unlimited" : `of ${b.quota} left`}
            </div>
          </div>
        ))}
      </div>

      {/* Smart leave — plain words → pre-filled form */}
      <SmartLeave onPrefill={(data) => setForm((f) => ({ ...f, ...data }))} />

      {/* Apply form */}
      <form onSubmit={apply} style={{ background: "#fff", padding: 20, borderRadius: 12, marginBottom: 20, display: "flex", flexDirection: "column", gap: 10 }}>
        <h3>Apply for Leave</h3>
        <select value={form.leave_type_id} onChange={(e) => setForm({ ...form, leave_type_id: e.target.value })}
          style={inp}>
          {types.map((t) => <option key={t.id} value={t.id}>{t.name}{t.unpaid ? " (unpaid)" : ""}</option>)}
        </select>
        <div style={{ display: "flex", gap: 10 }}>
          <input type="date" required value={form.start_date} onChange={(e) => setForm({ ...form, start_date: e.target.value })} style={{ ...inp, flex: 1 }} />
          <input type="date" required value={form.end_date} onChange={(e) => setForm({ ...form, end_date: e.target.value })} style={{ ...inp, flex: 1 }} />
        </div>
        <textarea placeholder="Reason (optional)" value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} style={{ ...inp, minHeight: 60 }} />
        {err && <div style={{ color: "crimson", fontSize: 14 }}>{err}</div>}
        <button disabled={busy} style={{ padding: 12, background: "#2563eb", color: "#fff", border: 0, borderRadius: 8, cursor: "pointer" }}>
          {busy ? "Submitting…" : "Apply"}
        </button>
      </form>

      {/* History */}
      <h3>History</h3>
      <table style={{ width: "100%", background: "#fff", borderCollapse: "collapse" }}>
        <thead><tr style={{ background: "#f1f5f9" }}>
          <th style={th}>Type</th><th style={th}>From</th><th style={th}>To</th><th style={th}>Days</th><th style={th}>Status</th><th style={th}></th>
        </tr></thead>
        <tbody>
          {history.map((r) => (
            <tr key={r.id} style={{ borderBottom: "1px solid #e5e7eb" }}>
              <td style={td}>{r.leave_type?.name || "—"}</td>
              <td style={td}>{r.start_date}</td>
              <td style={td}>{r.end_date}</td>
              <td style={td}>{r.days}</td>
              <td style={td}>
                <span style={{ padding: "2px 8px", borderRadius: 4, fontSize: 12, background: r.status === "approved" ? "#dcfce7" : r.status === "rejected" ? "#fee2e2" : "#fef9c3" }}>{r.status}</span>
              </td>
              <td style={td}>{r.status === "pending" && <button onClick={() => cancel(r.id)} style={{ padding: "4px 10px", background: "#ef4444", color: "#fff", border: 0, borderRadius: 4, cursor: "pointer" }}>Cancel</button>}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const inp = { padding: 10, borderRadius: 6, border: "1px solid #ccc" };
const th = { padding: 10, textAlign: "left" };
const td = { padding: 10 };