const points = [-0.001, 0, 0.001];
export default function DemoZone({ radius, lat = 0, lng = 0, setPin, position }) {
  // Schematic fictional map. No network map tiles, actual visitor coordinates or GPS.
  const x = 150 + lng * 50000, y = 100 - lat * 50000;
  const r = Math.min(74, Math.max(12, Number(radius) / 3));
  const dy = position === "inside" ? r * .25 : position === "outside" ? r * 1.2 : r * .95;
  return <div className="demo-map">
    <svg viewBox="0 0 300 200" role="img" aria-label={`Fictional office zone, ${radius} metre radius`}>
      <rect width="300" height="200" fill="#e2e8f0" rx="8"/>
      {[25,75,125,175,225,275].map(u => <path key={u} d={`M${u} 0v200`} stroke="#fff" strokeWidth="9"/>)}
      {[25,75,125,175].map(v => <path key={v} d={`M0 ${v}h300`} stroke="#fff" strokeWidth="9"/>)}
      <rect x="10" y="85" width="52" height="32" rx="5" fill="#bbf7d0"/>
      <rect x="238" y="9" width="54" height="53" rx="5" fill="#bbf7d0"/>
      <circle cx={x} cy={y} r={r} stroke="#047857" strokeWidth="2" fill="#22c55e" fillOpacity=".19" />
      <circle cx={x} cy={y} r="6" fill="#065f46" stroke="#fff" strokeWidth="2" />
      <text x={x + 8} y={y - 8} fontSize="10" fill="#064e3b" fontWeight="bold">Office</text>
      {position && <circle cx={x} cy={Math.max(6,y-dy)} r="5" fill={position === "inside" ? "#2563eb" : "#dc2626"} stroke="#fff" strokeWidth="2"/>}
    </svg>
    <p className="hint">Fictional map, schematic scale · {radius} m attendance radius</p>
    {setPin && <div className="demo-pin-grid" aria-label="Mark fictional office pin">
      {points.slice().reverse().flatMap((a,i) => points.map((b,j) => <button key={`${a}:${b}`} aria-pressed={a === lat && b === lng} type="button" onClick={() => setPin(a,b)}>Pin {i*3+j+1}</button>))}
    </div>}
  </div>;
}
