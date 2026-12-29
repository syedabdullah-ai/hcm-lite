import { lazy, Suspense, useEffect, useState } from "react";
import api, { demoMode } from "../api";
import DemoZone from "./DemoZone";
import SampleFace from "./SampleFace";

const Camera = lazy(() => import("./CameraCheckin"));

export default function CheckIn({ onDone }) {
  const [policy, setPolicy] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [avatar, setAvatar] = useState("sample-a");
  const [position, setPosition] = useState("inside");

  useEffect(() => {
    api.get("/api/attendance/policy").then(r => setPolicy(r.data))
      .catch(() => setError("Could not load the attendance zone. Reload this page."));
  }, []);

  async function submit() {
    setBusy(true);
    setError("");
    try {
      if (demoMode || policy?.publicDemo) {
        await api.post("/api/attendance/demo-check-in", { avatar, position });
        await onDone();
        return;
      }
      throw new Error("Face and location are both required.");
    } catch (e) {
      setError(e.response?.data?.detail || (e.code === 1
        ? "Allow location access in browser settings and try again." : e.message));
    } finally { setBusy(false); }
  }

  if (demoMode || policy?.publicDemo) return <section className="demo-attendance">
    <p className="demo-notice">Simulated face and location checks — no real camera or GPS.</p>
    <DemoZone radius={policy?.radius || 150} lat={policy?.officeLat || 0} lng={policy?.officeLng || 0} position={position} />
    <label>Fictional location <select value={position} onChange={e => setPosition(e.target.value)}>
      <option value="inside">Inside office radius</option><option value="outside">Outside office radius</option><option value="boundary">Boundary / uncertain location</option>
    </select></label>
    <p>Choose the sample identity presented for check-in.</p>
    <div className="sample-faces">{["sample-a","sample-b"].map(item => <button key={item} type="button" aria-pressed={avatar===item} onClick={() => setAvatar(item)}><SampleFace avatar={item}/>Sample {item.endsWith("a") ? "A" : "B"}</button>)}</div>
    <button className="gps" disabled={busy || !policy?.enrolled} onClick={submit}>{busy ? "Checking…" : "Verify sample & simulate check-in"}</button>
    {error && <p role="alert">{error}</p>}
  </section>;
  if (!policy) return <p role="status">{error || "Loading attendance policy…"}</p>;
  if (!policy.enrolled) return <p role="alert">Complete first-login enrollment before checking in.</p>;
  return <Suspense fallback="Loading camera…"><Camera onCheckedIn={onDone} /></Suspense>;
}
