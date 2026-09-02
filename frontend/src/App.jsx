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

function getStoredUser() {
  try {
    return JSON.parse(localStorage.getItem("user") || "null");
  } catch {
    return null;
  }
}

function getUserRole(user) {
  if (!user || !user.role) return null;
  return String(user.role).trim().toUpperCase();
}

function getDashboardPath(user) {
  const role = getUserRole(user);

  if (role === "ADMIN") return "/admin-dashboard";
  if (role === "CLIENT") return "/client-dashboard";
  if (role === "WORKER") return "/worker-dashboard";

  return "/tasks";
}

function ProtectedRoute({ children, allowedRoles = [] }) {
  const token = localStorage.getItem("token");
  const user = getStoredUser();
  const role = getUserRole(user);

  if (!token) {
    return <Navigate to="/login" replace />;
  }

  if (!user || !role) {
    localStorage.removeItem("token");
    localStorage.removeItem("user");
    return <Navigate to="/login" replace />;
  }

  if (allowedRoles.length > 0 && !allowedRoles.includes(role)) {
    return <Navigate to={getDashboardPath(user)} replace />;
  }

  return children;
}

function PublicOnlyRoute({ children }) {
  const token = localStorage.getItem("token");
  const user = getStoredUser();

  if (token && user) {
    return <Navigate to={getDashboardPath(user)} replace />;
  }

  return children;
}

export default function App() {
  const location = useLocation();
  const token = localStorage.getItem("token");
  const user = getStoredUser();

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
              to={token && user ? getDashboardPath(user) : "/login"}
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
            <ProtectedRoute allowedRoles={["WORKER", "ADMIN"]}>
              <TasksPage />
            </ProtectedRoute>
          }
        />

        <Route
          path="/post-task"
          element={
            <ProtectedRoute allowedRoles={["CLIENT", "ADMIN"]}>
              <PostTask />
            </ProtectedRoute>
          }
        />

        <Route
          path="/emergency-help"
          element={
            <ProtectedRoute allowedRoles={["CLIENT", "ADMIN"]}>
              <EmergencyHelp />
            </ProtectedRoute>
          }
        />

        <Route
          path="/my-jobs"
          element={
            <ProtectedRoute allowedRoles={["CLIENT", "WORKER", "ADMIN"]}>
              <MyJobs />
            </ProtectedRoute>
          }
        />

        <Route
          path="/profile"
          element={
            <ProtectedRoute allowedRoles={["CLIENT", "WORKER", "ADMIN"]}>
              <Profile />
            </ProtectedRoute>
          }
        />

        <Route
          path="/client-dashboard"
          element={
            <ProtectedRoute allowedRoles={["CLIENT"]}>
              <ClientDashboard />
            </ProtectedRoute>
          }
        />

        <Route
          path="/worker-dashboard"
          element={
            <ProtectedRoute allowedRoles={["WORKER"]}>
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
            <ProtectedRoute allowedRoles={["ADMIN"]}>
              <AdminDashboard />
            </ProtectedRoute>
          }
        />

        <Route
          path="*"
          element={
            <Navigate
              to={token && user ? getDashboardPath(user) : "/login"}
              replace
            />
          }
        />
      </Routes>

      {token && user && <ChatBot />}
    </div>
  );
}