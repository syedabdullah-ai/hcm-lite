import { FaceEnrollment } from "../../components/CameraCheckin";
import { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import api from "../../api";

export default function Employee360() {
  const { id } = useParams();
  const nav = useNavigate();
  const [emp, setEmp] = useState(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    api.get(`/api/employees/${id}`).then(r => setEmp(r.data))
      .catch(e => setErr(e.response?.data?.detail || "Failed"));
  }, [id]);

  if (err) return <p style={{ color: "crimson" }}>{err}</p>;
  if (!emp) return <p>Loading…</p>;

  return (
    <div>
      <button onClick={() => nav("/hr/employees")} style={{ marginBottom: 16 }}>← Back</button>
      <h2>{emp.full_name}</h2>
      <div style={{ background: "#fff", padding: 20, borderRadius: 12 }}>
        <p><strong>Code:</strong> {emp.code}</p>
        <p><strong>Email:</strong> {emp.email}</p>
        <p><strong>Phone:</strong> {emp.phone || "—"}</p>
        <p><strong>Department:</strong> {emp.department || "—"}</p>
        <p><strong>Designation:</strong> {emp.designation || "—"}</p>
        <p><strong>Join Date:</strong> {emp.join_date}</p>
        <p><strong>Status:</strong> {emp.status}</p>
      </div>
      <FaceEnrollment key={id} employeeId={id} />
    </div>
  );
}