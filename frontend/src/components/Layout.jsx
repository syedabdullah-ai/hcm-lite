import { Outlet } from "react-router-dom";
import Sidebar from "./Sidebar";
import AIChatPanel from "./AIChatPanel";
import AnnouncementBanner from "./AnnouncementBanner";
import { useState } from "react";
import { demoMode } from "../api";

export default function Layout() {
  const [aiOpen, setAiOpen] = useState(false);

  return (
    <div className="hcm-layout">
      <Sidebar />
      <main className="hcm-main" style={{ background: "#f8fafc", minHeight: "100vh" }}>
        {demoMode && <p className="demo-notice" role="status">Fictional portfolio demo · No real employee information, payroll, location or biometrics. External AI disabled.</p>}
        <AnnouncementBanner />
        <Outlet />
        <button onClick={() => setAiOpen(true)} style={aiBtn}>
          {demoMode ? "Ask demo assistant" : "🤖 Ask AI"}
        </button>
        {aiOpen && <AIChatPanel onClose={() => setAiOpen(false)} />}
      </main>
    </div>
  );
}

const aiBtn = {
  position: "fixed",
  bottom: 24,
  right: 24,
  padding: "12px 18px",
  background: "#2563eb",
  color: "#fff",
  border: 0,
  borderRadius: 24,
  cursor: "pointer",
  boxShadow: "0 4px 12px rgba(0,0,0,0.2)",
};