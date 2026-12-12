import { Navigate, Outlet, Route, Routes } from "react-router-dom";
import { useAuth } from "./context/AuthContext";

// Pages
import Login from "./pages/Login";
import Dashboard from "./pages/Dashboard";
import ChangePassword from "./pages/ChangePassword";
import Settings from "./pages/Settings";
import Institutions from "./pages/Institutions";
import Leads from "./pages/Leads";
import Trainers from "./pages/Trainers";
import Assignments from "./pages/Assignments";
import TrainingPrograms from "./pages/TrainingPrograms";
import Collaborations from "./pages/Collaborations";
import Users from "./pages/Users";
import Reports from "./pages/Reports";
import Profile from "./pages/Profile";

// Layout Components
import MainLayout from "./components/layout/MainLayout";
import ProtectedRoute from "./components/layout/ProtectedRoute";
import PublicRoute from "./components/layout/PublicRoute";

type Role =
  | "ADMIN"
  | "MANAGEMENT"
  | "EMPLOYEE"
  | "TRAINER_COORDINATOR"
  | "TRAINER";

interface RoleRouteProps {
  allowedRoles: Role[];
}

// Keep role normalization consistent with the sidebar.
function normalizeRole(role: string | undefined): string {
  return (role || "")
    .trim()
    .toUpperCase()
    .replace(/[\s-]+/g, "_");
}

function RoleRoute({ allowedRoles }: RoleRouteProps) {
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
    return <Navigate to="/dashboard" replace />;
  }

  return <Outlet />;
}

function App() {
  return (
    <Routes>
      {/* PUBLIC ROUTES */}
      <Route element={<PublicRoute />}>
        <Route path="/login" element={<Login />} />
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
                allowedRoles={["ADMIN", "MANAGEMENT", "EMPLOYEE"]}
              />
            }
          >
            <Route path="/leads" element={<Leads />} />
          </Route>

          {/* Trainers */}
          <Route
            element={
              <RoleRoute
                allowedRoles={[
                  "ADMIN",
                  "MANAGEMENT",
                  "TRAINER_COORDINATOR",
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
                  "TRAINER_COORDINATOR",
                ]}
              />
            }
          >
            <Route path="/collaborations" element={<Collaborations />} />
          </Route>

          {/* Assignments */}
          <Route
            element={
              <RoleRoute
                allowedRoles={[
                  "ADMIN",
                  "MANAGEMENT",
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

          {/* Reports */}
          <Route
            element={
              <RoleRoute
                allowedRoles={[
                  "ADMIN",
                  "MANAGEMENT",
                  "EMPLOYEE",
                  "TRAINER_COORDINATOR",
                  "TRAINER",
                ]}
              />
            }
          >
            <Route path="/reports" element={<Reports />} />
          </Route>

          {/* User Management - ADMIN ONLY */}
          <Route element={<RoleRoute allowedRoles={["ADMIN"]} />}>
            <Route path="/users" element={<Users />} />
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
  );
}

export default App;
