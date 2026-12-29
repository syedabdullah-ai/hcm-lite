import { useState } from "react";
import api, { demoMode } from "../../api";
import { useAuth } from "../../context/useAuth";

export default function CSVImport() {
  const {user}=useAuth();
  const canImport=user?.role==="admin";
  const [file, setFile] = useState(null);
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  const upload = async (dryRun) => {
    if (!file) return;
    setBusy(true); setErr(""); setResult(null);
    const formData = new FormData();
    formData.append("file", file);
    try {
      const { data } = await api.post(`/api/employees/import?dry_run=${dryRun}`, formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setResult(data);
    } catch (e) { setErr(e.response?.data?.detail || "Failed"); }
    finally { setBusy(false); }
  };

  return (
    <div>
      <h2>{canImport ? "CSV Account Import" : "Employee Export"}</h2>
      {demoMode && <p className="demo-notice">{canImport ? "CSV upload is disabled in the fictional public demo. Create sample accounts individually." : "Export contains fictional records only."}</p>}
      {canImport && <p>Account CSV columns: <code>full_name, email, code, department, designation, join_date</code>. HR sets salary and private profile information.</p>}

      {canImport && !demoMode && <input type="file" accept=".csv" onChange={(e) => setFile(e.target.files[0])} style={{ marginBottom: 16 }} />}

      <div style={{ display: "flex", gap: 10 }}>
        {canImport && !demoMode && <><button onClick={() => upload(true)} disabled={busy || !file} style={btn("#2563eb")}>
          {busy ? "Checking…" : "Dry Run"}
        </button>
        <button onClick={() => upload(false)} disabled={busy || !file || !result?.dry_run} style={btn("#16a34a")}>
          Import
        </button></>}
        {!canImport && <a href={`${api.defaults.baseURL.replace(/\/$/, "")}/api/employees/export`}
           onClick={(e) => {
             e.preventDefault();
             const token = localStorage.getItem("token");
             fetch(`${api.defaults.baseURL.replace(/\/$/, "")}/api/employees/export`, {
               headers: { Authorization: `Bearer ${token}` },
             }).then((r) => { if (!r.ok) throw new Error("Export failed"); return r.blob(); }).then((b) => {
               const url = URL.createObjectURL(b);
               const a = document.createElement("a");
               a.href = url; a.download = "employees.csv"; a.click();
               URL.revokeObjectURL(url);
             }).catch(() => alert("Export failed"));
           }}
           style={{ ...btn("#e2e8f0"), color: "#000", textDecoration: "none", display: "inline-block" }}>
          ⬇ Export CSV
        </a>}
      </div>

      {err && <p style={{ color: "crimson" }}>{err}</p>}
      {result && (
        <div style={{ marginTop: 16, background: "#fff", padding: 16, borderRadius: 12 }}>
          <p><strong>Valid:</strong> {result.valid} | <strong>Errors:</strong> {result.errors?.length || 0} | <strong>Created:</strong> {result.created || 0}</p>
          {result.credentials?.length > 0 && <details>
            <summary>Temporary passwords (share privately before leaving)</summary>
            {result.credentials.map(c => <p key={c.email}>{c.email} <code>{c.password}</code></p>)}
          </details>}
          {result.errors?.length > 0 && (
            <ul>
              {result.errors.map((e, i) => (
                <li key={i} style={{ color: "crimson" }}>Row {e.row}: {e.errors.join(", ")}</li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}

const btn = (bg) => ({ padding: "10px 16px", background: bg, color: "#fff", border: 0, borderRadius: 6, cursor: "pointer" });