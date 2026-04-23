import { Link, useLocation, useNavigate } from "react-router-dom";
import { useLanguage } from "../context/LanguageContext";
import { useEffect, useState } from "react";
import { getNotifications, markNotificationRead } from "../services/api";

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

function getDisplayName(user) {
  if (!user) return "User";
  return user.first_name || user.name || user.email?.split("@")[0] || "User";
}

function NavItem({ to, children, isActive }) {
  return (
    <Link
      to={to}
      className={`transition hover:opacity-80 ${
        isActive ? "font-bold underline underline-offset-4" : ""
      }`}
    >
      {children}
    </Link>
  );
}

export default function Navbar() {
  const navigate = useNavigate();
  const location = useLocation();
  const { t, language, setLanguage } = useLanguage();

  const token = localStorage.getItem("token");
  const user = getStoredUser();
  const role = getUserRole(user);

  // 🔔 Notification State
  const [notifications, setNotifications] = useState([]);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (token) fetchNotifications();
  }, [token]);

  const fetchNotifications = async () => {
    try {
      const res = await getNotifications();
      setNotifications(res || []);
    } catch (err) {
      console.error(err);
    }
  };

  const unreadCount = notifications.filter((n) => !n.read).length;

  const handleRead = async (id) => {
    await markNotificationRead(id);
    fetchNotifications();
  };

  const handleLogout = () => {
    localStorage.clear();
    navigate("/login");
  };

  return (
    <nav className="bg-[#1F6E8C] text-white shadow-md">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-4">

        <button onClick={() => navigate(getDashboardPath(user))} className="text-xl font-bold">
          IWS.LK
        </button>

        <div className="flex items-center gap-4">

          {/* ROLE BASED LINKS */}
          {role === "CLIENT" && (
            <>
              <NavItem to="/client-dashboard" isActive={location.pathname === "/client-dashboard"}>
                Dashboard
              </NavItem>
              <NavItem to="/post-task" isActive={location.pathname === "/post-task"}>
                Post Task
              </NavItem>
              <NavItem to="/my-jobs" isActive={location.pathname === "/my-jobs"}>
                My Jobs
              </NavItem>
            </>
          )}

          {role === "WORKER" && (
            <>
              <NavItem to="/worker-dashboard" isActive={location.pathname === "/worker-dashboard"}>
                Dashboard
              </NavItem>
              <NavItem to="/tasks" isActive={location.pathname === "/tasks"}>
                Tasks
              </NavItem>
              <NavItem to="/my-jobs" isActive={location.pathname === "/my-jobs"}>
                My Jobs
              </NavItem>
            </>
          )}

          {role === "ADMIN" && (
            <>
              <NavItem to="/admin-dashboard" isActive={location.pathname === "/admin-dashboard"}>
                Admin
              </NavItem>
              <NavItem to="/tasks" isActive={location.pathname === "/tasks"}>
                Tasks
              </NavItem>
            </>
          )}

          <NavItem to="/profile" isActive={location.pathname === "/profile"}>
            Profile
          </NavItem>

          {/* 🔔 NOTIFICATION BELL */}
          {token && (
            <div className="relative">
              <button onClick={() => setOpen(!open)} className="text-xl">
                🔔
              </button>

              {unreadCount > 0 && (
                <span className="absolute -top-2 -right-2 bg-red-500 text-xs px-2 rounded-full">
                  {unreadCount}
                </span>
              )}

              {/* DROPDOWN */}
              {open && (
                <div className="absolute right-0 mt-2 w-72 bg-white text-black rounded-xl shadow-lg p-3 max-h-80 overflow-y-auto z-50">

                  <h3 className="font-bold mb-2">Notifications</h3>

                  {notifications.length === 0 ? (
                    <p className="text-sm text-gray-500">No notifications</p>
                  ) : (
                    notifications.map((n) => (
                      <div
                        key={n.id}
                        onClick={() => handleRead(n.id)}
                        className={`p-2 rounded mb-2 cursor-pointer ${
                          n.read ? "bg-gray-100" : "bg-blue-100"
                        }`}
                      >
                        <p className="text-sm">{n.message}</p>
                      </div>
                    ))
                  )}
                </div>
              )}
            </div>
          )}

          {/* LANGUAGE */}
          <select
            value={language}
            onChange={(e) => setLanguage(e.target.value)}
            className="rounded px-2 py-1 text-black"
          >
            <option value="en">EN</option>
            <option value="ta">TA</option>
            <option value="si">SI</option>
          </select>

          {/* USER */}
          {token && <span>Hi, {getDisplayName(user)}</span>}

          {token && (
            <button onClick={handleLogout} className="bg-black px-3 py-1 rounded">
              Logout
            </button>
          )}
        </div>
      </div>
    </nav>
  );
}