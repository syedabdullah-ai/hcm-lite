import { useEffect, useRef, useState } from "react";
import L from "leaflet";
import { demoMode } from "../api";
import "leaflet/dist/leaflet.css";

export default function OfficeZone({ form, setForm }) {
  const host = useRef(null);
  const layers = useRef(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const { office_lat: lat, office_lng: lng, radius_m: radius } = form;
  const selected = lat !== "" && lng !== "" && !(demoMode && Number(lat)===0 && Number(lng)===0);

  useEffect(() => {
    const map = L.map(host.current, { scrollWheelZoom: true, maxZoom: 19 })
      .setView([24.8607, 67.0011], 12);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>',
      maxNativeZoom: 19, maxZoom: 19,
    }).on("tileerror", () => setError("Map tiles unavailable. Check your connection.")).addTo(map);
    const circle = L.circle([0,0], { radius: 150, color: "#047857", fillOpacity: .18, weight: 2 });
    const pin = L.circleMarker([0,0], { radius: 7, color: "white", fillColor: "#065f46", fillOpacity: 1 });
    const choose = point => {
      const p = point.wrap();
      setForm(old => ({ ...old, office_lat: p.lat, office_lng: p.lng }));
    };
    map.on("click", e => choose(e.latlng));
    layers.current = { map, circle, pin, choose };
    const observer = new ResizeObserver(() => map.invalidateSize());
    observer.observe(host.current);
    return () => { observer.disconnect(); map.remove(); layers.current = null; };
  }, [setForm]);

  useEffect(() => {
    if (!selected || !layers.current) return;
    const { map, circle, pin } = layers.current;
    circle.setLatLng([lat,lng]).setRadius(Math.min(10000, Math.max(10, Number(radius)))).addTo(map);
    pin.setLatLng([lat,lng]).addTo(map);
    map.fitBounds(circle.getBounds(), { padding: [24,24], maxZoom: 19, animate: false });
  }, [lat,lng,radius,selected]);

  function locate() {
    if (demoMode) return;
    if (!navigator.geolocation) return setError("Location unavailable. Tap the map instead.");
    setBusy(true);
    setError("");
    navigator.geolocation.getCurrentPosition(({ coords }) => {
      layers.current?.choose(L.latLng(coords.latitude, coords.longitude));
      setBusy(false);
    }, () => { setBusy(false); setError("Could not locate you. Tap your office on the map."); },
    { enableHighAccuracy: true, timeout: 12000 });
  }

  return <section className="zone">
    {!demoMode && <button type="button" disabled={busy} onClick={locate}>{busy ? "Locating..." : "Use my location"}</button>}
    {demoMode && <p className="demo-notice">Portfolio simulation: select a public landmark as a fictional office. Do not mark a home or actual employee location. Interactive OpenStreetMap tiles show the selected public area; your device GPS is never accessed.</p>}
    <p>Pan and zoom, then click the office location. The green circle shows the allowed radius.</p>
    <div ref={host} style={{ height: 300, borderRadius: 12, isolation: "isolate" }} />
    {error && <p role="alert">{error}</p>}
    <p aria-live="polite">{selected ? "Office centre selected" : "Choose a point to continue"}</p>
    <label>Radius in metres <input required type="number" min="10" max="10000" value={radius}
      onChange={e => setForm({ ...form, radius_m: e.target.value })} /></label>
    <input aria-label="Zone radius in metres" type="range" min="10" max="10000" value={radius || 10}
      onChange={e => setForm({ ...form, radius_m: Number(e.target.value) })} />
    {[50,100,150,300,500].map(r => <button type="button" key={r} aria-pressed={Number(radius) === r}
      onClick={() => setForm({ ...form, radius_m: r })}>{r} m</button>)}
  </section>;
}
