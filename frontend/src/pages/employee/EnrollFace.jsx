import { useState } from "react";
import { useNavigate } from "react-router-dom";
import api, { demoMode } from "../../api";
import CameraCheckin from "../../components/CameraCheckin";
import { useAuth } from "../../context/useAuth";
import SampleFace from "../../components/SampleFace";

export default function EnrollFace() {
  const navigate = useNavigate();
  const { logout } = useAuth();
  const [consent, setConsent] = useState(false);
  const [avatar, setAvatar] = useState("sample-a");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  function done() { navigate("/dashboard", { replace: true }); }
  async function enroll() {
    setBusy(true); setError("");
    try { await api.post("/api/attendance/demo-enroll", { avatar, consent: true }); done(); }
    catch (e) { setError(e.response?.data?.detail || "Unable to enroll. Please retry."); }
    finally { setBusy(false); }
  }
  return <main className="enroll-card">
    <p className="enroll-eyebrow">EMPLOYEE ONBOARDING · STEP 2</p>
    <h1>{demoMode ? "Simulate face enrollment" : "Enroll your face"}</h1>
    <p>{demoMode ? "Select a fictional sample identity to demonstrate first-login enrollment. This is a simulation, not biometric verification. Camera and location are never accessed." : "Your admin created your account. Before attendance, enroll three photos of your own face. The private server saves an encrypted template, not the original photos. Enrollment and office GPS must both match for check-in. This is not liveness or anti-spoofing verification."}</p>
    {demoMode && <div className="sample-faces">
      {["sample-a", "sample-b"].map(item => <button key={item} type="button" aria-pressed={avatar === item} onClick={() => setAvatar(item)}><SampleFace avatar={item} />Sample {item.endsWith("a") ? "A" : "B"}</button>)}
    </div>}
    <label className="enroll-consent"><input type="checkbox" checked={consent} onChange={e => setConsent(e.target.checked)} />{demoMode ? "I understand this uses fictional samples only." : "I consent to face template enrollment for attendance on this private system."}</label>
    {consent && (demoMode ? <button className="gps" disabled={busy} onClick={enroll}>{busy ? "Saving…" : "Enroll sample identity"}</button> : <CameraCheckin enrollUrl="/api/attendance/enroll-face" onCheckedIn={done} />)}
    {error && <p role="alert">{error}</p>}
    <button type="button" onClick={() => { logout(); navigate("/login", { replace: true }); }}>Sign out instead</button>
  </main>;
}
