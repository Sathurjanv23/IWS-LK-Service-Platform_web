import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useLanguage } from "../context/LanguageContext";
import {
  getAdminDashboard,
  getAllUsers,
  getAllTasks,
} from "../services/api";

export default function AdminDashboard() {
  const navigate = useNavigate();
  const { t } = useLanguage();

  const user = JSON.parse(localStorage.getItem("user") || "null");

  const [loading, setLoading] = useState(true);
  const [stats, setStats] = useState({});
  const [users, setUsers] = useState([]);
  const [tasks, setTasks] = useState([]);

  useEffect(() => {
    fetchData();
  }, []);

  async function fetchData() {
    try {
      setLoading(true);

      const dashboard = await getAdminDashboard();
      const usersRes = await getAllUsers();
      const tasksRes = await getAllTasks();

      setStats(dashboard.stats || {});
      setUsers(usersRes || []);
      setTasks(tasksRes || []);
    } catch (error) {
      console.error("Admin dashboard error:", error);
    } finally {
      setLoading(false);
    }
  }

  if (loading) {
    return (
      <div className="flex h-[calc(100vh-72px)] items-center justify-center">
        <p className="text-lg font-semibold text-slate-600">
          Loading Admin Dashboard...
        </p>
      </div>
    );
  }

  return (
    <div className="min-h-[calc(100vh-72px)] bg-slate-50 p-4 md:p-8">
      <div className="mx-auto max-w-7xl space-y-6">

        {/* HEADER */}
        <div className="bg-white p-6 rounded-3xl shadow-lg">
          <h1 className="text-3xl font-extrabold">
            {t("adminDashboard")}
          </h1>
          <p className="text-slate-500 mt-2">
            {t("welcomeBack")} {user?.name || "Admin"} 👋
          </p>
        </div>

        {/* STATS */}
        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
          <Card title={t("totalUsers")} value={stats.totalUsers} />
          <Card title={t("totalClients")} value={stats.totalClients} />
          <Card title={t("totalWorkers")} value={stats.totalWorkers} />
          <Card title={t("totalAdmins")} value={stats.totalAdmins} />
          <Card title={t("totalTasks")} value={stats.totalTasks} />
          <Card title={t("openTasks")} value={stats.openTasks} />
          <Card title={t("pendingTasks")} value={stats.pendingTasks} />
          <Card title={t("completedTasks")} value={stats.completedTasks} />
        </div>

        {/* USERS */}
        <div className="bg-white p-6 rounded-3xl shadow-lg">
          <h2 className="text-2xl font-bold">{t("recentUsers")}</h2>

          {users.length === 0 ? (
            <p className="mt-3 text-slate-500">No users found</p>
          ) : (
            users.slice(0, 5).map((u) => (
              <div key={u.id} className="p-4 border mt-3 rounded-xl">
                <p className="font-bold">{u.name}</p>
                <p className="text-sm">{u.email}</p>
                <p className="text-sm">{u.role}</p>
                <p className="text-sm">{u.status}</p>
              </div>
            ))
          )}
        </div>

        {/* TASKS */}
        <div className="bg-white p-6 rounded-3xl shadow-lg">
          <h2 className="text-2xl font-bold">{t("recentTasks")}</h2>

          {tasks.length === 0 ? (
            <p className="mt-3 text-slate-500">No tasks found</p>
          ) : (
            tasks.slice(0, 5).map((task) => (
              <div key={task.id} className="p-4 border mt-3 rounded-xl">
                <p className="font-bold">{task.title}</p>
                <p className="text-sm">{task.category}</p>
                <p className="text-[#1F6E8C] font-bold">
                  Rs. {task.budget}
                </p>
                <p className="text-sm">{task.status}</p>
                <p className="text-sm">
                  {t("postedBy")} {task.ownerName}
                </p>
              </div>
            ))
          )}
        </div>

        {/* ACTIONS */}
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <Action title={t("adminProfile")} onClick={() => navigate("/profile")} />
          <Action title={t("monitorTasks")} onClick={() => navigate("/tasks")} />
          <Action title={t("systemJobs")} onClick={() => navigate("/my-jobs")} />
        </div>

      </div>
    </div>
  );
}

// COMPONENTS
function Card({ title, value }) {
  return (
    <div className="bg-white p-5 rounded-3xl shadow-lg">
      <p className="text-sm text-gray-500">{title}</p>
      <h2 className="text-2xl font-bold">{value || 0}</h2>
    </div>
  );
}

function Action({ title, onClick }) {
  return (
    <button
      onClick={onClick}
      className="bg-white p-4 rounded-xl shadow text-left font-semibold"
    >
      {title}
    </button>
  );
}