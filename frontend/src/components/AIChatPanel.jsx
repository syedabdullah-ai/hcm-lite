import { useState, useRef, useEffect } from "react";
import api, { demoMode } from "../api";

export default function AIChatPanel({ onClose }) {
  const [msgs, setMsgs] = useState([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const bottomRef = useRef(null);

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: "smooth" }); }, [msgs]);

  const send = async () => {
    const q = input.trim();
    if (!q || busy) return;
    setInput("");
    setMsgs((m) => [...m, { role: "user", text: q }]);
    setBusy(true);
    try {
      const { data } = await api.post("/api/ai/chat", { message: q });
      setMsgs((m) => [...m, { role: "ai", text: data.answer }]);
    } catch (e) {
      setMsgs((m) => [...m, { role: "ai", text: e.response?.data?.detail || "AI error — please try again." }]);
    } finally { setBusy(false); }
  };

  return (
    <div style={styles.panel}>
      <div style={styles.header}>
        <strong>{demoMode ? "Demo data assistant" : "🤖 AI Assistant"}</strong>
        <button onClick={onClose} style={styles.close}>✕</button>
      </div>

      <div style={styles.body}>
        {msgs.length === 0 && (
          <div style={{ color: "#888", fontSize: 13 }}>
            <p>{demoMode ? "Ask about fictional headcount, attendance, leave or payroll. Never enter personal data." : "Poocho kuch bhi:"}</p>
            <ul style={{ paddingLeft: 18 }}>
              <li>"Who is on leave today?"</li>
              <li>"How many sick leaves do I have left?"</li>
              <li>"Who came late most often this month?"</li>
            </ul>
          </div>
        )}
        {msgs.map((m, i) => (
          <div key={i} style={m.role === "user" ? styles.user : styles.ai}>
            {m.role === "ai" && <div style={{ fontSize: 10, color: "#94a3b8", marginBottom: 2 }}>{demoMode ? "Rule-based demo · no external AI" : "AI · generated"}</div>}
            <div>{m.text}</div>
          </div>
        ))}
        {busy && <div style={{ color: "#888", fontSize: 13 }}>Thinking…</div>}
        <div ref={bottomRef} />
      </div>

      <div style={styles.inputRow}>
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && send()}
          placeholder={demoMode ? "Ask about demo data…" : "Ask anything…"}
          style={styles.input}
        />
        <button onClick={send} disabled={busy} style={styles.send}>Send</button>
      </div>
    </div>
  );
}

const styles = {
  panel: { position: "fixed", bottom: 80, right: 24, width: "min(380px, calc(100vw - 40px))", height: "min(520px, calc(100vh - 110px))", background: "#fff", borderRadius: 12, boxShadow: "0 8px 32px rgba(0,0,0,0.2)", display: "flex", flexDirection: "column", zIndex: 1000 },
  header: { display: "flex", justifyContent: "space-between", padding: 12, borderBottom: "1px solid #e5e7eb", alignItems: "center" },
  close: { background: "none", border: 0, cursor: "pointer", fontSize: 16 },
  body: { flex: 1, overflowY: "auto", padding: 12, display: "flex", flexDirection: "column", gap: 8 },
  user: { alignSelf: "flex-end", background: "#2563eb", color: "#fff", padding: 10, borderRadius: 10, maxWidth: "80%", fontSize: 14 },
  ai: { alignSelf: "flex-start", background: "#f1f5f9", padding: 10, borderRadius: 10, maxWidth: "85%", fontSize: 14 },
  inputRow: { display: "flex", gap: 8, padding: 12, borderTop: "1px solid #e5e7eb" },
  input: { flex: 1, padding: 10, border: "1px solid #cbd5e1", borderRadius: 8, fontSize: 14 },
  send: { padding: "10px 16px", background: "#2563eb", color: "#fff", border: 0, borderRadius: 8, cursor: "pointer", fontWeight: 600 },
};