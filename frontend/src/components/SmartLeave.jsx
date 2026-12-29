import { useState } from "react";
import api, { demoMode } from "../api";

export default function SmartLeave({ onPrefill }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  const parse = async () => {
    if (!text.trim()) return;
    setBusy(true); setErr("");
    try {
      const { data } = await api.post("/api/ai/smart-leave", { text });
      onPrefill(data);  // pre-fill the leave form
      setText("");
    } catch (e) { setErr(e.response?.data?.detail || "The AI couldn't understand. Fill the form manually."); }
    finally { setBusy(false); }
  };

  if (demoMode) return <p className="demo-notice">Use the manual fictional leave form. External AI is disabled in the public demo.</p>;
  return (
    <div style={{ marginBottom: 16 }}>
      <p style={{ fontSize: 14, color: "#64748b" }}>Or just type it: "I need next Monday and Tuesday off for my sister's wedding"</p>
      <div style={{ display: "flex", gap: 8 }}>
        <input value={text} onChange={(e) => setText(e.target.value)} placeholder="Describe your leave in plain words…" style={{ flex: 1, padding: 10, border: "1px solid #cbd5e1", borderRadius: 8 }} />
        <button onClick={parse} disabled={busy} style={{ padding: "10px 16px", background: "#2563eb", color: "#fff", border: 0, borderRadius: 8 }}>
          {busy ? "Thinking…" : "Fill with AI"}
        </button>
      </div>
      {err && <p style={{ color: "crimson", fontSize: 13 }}>{err}</p>}
    </div>
  );
}