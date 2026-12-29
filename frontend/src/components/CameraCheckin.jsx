import { useEffect, useRef, useState } from "react";
import api, { demoMode } from "../api";

export function FaceEnrollment({ employeeId }) {
  const url = "/api/attendance/faces/" + employeeId;
  const [enrolled, setEnrolled] = useState(null);
  const [consent, setConsent] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    if (demoMode) return;
    let active = true;
    api.get(url).then(r => { if (active) setEnrolled(r.data.enrolled); })
      .catch(() => { if (active) setError("Unable to load enrollment status."); });
    return () => { active = false; };
  }, [url]);

  async function remove() {
    if (!confirm("Remove this employee's face template? GPS-only check-in will be available unless face verification is mandatory.")) return;
    try {
      await api.delete(url);
      setEnrolled(false);
      setConsent(false);
      setError("");
    } catch { setError("Removal failed. Please retry."); }
  }

  if (demoMode) return <p className="demo-notice">Face verification is disabled in the fictional public demo.</p>;
  return <section className="face-panel">
    <h3>Face verification</h3>
    {error && <p role="alert">{error}</p>}
    {enrolled === true && <>
      <p role="status">Enrolled. Check-in requires a matching face and office location.</p>
      <button onClick={remove}>Remove face template</button>
    </>}
    {enrolled === false && <>
      <p>Verify the employee in person. Three photos are processed on the company server. Only an encrypted face template is saved for attendance.</p>
      <label><input type="checkbox" checked={consent} onChange={e => setConsent(e.target.checked)} /> The employee agrees to face enrollment for attendance.</label>
      {consent && <CameraCheckin enrollUrl={url} onCheckedIn={() => setEnrolled(true)} />}
    </>}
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
