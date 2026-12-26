import { lazy, Suspense } from "react";
import { Navigate, Outlet, Route, Routes } from "react-router-dom";
import { useAuth } from "./context/AuthContext";

// Pages
const Login = lazy(() => import("./pages/Login"));
const ForgotPassword = lazy(() => import("./pages/ForgotPassword"));
const AdminPasswordResetRequests = lazy(() => import("./pages/AdminPasswordResetRequests"));
const Dashboard = lazy(() => import("./pages/Dashboard"));
const ChangePassword = lazy(() => import("./pages/ChangePassword"));
const Settings = lazy(() => import("./pages/Settings"));
const Institutions = lazy(() => import("./pages/Institutions"));
const Leads = lazy(() => import("./pages/Leads"));
const Trainers = lazy(() => import("./pages/Trainers"));
const Assignments = lazy(() => import("./pages/Assignments"));
const TrainingPrograms = lazy(() => import("./pages/TrainingPrograms"));
const Collaborations = lazy(() => import("./pages/Collaborations"));
const Agreements = lazy(() => import("./pages/Agreements"));
const Users = lazy(() => import("./pages/Users"));
const Reports = lazy(() => import("./pages/Reports"));
const Documents = lazy(() => import("./pages/Documents"));
const DocumentAudit = lazy(() => import("./pages/DocumentAudit"));
const DocumentSecurity = lazy(() => import("./pages/DocumentSecurity"));
const Profile = lazy(() => import("./pages/Profile"));

// Layout Components
import MainLayout from "./components/layout/MainLayout";
import ProtectedRoute from "./components/layout/ProtectedRoute";
import PublicRoute from "./components/layout/PublicRoute";

type Role =
  | "ADMIN"
  | "MANAGEMENT"
  | "REGIONAL_MANAGER"
  | "INSTITUTIONAL_COORDINATOR"
  | "EMPLOYEE"
  | "TRAINER_COORDINATOR"
  | "TRAINER";

interface RoleRouteProps {
  allowedRoles: Role[];
  unauthorizedPath?: string;
}

// Keep role normalization consistent with the sidebar.
function normalizeRole(role: string | undefined): string {
  return (role || "")
    .trim()
    .toUpperCase()
    .replace(/[\s-]+/g, "_");
}

function RoleRoute({ allowedRoles, unauthorizedPath = "/dashboard" }: RoleRouteProps) {
  const { user, isLoading } = useAuth();

  if (isLoading) {
    return (
      <div className="flex min-h-[50vh] items-center justify-center">
        <p className="text-sm text-slate-500">
          Checking permissions...
        </p>
      </div>
    );
  }

  const userRole = normalizeRole(user?.role);

  if (!allowedRoles.includes(userRole as Role)) {
    return <Navigate to={unauthorizedPath} replace />;
  }

  return <Outlet />;
}

function App() {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-[50vh] items-center justify-center">
          <p className="text-sm text-slate-500">Loading page...</p>
        </div>
      }
    >
    <Routes>
      {/* PUBLIC ROUTES */}
      <Route element={<PublicRoute />}>
        <Route path="/login" element={<Login />} />
        <Route path="/forgot-password" element={<ForgotPassword />} />
      </Route>

      {/* AUTHENTICATED ROUTES */}
      <Route element={<ProtectedRoute />}>
        <Route element={<MainLayout />}>
          {/* All authenticated users */}
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/profile" element={<Profile />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="/change-password" element={<ChangePassword />} />

          {/* Institutions */}
          <Route
            element={
              <RoleRoute
                allowedRoles={[
                  "ADMIN",
                  "MANAGEMENT",
                  "REGIONAL_MANAGER",
                  "EMPLOYEE",
                  "TRAINER_COORDINATOR",
                ]}
              />
            }
          >
            <Route path="/institutions" element={<Institutions />} />
          </Route>

          {/* Leads */}
          <Route
            element={
              <RoleRoute
                allowedRoles={["ADMIN", "MANAGEMENT", "REGIONAL_MANAGER", "EMPLOYEE"]}
              />
            }
          >
            <Route path="/leads" element={<Leads />} />
          </Route>

          {/* Trainers */}
          <Route
            element={
              <RoleRoute
                unauthorizedPath="/profile"
                allowedRoles={[
                  "ADMIN",
                  "MANAGEMENT",
                  "TRAINER_COORDINATOR",
                  "EMPLOYEE",
                ]}
              />
            }
          >
            <Route path="/trainers" element={<Trainers />} />
          </Route>

          {/* Collaborations */}
          <Route
            element={
              <RoleRoute
                allowedRoles={[
                  "ADMIN",
                  "MANAGEMENT",
                  "EMPLOYEE",
                  "REGIONAL_MANAGER",
                  "TRAINER_COORDINATOR",
                ]}
              />
            }
          >
            <Route path="/collaborations" element={<Collaborations />} />
          </Route>

          {/* Agreement Management */}
          <Route
            element={
              <RoleRoute
                allowedRoles={["ADMIN", "MANAGEMENT", "REGIONAL_MANAGER", "EMPLOYEE", "TRAINER_COORDINATOR"]}
              />
            }
          >
            <Route path="/agreements" element={<Agreements />} />
          </Route>

          {/* Assignments */}
          <Route
            element={
              <RoleRoute
                allowedRoles={[
                  "ADMIN",
                  "MANAGEMENT",
                  "REGIONAL_MANAGER",
                  "EMPLOYEE",
                  "TRAINER_COORDINATOR",
                  "TRAINER",
                ]}
              />
            }
          >
            <Route path="/assignments" element={<Assignments />} />
          </Route>

          {/* Training Programs */}
          <Route
            element={
              <RoleRoute
                allowedRoles={[
                  "ADMIN",
                  "MANAGEMENT",
                  "TRAINER_COORDINATOR",
                  "TRAINER",
                ]}
              />
            }
          >
            <Route path="/training-programs" element={<TrainingPrograms />} />
          </Route>

          {/* Central Document Library */}
          <Route
            element={
              <RoleRoute
                allowedRoles={[
                  "ADMIN",
                  "MANAGEMENT",
                  "REGIONAL_MANAGER",
                  "INSTITUTIONAL_COORDINATOR",
                  "EMPLOYEE",
                  "TRAINER_COORDINATOR",
                  "TRAINER",
                ]}
              />
            }
          >
            <Route path="/documents" element={<Documents />} />
          </Route>

          {/* Reports */}
          <Route
            element={
              <RoleRoute
                allowedRoles={[
                  "ADMIN",
                  "MANAGEMENT",
                  "REGIONAL_MANAGER",
                  "EMPLOYEE",
                  "TRAINER_COORDINATOR",
                  "TRAINER",
                ]}
              />
            }
          >
            <Route path="/reports" element={<Reports />} />
          </Route>

          {/* Document Audit - ADMIN / MANAGEMENT ONLY */}
          <Route element={<RoleRoute allowedRoles={["ADMIN", "MANAGEMENT"]} />}>
            <Route path="/document-audit" element={<DocumentAudit />} />
          </Route>

          {/* Document Security - ADMIN / MANAGEMENT ONLY */}
          <Route element={<RoleRoute allowedRoles={["ADMIN", "MANAGEMENT"]} />}>
            <Route path="/document-security" element={<DocumentSecurity />} />
          </Route>

          {/* User Management - ADMIN ONLY */}
          <Route element={<RoleRoute allowedRoles={["ADMIN"]} />}>
            <Route path="/users" element={<Users />} />
          </Route>

          {/* Password recovery approvals - ADMIN ONLY */}
          <Route element={<RoleRoute allowedRoles={["ADMIN"]} />}>
            <Route path="/admin/password-reset-requests" element={<AdminPasswordResetRequests />} />
            <Route path="/admin/password-reset-requests/:requestId" element={<AdminPasswordResetRequests />} />
          </Route>
        </Route>
      </Route>

      {/* DEFAULT ROUTES */}
      <Route
        path="/"
        element={<Navigate to="/dashboard" replace />}
      />
      <Route
        path="*"
        element={<Navigate to="/dashboard" replace />}
      />
    </Routes>
    </Suspense>
  );
}

export default App;
