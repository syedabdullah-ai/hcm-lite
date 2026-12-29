import { useEffect, useRef, useState } from "react";
import api, { demoMode } from "../api";
import { useAuth } from "../context/useAuth";

export function FaceEnrollment({ employeeId }) {
  const url = "/api/attendance/faces/" + employeeId;
  const [enrolled, setEnrolled] = useState(null);
  const [error, setError] = useState("");
  const { user } = useAuth();
  useEffect(() => {
    let active = true;
    api.get(url).then(r => { if (active) setEnrolled(r.data.enrolled); })
      .catch(() => { if (active) setError("Unable to load enrollment status."); });
    return () => { active = false; };
  }, [url]);
  async function remove() {
    if (!confirm("Reset enrollment? This employee must sign in and enroll again before using attendance.")) return;
    try { await api.delete(url); setEnrolled(false); setError(""); }
    catch { setError("Reset failed. Please retry."); }
  }
  return <section className="face-panel">
    <h3>{demoMode ? "Simulated face enrollment" : "Face enrollment"}</h3>
    {error && <p role="alert">{error}</p>}
    <p role="status">{enrolled === null ? "Loading…" : enrolled ? "Enrolled — matching face and office location required." : "Pending — employee enrolls themself after sign-in."}</p>
    {enrolled && user?.role === "admin" && <button type="button" onClick={remove}>Reset enrollment</button>}
    {demoMode && <p className="hint">No real photos or biometric templates are collected.</p>}
  </section>;
}

function snapshot(video) {
  if (!video?.videoWidth) throw new Error("Wait for the camera preview.");
  const canvas = document.createElement("canvas");
  const scale = Math.min(1, 960 / Math.max(video.videoWidth, video.videoHeight));
  canvas.width = Math.round(video.videoWidth * scale);
  canvas.height = Math.round(video.videoHeight * scale);
  canvas.getContext("2d").drawImage(video, 0, 0, canvas.width, canvas.height);
  return new Promise((resolve, reject) => canvas.toBlob(blob => blob ? resolve(blob) :
    reject(new Error("Could not capture photo.")), "image/jpeg", 0.94));
}

export default function CameraCheckin({ enrollUrl, onCheckedIn }) {
  const video = useRef(null);
  const [open, setOpen] = useState(false);
  const [ready, setReady] = useState(false);
  const [busy, setBusy] = useState(false);
  const [photos, setPhotos] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open || demoMode) return;
    let cancelled = false;
    let stream;
    const stop = () => stream?.getTracks().forEach(track => track.stop());
    async function start() {
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: "user", width: { ideal: 960 }, height: { ideal: 720 } },
          audio: false,
        });
        if (cancelled) return stop();
        video.current.srcObject = stream;
        await video.current.play();
        if (!cancelled) setReady(true);
      } catch {
        stop();
        if (!cancelled) {
          setOpen(false);
          setError("Camera unavailable. Use HTTPS and allow camera access.");
        }
      }
    }
    start();
    return () => { cancelled = true; stop(); };
  }, [open]);

  function close() {
    setReady(false);
    setOpen(false);
    setPhotos([]);
  }

  async function capture() {
    setBusy(true);
    setError("");
    try {
      const body = new FormData();
      if (enrollUrl) {
        const frames = [...photos, await snapshot(video.current)];
        if (frames.length < 3) return setPhotos(frames);
        frames.forEach((photo, i) => body.append("images", photo, i + ".jpg"));
        body.append("consent", "true");
      } else {
        if (!navigator.geolocation) throw new Error("Enable precise location and use HTTPS.");
        const { coords } = await new Promise((resolve, reject) =>
          navigator.geolocation.getCurrentPosition(resolve, reject,
            { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 }));
        body.append("image", await snapshot(video.current), "checkin.jpg");
        body.append("lat", coords.latitude);
        body.append("lng", coords.longitude);
        body.append("accuracyM", coords.accuracy);
      }
      await api.post(enrollUrl || "/api/attendance/check-in-camera", body, {
        headers: { "Content-Type": "multipart/form-data" }, timeout: 30000,
      });
      close();
      await onCheckedIn();
    } catch (e) {
      setPhotos([]);
      setError(e.response?.data?.detail || e.message || "Please retry.");
    } finally { setBusy(false); }
  }

  if (demoMode) return <p className="demo-notice">Camera access is disabled.</p>;
  return <div className="face-camera">
    {!open && <button className="gps" onClick={() => { setOpen(true); setError(""); }}>
      {enrollUrl ? "Start enrollment" : "Check in with face and location"}
    </button>}
    {open && <>
      <video ref={video} muted playsInline />
      <p role="status">{busy ? "Processing..." : enrollUrl ?
        ["1 of 3 - Look straight ahead", "2 of 3 - Turn slightly left", "3 of 3 - Turn slightly right"][photos.length] :
        "Look at the camera and allow precise location."}</p>
      <button className="gps" disabled={busy || !ready} onClick={capture}>
        {enrollUrl ? (photos.length === 2 ? "Capture and enroll" : "Capture photo") : "Verify and check in"}
      </button>
      <button disabled={busy} onClick={close}>Cancel</button>
    </>}
    {error && <p role="alert">{error}</p>}
  </div>;
}
