import { lazy, Suspense, useEffect, useState } from "react";
import api, { demoMode } from "../api";

const Camera = lazy(() => import("./CameraCheckin"));

export default function CheckIn({ onDone }) {
  const [policy, setPolicy] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.get("/api/attendance/policy").then(r => setPolicy(r.data))
      .catch(() => setError("Could not load the attendance zone. Reload this page."));
  }, []);

  async function submit() {
    setBusy(true);
    setError("");
    try {
      if (demoMode || policy?.publicDemo) {
        await api.post("/api/attendance/demo-check-in");
        await onDone();
        return;
      }
      if (!navigator.geolocation) throw new Error("Location needs HTTPS and browser support.");
      const { coords } = await new Promise((resolve, reject) =>
        navigator.geolocation.getCurrentPosition(resolve, reject,
          { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 }));
      if (coords.accuracy > 200) throw new Error("Location is too imprecise. Enable precise GPS and retry.");
      await api.post("/api/attendance/check-in", {
        lat: coords.latitude, lng: coords.longitude, accuracyM: coords.accuracy,
      });
      await onDone();
    } catch (e) {
      setError(e.response?.data?.detail || (e.code === 1
        ? "Allow location access in browser settings and try again." : e.message));
    } finally { setBusy(false); }
  }

  if (demoMode || policy?.publicDemo) return <div><button className="gps" disabled={busy || !policy} onClick={submit}>{busy ? "Recording…" : "Simulate check-in"}</button><p className="hint">Fictional attendance only. No camera or location access.</p>{error && <p role="alert">{error}</p>}</div>;
  if (policy?.requireFace && !policy.enrolled) return <p role="alert">Ask HR to enroll your face before checking in.</p>;
  if (policy?.requireFace) return <Suspense fallback="Loading camera..."><Camera onCheckedIn={onDone} /></Suspense>;
  return <div>
    <button className="gps" disabled={busy || !policy} onClick={submit}>
      {busy ? "Checking location..." : "Check in with location"}
    </button>
    {policy && <p className="hint">Office radius {policy.radius} m. Allow precise location for this check-in.</p>}
    {error && <p role="alert">{error}</p>}
  </div>;
}
