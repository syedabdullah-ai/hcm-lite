export default function SampleFace({ avatar }) {
  const isA = avatar === "sample-a";
  return <svg className="sample-face" aria-hidden="true" viewBox="0 0 100 100">
    <rect width="100" height="100" rx="18" fill={isA ? "#dbeafe" : "#fef3c7"}/>
    <path d="M20 94q3-29 30-29t30 29" fill={isA ? "#2563eb" : "#b45309"}/>
    <circle cx="50" cy="43" r="23" fill={isA ? "#c08457" : "#f1b896"}/>
    <path d={isA ? "M27 42q0-35 25-28t22 29q-4-16-15-17l-32 16" : "M25 44q-4-30 25-29 25 0 26 32L68 31 35 32z"} fill="#334155"/>
    <circle cx="41" cy="44" r="3" fill="#0f172a"/><circle cx="59" cy="44" r="3" fill="#0f172a"/>
    <path d="M44 56q6 6 12 0" fill="none" stroke="#713f12" strokeWidth="2" strokeLinecap="round"/>
  </svg>;
}
