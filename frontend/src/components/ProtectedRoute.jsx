import { useEffect, useState } from "react";
import { Navigate, Outlet, useLocation } from "react-router-dom";
import api from "../api";

export default function ProtectedRoute({ allowedRoles }) {
  const token = localStorage.getItem("token");
  const role = localStorage.getItem("role");
  const mustChange = localStorage.getItem("must_change_password") === "true";
  const { pathname } = useLocation();
  const [check, setCheck] = useState(null);
  const verify = !!token && !mustChange && !allowedRoles && role === "employee";
  useEffect(() => {
    if (!verify) return;
    let active = true;
    api.get("/api/attendance/policy").then(r => {
      if (active) setCheck({ token, pathname, enrolled: r.data.enrolled });
    }).catch(() => { if (active) setCheck({ token, pathname, error: true }); });
    return () => { active = false; };
  }, [verify, token, pathname]);
  if (!token) return <Navigate to="/login" replace />;
  if (mustChange) return <Navigate to="/change-password" replace />;
  if (allowedRoles && !allowedRoles.includes(role)) return <Navigate to="/" replace />;
  if (verify) {
    if (check?.token !== token || check?.pathname !== pathname) return <p role="status">Checking enrollment…</p>;
    if (check.error) return <p role="alert">Unable to verify enrollment. Reload to retry.</p>;
    if (!check.enrolled && pathname !== "/employee/enroll") return <Navigate to="/employee/enroll" replace />;
    if (check.enrolled && pathname === "/employee/enroll") return <Navigate to="/dashboard" replace />;
  } else if (pathname === "/employee/enroll" && role !== "employee") return <Navigate to="/dashboard" replace />;
  return <Outlet />;
}
