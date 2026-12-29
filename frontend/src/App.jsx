import { lazy, Suspense } from "react";
import { Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider } from "./context/AuthContext";
import ProtectedRoute from "./components/ProtectedRoute";
import Layout from "./components/Layout";

// Public
import Login from "./pages/Login";
import ChangePassword from "./pages/ChangePassword";
import FirstRunSetup from "./pages/FirstRunSetup";

// Shared dashboard
import Dashboard from "./pages/Dashboard";

// Admin pages
const CompanySettings = lazy(() => import("./pages/admin/CompanySettings"));
const AdminDashboard = lazy(() => import("./pages/admin/AdminDashboard"));
const Departments = lazy(() => import("./pages/admin/Departments"));
const Designations = lazy(() => import("./pages/admin/Designations"));
const LeaveTypes = lazy(() => import("./pages/admin/LeaveTypes"));
const Holidays = lazy(() => import("./pages/admin/Holidays"));
const Users = lazy(() => import("./pages/admin/Users"));
const PayrollFinalize = lazy(() => import("./pages/admin/PayrollFinalize"));
const AuditLog = lazy(() => import("./pages/admin/AuditLog"));
const Announcements = lazy(() => import("./pages/admin/Announcements"));

// HR pages
const HRDashboard = lazy(() => import("./pages/hr/HRDashboard"));
const Employees = lazy(() => import("./pages/hr/Employees"));
const RegisterEmployee = lazy(() => import("./pages/hr/RegisterEmployee"));
const Employee360 = lazy(() => import("./pages/hr/Employee360"));
const CSVImport = lazy(() => import("./pages/hr/CSVImport"));
const AttendanceBoard = lazy(() => import("./pages/hr/AttendanceBoard"));
const LeaveApprovals = lazy(() => import("./pages/hr/LeaveApprovals"));
const SalaryStructures = lazy(() => import("./pages/hr/SalaryStructures"));
const PayrollRun = lazy(() => import("./pages/hr/PayrollRun"));

// Employee pages
const EnrollFace = lazy(() => import("./pages/employee/EnrollFace"));
const MyAttendance = lazy(() => import("./pages/employee/Attendance"));
const MyLeave = lazy(() => import("./pages/employee/MyLeave"));
const MyPayslips = lazy(() => import("./pages/employee/MyPayslips"));
const MyProfile = lazy(() => import("./pages/employee/MyProfile"));
const MyDashboard = lazy(() => import("./pages/employee/MyDashboard"));

export default function App() {
  return (
    <AuthProvider>
      <Suspense fallback={<p role="status">Loading workspace...</p>}>
      <Routes>
        {/* Public */}
        <Route path="/login" element={<Login />} />
        <Route path="/first-run" element={<FirstRunSetup />} />
        <Route path="/change-password" element={<ChangePassword />} />

        {/* Protected shell */}
        <Route element={<ProtectedRoute />}>
          <Route path="/employee/enroll" element={<EnrollFace />} />
          <Route element={<Layout />}>
            <Route path="/dashboard" element={<Dashboard />} />

            {/* Admin only */}
            <Route element={<ProtectedRoute allowedRoles={["admin"]} />}>
              <Route path="/admin/dashboard" element={<AdminDashboard />} />
              <Route path="/admin/company" element={<CompanySettings />} />
              <Route path="/admin/departments" element={<Departments />} />
              <Route path="/admin/designations" element={<Designations />} />
              <Route path="/admin/leave-types" element={<LeaveTypes />} />
              <Route path="/admin/holidays" element={<Holidays />} />
              <Route path="/admin/users" element={<Users />} />
              <Route path="/admin/payroll" element={<PayrollFinalize />} />
              <Route path="/admin/audit" element={<AuditLog />} />
              <Route path="/hr/employees/register" element={<RegisterEmployee />} />
              <Route path="/hr/csv" element={<CSVImport />} />
              <Route path="/admin/announcements" element={<Announcements />} />
            </Route>

            {/* Shared directory and leave decisions (Admin or HR) */}
            <Route element={<ProtectedRoute allowedRoles={["hr", "admin"]} />}>
              <Route path="/hr/employees" element={<Employees />} />
              <Route path="/hr/employees/:id" element={<Employee360 />} />
              <Route path="/hr/leave" element={<LeaveApprovals />} />
            </Route>

            {/* HR-only operational workflows */}
            <Route element={<ProtectedRoute allowedRoles={["hr"]} />}>
              <Route path="/hr/export" element={<CSVImport />} />
              <Route path="/hr/announcements" element={<Announcements />} />
              <Route path="/hr/payroll" element={<PayrollRun />} />
              <Route path="/hr/salary" element={<SalaryStructures />} />
              <Route path="/hr/attendance" element={<AttendanceBoard />} />
              <Route path="/hr/dashboard" element={<HRDashboard />} />
            </Route>

            {/* Employee only */}
            <Route element={<ProtectedRoute allowedRoles={["employee"]} />}>
              <Route path="/employee/attendance" element={<MyAttendance />} />
              <Route path="/employee/leave" element={<MyLeave />} />
              <Route path="/employee/payslips" element={<MyPayslips />} />
              <Route path="/employee/profile" element={<MyProfile />} />
              <Route path="/employee/dashboard" element={<MyDashboard />} />
            </Route>
          </Route>
        </Route>

        <Route path="/" element={<Navigate to="/dashboard" replace />} />
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Routes>
      </Suspense>
    </AuthProvider>
  );
}