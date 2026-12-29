import useLoad from "../../useLoad";
import CheckIn from "../../components/CheckIn";
import { useCallback, useState } from "react";
import api from "../../api";


export default function MyAttendance() {
  const [localDay] = useState(() => new Date());
  const [today, setToday] = useState(null);
  const [history, setHistory] = useState([]);
  const [corrections, setCorrections] = useState([]);
  const [cform, setCform] = useState({ date: localDay.toLocaleDateString("sv-SE"), check_in: "", check_out: "", reason: "" });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");

  const load = useCallback(async (signal) => {
    try {
      const [t, h, c] = await Promise.all([
        api.get("/api/attendance/today", { signal }),
        api.get("/api/attendance/me", { signal }),
        api.get("/api/attendance/corrections/mine", { signal }),
      ]);
      setToday(t.data);
      setHistory(h.data || []);
      setCorrections(c.data || []);
    } catch (e) { if (signal?.aborted) return;
      setErr(e.response?.data?.detail || "Failed to load");
    }
  }, []);

  useLoad(load, setErr);

  const action = async (path) => {
    setBusy(true); setErr("");
    try {
      await api.post(`/api/attendance/${path}`);
      await load();
    } catch (e) {
      setErr(e.response?.data?.detail || "Failed");
    } finally { setBusy(false); }
  };

  const requestCorrection = async (e) => {
    e.preventDefault(); setErr(""); setOk(""); setBusy(true);
    try {
      await api.post("/api/attendance/corrections", cform);
      setOk("Correction requested — waiting for HR approval");
      setCform({ ...cform, check_in: "", check_out: "", reason: "" });
      await load();
    } catch (e) {
      setErr(e.response?.data?.detail || "Failed");
    } finally { setBusy(false); }
  };

  const fmtTime = (iso) => iso ? new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "—";

  return (
    <div>
      <h2>My Attendance</h2>
      {err && <p style={{ color: "crimson" }}>{err}</p>}

      <div style={{ background: "#fff", padding: 20, borderRadius: 12, marginBottom: 20 }}>
        <h3>Today — {localDay.toLocaleDateString()}</h3>
        <p><strong>Check-in:</strong> {fmtTime(today?.check_in)}</p>
        <p><strong>Check-out:</strong> {fmtTime(today?.check_out)}</p>
        <p><strong>Status:</strong> {today?.status || "not checked in"}</p>
        <div style={{ display: "flex", flexWrap: "wrap", alignItems: "flex-start", gap: 10, marginTop: 12 }}>
          {!today?.check_in && <CheckIn onDone={load} />}
          <button disabled={busy || !today?.check_in || today?.check_out} onClick={() => action("check-out")}
            style={btn("#dc2626")}>Check Out</button>
        </div>
      </div>



      <h3>History</h3>
      <table style={{ width: "100%", background: "#fff", borderCollapse: "collapse" }}>
        <thead><tr style={{ background: "#f1f5f9" }}>
          <th style={th}>Date</th><th style={th}>In</th><th style={th}>Out</th><th style={th}>Status</th>
        </tr></thead>
        <tbody>
          {history.map((r) => (
            <tr key={r.id} style={{ borderBottom: "1px solid #e5e7eb" }}>
              <td style={td}>{r.date}</td>
              <td style={td}>{fmtTime(r.check_in)}</td>
              <td style={td}>{fmtTime(r.check_out)}</td>
              <td style={td}>{r.status}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <h3 style={{ marginTop: 24 }}>Request a Correction</h3>
      <p style={{ color: "#64748b", fontSize: 13 }}>
        Wrong time on a past day? Ask HR to fix it — you can’t edit attendance yourself.
      </p>
      <form onSubmit={requestCorrection} style={{ background: "#fff", padding: 20, borderRadius: 12, display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center" }}>
        <input type="date" required value={cform.date} onChange={(e) => setCform({ ...cform, date: e.target.value })} style={inp} />
        <input type="time" placeholder="Check-in" value={cform.check_in} onChange={(e) => setCform({ ...cform, check_in: e.target.value })} style={inp} />
        <input type="time" placeholder="Check-out" value={cform.check_out} onChange={(e) => setCform({ ...cform, check_out: e.target.value })} style={inp} />
        <input placeholder="Reason" required value={cform.reason} onChange={(e) => setCform({ ...cform, reason: e.target.value })} style={{ ...inp, flex: 1, minWidth: 200 }} />
        <button disabled={busy} style={btn("#2563eb")}>{busy ? "Sending…" : "Request"}</button>
        {ok && <span style={{ color: "green", fontSize: 14 }}>{ok}</span>}
      </form>

      {corrections.length > 0 && (
        <>
          <h3 style={{ marginTop: 24 }}>My Correction Requests</h3>
          <table style={{ width: "100%", background: "#fff", borderCollapse: "collapse" }}>
            <thead><tr style={{ background: "#f1f5f9" }}>
              <th style={th}>Date</th><th style={th}>New In</th><th style={th}>New Out</th><th style={th}>Reason</th><th style={th}>Status</th>
            </tr></thead>
            <tbody>
              {corrections.map((c) => (
                <tr key={c.id} style={{ borderBottom: "1px solid #e5e7eb" }}>
                  <td style={td}>{c.date}</td>
                  <td style={td}>{fmtTime(c.check_in)}</td>
                  <td style={td}>{fmtTime(c.check_out)}</td>
                  <td style={td}>{c.reason}</td>
                  <td style={td}>
                    <span style={{ padding: "2px 8px", borderRadius: 4, fontSize: 12,
                      background: c.status === "approved" ? "#dcfce7" : c.status === "rejected" ? "#fee2e2" : "#fef9c3" }}>
                      {c.status}{c.comment ? ` · ${c.comment}` : ""}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </div>
  );
}

const inp = { padding: 10, borderRadius: 6, border: "1px solid #ccc" };

const th = { padding: 10, textAlign: "left" };
const td = { padding: 10 };
const btn = (bg) => ({ padding: "10px 16px", background: bg, color: "#fff", border: 0, borderRadius: 6, cursor: "pointer" });