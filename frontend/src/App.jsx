import { Routes, Route, Navigate, Link, useNavigate } from "react-router-dom";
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

function getDashboardPath(user) {
  if (!user || !user.role) return "/tasks";

  const role = String(user.role).trim().toUpperCase();

  if (role === "ADMIN") return "/admin-dashboard";
  if (role === "CLIENT") return "/client-dashboard";
  if (role === "WORKER") return "/worker-dashboard";

  return "/tasks";
}

function Navbar() {
  const navigate = useNavigate();
  const token = localStorage.getItem("token");
  const user = JSON.parse(localStorage.getItem("user") || "null");

  const handleLogout = () => {
    localStorage.removeItem("token");
    localStorage.removeItem("user");
    alert("Logged out successfully");
    navigate("/login");
  };

  return (
    <nav className="bg-[#1F6E8C] text-white shadow-md">
      <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 py-4 md:flex-row md:items-center md:justify-between">
        <button
          onClick={() => navigate(token ? getDashboardPath(user) : "/login")}
          className="w-fit text-2xl font-bold tracking-wide"
        >
          IWS.LK
        </button>

        <div className="flex flex-wrap items-center gap-4 text-sm font-medium md:text-base">
          {token ? (
            <>
              <Link to="/tasks" className="transition hover:opacity-80">
                Tasks
              </Link>

              <Link to="/post-task" className="transition hover:opacity-80">
                Post Task
              </Link>

              <Link to="/my-jobs" className="transition hover:opacity-80">
                My Jobs
              </Link>

              <Link to="/profile" className="transition hover:opacity-80">
                Profile
              </Link>

              {user?.role === "ADMIN" && (
                <Link to="/admin-dashboard" className="transition hover:opacity-80">
                  Admin
                </Link>
              )}

              {user?.role === "CLIENT" && (
                <Link to="/client-dashboard" className="transition hover:opacity-80">
                  Client
                </Link>
              )}

              {user?.role === "WORKER" && (
                <Link to="/worker-dashboard" className="transition hover:opacity-80">
                  Worker
                </Link>
              )}

              <span className="text-sm font-semibold">
                {user?.first_name ? `Hi, ${user.first_name}` : "Logged In"}
              </span>

              <button
                onClick={handleLogout}
                className="rounded-lg bg-slate-900 px-4 py-2 font-semibold text-white transition hover:bg-slate-800"
              >
                Logout
              </button>
            </>
          ) : (
            <>
              <Link to="/login" className="transition hover:opacity-80">
                Login
              </Link>

              <Link to="/register" className="transition hover:opacity-80">
                Register
              </Link>
            </>
          )}
        </div>
      </div>
    </nav>
  );
}

function ProtectedRoute({ children }) {
  const token = localStorage.getItem("token");
  return token ? children : <Navigate to="/login" replace />;
}

export default function App() {
  const token = localStorage.getItem("token");
  const user = JSON.parse(localStorage.getItem("user") || "null");

  return (
    <div className="min-h-screen bg-slate-50 font-sans">
      <Navbar />

      <Routes>
        <Route
          path="/"
          element={<Navigate to={token ? getDashboardPath(user) : "/login"} replace />}
        />

        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="/magic-login" element={<MagicLogin />} />

        <Route
          path="/tasks"
          element={
            <ProtectedRoute>
              <TasksPage />
            </ProtectedRoute>
          }
        />

        <Route
          path="/post-task"
          element={
            <ProtectedRoute>
              <PostTask />
            </ProtectedRoute>
          }
        />

        <Route
          path="/my-jobs"
          element={
            <ProtectedRoute>
              <MyJobs />
            </ProtectedRoute>
          }
        />

        <Route
          path="/profile"
          element={
            <ProtectedRoute>
              <Profile />
            </ProtectedRoute>
          }
        />

        <Route
          path="/client-dashboard"
          element={
            <ProtectedRoute>
              <ClientDashboard />
            </ProtectedRoute>
          }
        />

        <Route
          path="/worker-dashboard"
          element={
            <ProtectedRoute>
              <WorkerDashboard />
            </ProtectedRoute>
          }
        />

        <Route
          path="/admin-dashboard"
          element={
            <ProtectedRoute>
              <AdminDashboard />
            </ProtectedRoute>
          }
        />

        <Route
          path="*"
          element={<Navigate to={token ? getDashboardPath(user) : "/login"} replace />}
        />
      </Routes>

      {token && <ChatBot />}
    </div>
  );
}