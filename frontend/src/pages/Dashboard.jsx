import { useEffect } from "react";
import { useNavigate } from "react-router-dom";

export default function Dashboard() {
  const nav = useNavigate();
  const role = localStorage.getItem("role");

  useEffect(() => {
    if (role === "admin") nav("/admin/dashboard", { replace: true });
    else if (role === "hr") nav("/hr/dashboard", { replace: true });
    else nav("/employee/dashboard", { replace: true });
  }, [role, nav]);

  return <p>Loading dashboard…</p>;
}