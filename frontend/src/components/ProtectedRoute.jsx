import { Navigate, Outlet } from "react-router-dom";

export default function ProtectedRoute({ allowedRoles }) {
  const token = localStorage.getItem("token");
  const role = localStorage.getItem("role");
  const mustChange = localStorage.getItem("must_change_password") === "true";

  if (!token) return <Navigate to="/login" replace />;
  // Temporary password must be changed before anything else
  if (mustChange && window.location.pathname !== "/change-password")
    return <Navigate to="/change-password" replace />;
  if (allowedRoles && !allowedRoles.includes(role))
    return <Navigate to="/" replace />;

  return <Outlet />;
}
