import { FaceEnrollment } from "../../components/CameraCheckin";
import { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import api, {demoMode} from "../../api";
import {useAuth} from "../../context/useAuth";

export default function Employee360() {
  const { id } = useParams();
  const nav = useNavigate();
  const {user}=useAuth();
  const isHR=user?.role==="hr";
  const [emp, setEmp] = useState(null);
  const [err, setErr] = useState("");
  const [masters,setMasters]=useState({departments:[],designations:[]});
  const [form,setForm]=useState(null);
  const [saved,setSaved]=useState("");

  useEffect(() => {
    api.get(`/api/employees/${id}`).then(r => {setEmp(r.data);setForm({full_name:r.data.full_name,phone:r.data.phone||"",address:r.data.address||"",gender:r.data.gender||"",join_date:r.data.join_date,status:r.data.status});})
      .catch(e => setErr(e.response?.data?.detail || "Failed"));
  }, [id]);
  useEffect(()=>{if(isHR)Promise.all([api.get("/api/admin/departments"),api.get("/api/admin/designations")]).then(([d,g])=>setMasters({departments:d.data,designations:g.data})).catch(()=>{});},[isHR]);
  async function save(e){e.preventDefault();setSaved("");try{await api.put(`/api/employees/${id}`,form);const {data}=await api.get(`/api/employees/${id}`);setEmp(data);setSaved("Profile saved");}catch(e){setSaved(e.response?.data?.detail||"Save failed");}}

  if (err) return <p style={{ color: "crimson" }}>{err}</p>;
  if (!emp) return <p>Loading…</p>;

  return (
    <div>
      <button onClick={() => nav("/hr/employees")} style={{ marginBottom: 16 }}>← Back</button>
      <h2>{emp.full_name}</h2>
      <div style={{ background: "#fff", padding: 20, borderRadius: 12 }}>
        <p><strong>Code:</strong> {emp.code}</p>
        <p><strong>Email:</strong> {emp.email}</p>
        {isHR && <p><strong>Phone:</strong> {emp.phone || "—"}</p>}
        <p><strong>Department:</strong> {emp.department || "—"}</p>
        <p><strong>Designation:</strong> {emp.designation || "—"}</p>
        {isHR && <p><strong>Join Date:</strong> {emp.join_date}</p>}
        <p><strong>Status:</strong> {emp.status}</p>
      </div>
      {isHR && form && <form onSubmit={save} style={{background:"white",padding:20,marginTop:16,borderRadius:12,display:"grid",gap:12,maxWidth:600}}>
        <h3>HR employee profile</h3><p className="hint">Login email and employee code are read-only. Admin manages account security.</p>
        <label>Full name <input required value={form.full_name} onChange={e=>setForm({...form,full_name:e.target.value})}/></label>
        <label>Join date <input required type="date" value={form.join_date} onChange={e=>setForm({...form,join_date:e.target.value})}/></label>
        <label>Department <select value={form.department_id??masters.departments.find(d=>d.name===emp.department)?.id??""} onChange={e=>setForm({...form,department_id:e.target.value})}><option value="">Unassigned</option>{masters.departments.map(d=><option key={d.id} value={d.id}>{d.name}</option>)}</select></label>
        <label>Designation <select value={form.designation_id??masters.designations.find(d=>d.name===emp.designation)?.id??""} onChange={e=>setForm({...form,designation_id:e.target.value})}><option value="">Unassigned</option>{masters.designations.map(d=><option key={d.id} value={d.id}>{d.name}</option>)}</select></label>
        <label>Employment status <select value={form.status} onChange={e=>setForm({...form,status:e.target.value})}><option value="active">Active</option><option value="inactive">Inactive</option></select></label>
        {!demoMode && <><label>Phone <input value={form.phone} onChange={e=>setForm({...form,phone:e.target.value})}/></label><label>Address <textarea value={form.address} onChange={e=>setForm({...form,address:e.target.value})}/></label><label>Gender (optional) <input value={form.gender} onChange={e=>setForm({...form,gender:e.target.value})}/></label></>}
        <button type="submit">Save profile</button>{saved&&<p role="status">{saved}</p>}
      </form>}
            <FaceEnrollment key={id} employeeId={id} />
    </div>
  );
}