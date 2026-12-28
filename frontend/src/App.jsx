import { Routes, Route, Navigate, useLocation } from "react-router-dom";
import Login from "./pages/Login";
import Register from "./pages/Register";
import TasksPage from "./pages/TasksPage";
import PostTask from "./pages/PostTask";
import MyJobs from "./pages/MyJobs";
import Profile from "./pages/Profile";
import ChatBot from "./components/ChatBot";
import MagicLogin from "./pages/MagicLogin";
import ClientDashboard from "./pages/ClientDashboard";
import WorkerDashboard from "./pages/WorkerDashboard";
import AdminDashboard from "./pages/AdminDashboard";
import ForgotPassword from "./pages/ForgotPassword";
import ResetPassword from "./pages/ResetPassword";
import Navbar from "./components/Navbar";
import VerifyOtp from "./pages/VerifyOtp";
import EmergencyHelp from "./pages/EmergencyHelp";
import AdminLogin from "./pages/AdminLogin";
import AdminAcceptInvite from "./pages/AdminAcceptInvite";
import AcceptOrganizationInvite from "./pages/AcceptOrganizationInvite";
import Forbidden from "./pages/Forbidden";
import Organizations from "./pages/Organizations";
import OrganizationWorkspace from "./pages/OrganizationWorkspace";
import { AUTH_STATES } from "./context/authStateHelpers";
import { useAuth } from "./context/useAuth";
import {
  PERMISSIONS,
  evaluatePermissionGate,
  resolveDashboardPathFromAuth,
} from "./utils/permissionHelpers";

function SessionLoadingGate() {
  return (
    <div
      className="min-h-screen flex items-center justify-center bg-slate-50 text-slate-600 text-sm font-semibold"
      role="status"
      aria-label="Restoring session"
    >
      Restoring secure session...
    </div>
  );
}

function ProtectedRoute({
  children,
  allowedRoles = [],
  requiredPermission = null,
  requiredAnyPermissions = null,
  requiredAllPermissions = null,
  deniedBehavior = "forbidden",
}) {
  const {
    status,
    isAuthenticated,
    user,
    role,
    permissionSnapshot,
    permissionsLoaded,
  } = useAuth();

  if (status === AUTH_STATES.UNKNOWN || status === AUTH_STATES.LOADING) {
    return <SessionLoadingGate />;
  }

  if (!isAuthenticated || !user || !role) {
    return <Navigate to="/login" replace />;
  }

  const verdict = evaluatePermissionGate({
    permissionSnapshot,
    permissionsLoaded,
    user,
    permission: requiredPermission,
    anyPermissions: requiredAnyPermissions,
    allPermissions: requiredAllPermissions,
    allowedRoles,
  });

  if (!verdict.allowed) {
    if (deniedBehavior === "redirect") {
      return (
        <Navigate
          to={resolveDashboardPathFromAuth({ user, permissionSnapshot })}
          replace
        />
      );
    }
    return <Forbidden requiredPermission={verdict.requiredPermission} />;
  }

  return children;
}

function PublicOnlyRoute({ children }) {
  const { isAuthenticated, user, permissionSnapshot } = useAuth();

  if (isAuthenticated && user) {
    return (
      <Navigate
        to={resolveDashboardPathFromAuth({ user, permissionSnapshot })}
        replace
      />
    );
  }

  return children;
}

export default function App() {
  const location = useLocation();
  const { isAuthenticated, user, permissionSnapshot } = useAuth();

  const isAuthPage = [
    "/login",
    "/register",
    "/verify-otp",
    "/forgot-password",
    "/reset-password",
    "/admin/login",
    "/admin/accept-invite",
  ].includes(location.pathname);

  return (
    <div className="min-h-screen bg-slate-50 font-sans">
      {!isAuthPage && <Navbar />}

      <Routes>
        <Route
          path="/"
          element={
            <Navigate
              to={
                isAuthenticated && user
                  ? resolveDashboardPathFromAuth({ user, permissionSnapshot })
                  : "/login"
              }
              replace
            />
          }
        />

        <Route
          path="/login"
          element={
            <PublicOnlyRoute>
              <Login />
            </PublicOnlyRoute>
          }
        />

        <Route
          path="/register"
          element={
            <PublicOnlyRoute>
              <Register />
            </PublicOnlyRoute>
          }
        />

        <Route
          path="/verify-otp"
          element={
            <PublicOnlyRoute>
              <VerifyOtp />
            </PublicOnlyRoute>
          }
        />

        <Route
          path="/forgot-password"
          element={
            <PublicOnlyRoute>
              <ForgotPassword />
            </PublicOnlyRoute>
          }
        />

        <Route
          path="/reset-password"
          element={
            <PublicOnlyRoute>
              <ResetPassword />
            </PublicOnlyRoute>
          }
        />

        <Route
          path="/magic-login"
          element={
            <PublicOnlyRoute>
              <MagicLogin />
            </PublicOnlyRoute>
          }
        />

        <Route
          path="/tasks"
          element={
            <ProtectedRoute
              allowedRoles={["WORKER", "ADMIN"]}
              requiredPermission={PERMISSIONS.TASK_LIST}
            >
              <TasksPage />
            </ProtectedRoute>
          }
        />

        <Route
          path="/post-task"
          element={
            <ProtectedRoute
              allowedRoles={["CLIENT", "ADMIN"]}
              requiredPermission={PERMISSIONS.TASK_CREATE}
            >
              <PostTask />
            </ProtectedRoute>
          }
        />

        <Route
          path="/emergency-help"
          element={
            <ProtectedRoute
              allowedRoles={["CLIENT", "ADMIN"]}
              requiredPermission={PERMISSIONS.RECOMMENDATION_READ}
            >
              <EmergencyHelp />
            </ProtectedRoute>
          }
        />

        <Route
          path="/my-jobs"
          element={
            <ProtectedRoute
              allowedRoles={["CLIENT", "WORKER", "ADMIN"]}
              requiredAnyPermissions={[
                PERMISSIONS.CLIENT_DASHBOARD_READ,
                PERMISSIONS.WORKER_DASHBOARD_READ,
                PERMISSIONS.TASK_LIST,
              ]}
            >
              <MyJobs />
            </ProtectedRoute>
          }
        />

        <Route
          path="/profile"
          element={
            <ProtectedRoute
              allowedRoles={["CLIENT", "WORKER", "ADMIN"]}
              requiredPermission={PERMISSIONS.PROFILE_READ}
            >
              <Profile />
            </ProtectedRoute>
          }
        />

        <Route
          path="/client-dashboard"
          element={
            <ProtectedRoute
              allowedRoles={["CLIENT"]}
              requiredPermission={PERMISSIONS.CLIENT_DASHBOARD_READ}
              deniedBehavior="redirect"
            >
              <ClientDashboard />
            </ProtectedRoute>
          }
        />

        <Route
          path="/worker-dashboard"
          element={
            <ProtectedRoute
              allowedRoles={["WORKER"]}
              requiredPermission={PERMISSIONS.WORKER_DASHBOARD_READ}
              deniedBehavior="redirect"
            >
              <WorkerDashboard />
            </ProtectedRoute>
          }
        />

        <Route
          path="/admin/login"
          element={
            <PublicOnlyRoute>
              <AdminLogin />
            </PublicOnlyRoute>
          }
        />

        <Route
          path="/admin/accept-invite"
          element={<AdminAcceptInvite />}
        />

        <Route
          path="/admin"
          element={<Navigate to="/admin-dashboard" replace />}
        />

        <Route
          path="/admin-dashboard"
          element={
            <ProtectedRoute
              allowedRoles={["ADMIN"]}
              requiredPermission={PERMISSIONS.ADMIN_DASHBOARD_READ}
              deniedBehavior="redirect"
            >
              <AdminDashboard />
            </ProtectedRoute>
          }
        />

        <Route
          path="/organizations"
          element={
            <ProtectedRoute
              allowedRoles={["CLIENT", "WORKER", "ADMIN"]}
              requiredPermission={PERMISSIONS.ORGANIZATION_LIST}
            >
              <Organizations />
            </ProtectedRoute>
          }
        />

        <Route
          path="/organizations/:orgId"
          element={
            <ProtectedRoute
              allowedRoles={["CLIENT", "WORKER", "ADMIN"]}
              requiredPermission={PERMISSIONS.ORGANIZATION_LIST}
            >
              <OrganizationWorkspace />
            </ProtectedRoute>
          }
        />

        <Route
          path="/accept-org-invite"
          element={
            <ProtectedRoute
              allowedRoles={["CLIENT", "WORKER", "ADMIN"]}
              requiredPermission={PERMISSIONS.ORGANIZATION_LIST}
            >
              <AcceptOrganizationInvite />
            </ProtectedRoute>
          }
        />

        <Route
          path="/forbidden"
          element={
            <ProtectedRoute>
              <Forbidden />
            </ProtectedRoute>
          }
        />

        <Route
          path="*"
          element={
            <Navigate
              to={
                isAuthenticated && user
                  ? resolveDashboardPathFromAuth({ user, permissionSnapshot })
                  : "/login"
              }
              replace
            />
          }
        />
      </Routes>

      {isAuthenticated && user && <ChatBot />}
    </div>
  );
}