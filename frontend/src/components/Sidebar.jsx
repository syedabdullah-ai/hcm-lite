import { NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../context/useAuth";

const menus = {
  admin: [
    { to: "/admin/dashboard", label: "Dashboard" },
    { to: "/admin/company", label: "Company Settings" },
    { to: "/admin/departments", label: "Departments" },
    { to: "/admin/designations", label: "Designations" },
    { to: "/admin/leave-types", label: "Leave Types" },
    { to: "/admin/holidays", label: "Holidays" },
    { to: "/admin/users", label: "Users & Logins" },
    { to: "/hr/employees", label: "Employees" },
    { to: "/hr/employees/register", label: "Register Employee" },
    { to: "/hr/csv", label: "CSV Import / Export" },
    { to: "/hr/leave", label: "Leave Approvals" },
    { to: "/hr/attendance", label: "Attendance Board" },
    { to: "/admin/payroll", label: "Finalize Payroll" },
    { to: "/admin/announcements", label: "Announcements" },
    { to: "/admin/audit", label: "Audit Log" },
  ],
  hr: [
    { to: "/hr/dashboard", label: "Dashboard" },
    { to: "/hr/employees", label: "Employees" },
    { to: "/hr/attendance", label: "Attendance Board" },
    { to: "/hr/leave", label: "Leave Approvals" },
    { to: "/hr/salary", label: "Salary Structures" },
    { to: "/hr/payroll", label: "Payroll Run" },
    { to: "/hr/announcements", label: "Announcements" },
  ],
  employee: [
    { to: "/employee/dashboard", label: "My Dashboard" },
    { to: "/employee/attendance", label: "My Attendance" },
    { to: "/employee/leave", label: "My Leave" },
    { to: "/employee/payslips", label: "My Payslips" },
    { to: "/employee/profile", label: "My Profile" },
  ],
};

export default function Sidebar() {
  const { user, logout: clearSession } = useAuth();
  const role = user?.role || "employee";
  const nav = useNavigate();

  const logout = () => {
    clearSession();
    nav("/login", { replace: true });
  };

  return (
    <aside className="hcm-sidebar" style={styles.aside}>
      <h2 style={styles.brand}>HCM Lite</h2>
      <p style={styles.role}>Role: {role}</p>
      <nav style={styles.nav}>
        {(menus[role] || menus.employee).map((m) => (
          <NavLink
            key={m.to}
            to={m.to}
            style={({ isActive }) => ({
              ...styles.link,
              background: isActive ? "#2563eb" : "transparent",
            })}
          >
            {m.label}
          </NavLink>
        ))}
      </nav>
      <button onClick={logout} style={styles.logout}>
        Logout
      </button>
    </aside>
  );
}

const styles = {
  aside: {
    width: 240,
    minHeight: "100vh",
    background: "#1e293b",
    color: "#fff",
    padding: 16,
    display: "flex",
    flexDirection: "column",
  },
  brand: { margin: 0, fontSize: 20 },
  role: { color: "#94a3b8", fontSize: 13, margin: "4px 0 16px" },
  nav: { display: "flex", flexDirection: "column", gap: 4, flex: 1 },
  link: {
    color: "#fff",
    textDecoration: "none",
    padding: "8px 12px",
    borderRadius: 6,
    fontSize: 14,
  },
  logout: {
    marginTop: "auto",
    padding: 10,
    background: "#dc2626",
    color: "#fff",
    border: 0,
    borderRadius: 6,
    cursor: "pointer",
  },
};