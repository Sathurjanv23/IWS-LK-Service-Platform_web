import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useLanguage } from "../context/LanguageContext";
import {
  getClientDashboard,
  getClientTasks,
  getTopWorkers,
} from "../services/api";

export default function ClientDashboard() {
  const navigate = useNavigate();
  const { t } = useLanguage();

  const user = JSON.parse(localStorage.getItem("user") || "null");

  const [loading, setLoading] = useState(true);
  const [stats, setStats] = useState({});
  const [tasks, setTasks] = useState([]);
  const [workers, setWorkers] = useState([]);

  useEffect(() => {
    async function fetchData() {
      try {
        setLoading(true);

        const dashboardRes = await getClientDashboard();
        const tasksRes = await getClientTasks();
        const workersRes = await getTopWorkers();

        setStats(dashboardRes.stats || {});
        setTasks(tasksRes || []);
        setWorkers(workersRes || []);
      } catch (error) {
        console.error("Dashboard error:", error);
      } finally {
        setLoading(false);
      }
    }

    fetchData();
  }, []);

  if (loading) {
    return (
      <div className="flex h-[calc(100vh-72px)] items-center justify-center">
        <p className="text-lg font-semibold text-slate-600">
          Loading Dashboard...
        </p>
      </div>
    );
  }

  return (
    <div className="min-h-[calc(100vh-72px)] bg-slate-50 p-4 md:p-8">
      <div className="mx-auto max-w-7xl space-y-6">
        {/* HEADER */}
        <div className="rounded-3xl bg-white p-6 shadow-lg">
          <h1 className="text-3xl font-extrabold text-slate-900">
            {t("clientDashboard")}
          </h1>
          <p className="mt-2 text-slate-500">
            {t("welcomeBack")} {user?.name || user?.first_name} 👋
          </p>
        </div>

        {/* STATS */}
        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 xl:grid-cols-4">
          <Card title={t("tasksPosted")} value={stats.tasksPosted} color="bg-blue-500" />
          <Card title={t("openTasks")} value={stats.openTasks} color="bg-green-500" />
          <Card title={t("pendingApplications")} value={stats.pendingApplications} color="bg-amber-500" />
          <Card title={t("completedTasks")} value={stats.completedTasks} color="bg-purple-500" />
        </div>

        {/* TASKS + WORKERS */}
        <div className="grid grid-cols-1 gap-6 xl:grid-cols-[1.1fr_0.9fr]">
          {/* TASKS */}
          <div className="rounded-3xl bg-white p-6 shadow-lg">
            <div className="mb-5 flex justify-between">
              <h2 className="text-2xl font-bold">{t("myRecentTasks")}</h2>
              <button
                onClick={() => navigate("/post-task")}
                className="bg-[#1F6E8C] px-4 py-2 text-white rounded-xl"
              >
                {t("postNewTask")}
              </button>
            </div>

            {tasks.length === 0 ? (
              <p className="text-slate-500">No tasks found</p>
            ) : (
              tasks.slice(0, 5).map((task) => (
                <div
                  key={task.id}
                  className="mb-4 p-4 border rounded-xl bg-slate-50"
                >
                  <h3 className="font-bold">{task.title}</h3>
                  <p className="text-sm text-slate-500">{task.category}</p>
                  <p className="text-[#1F6E8C] font-bold">Rs. {task.budget}</p>
                  <p className="text-sm">{task.location}</p>
                </div>
              ))
            )}
          </div>

          {/* WORKERS */}
          <div className="rounded-3xl bg-white p-6 shadow-lg">
            <div className="mb-5 flex justify-between">
              <h2 className="text-2xl font-bold">{t("topWorkers")}</h2>
              <button
                onClick={() => navigate("/tasks")}
                className="bg-[#1F6E8C] px-4 py-2 text-white rounded-xl"
              >
                {t("browseMore")}
              </button>
            </div>

            {workers.length === 0 ? (
              <p className="text-slate-500">No workers found</p>
            ) : (
              workers.slice(0, 5).map((w) => (
                <div
                  key={w.id}
                  className="flex justify-between mb-3 p-3 border rounded-xl"
                >
                  <div>
                    <h3 className="font-bold">{w.name}</h3>
                    <p className="text-sm text-slate-500">{w.skill}</p>
                  </div>
                  <span className="text-amber-600 font-bold">
                    ⭐ {w.rating}
                  </span>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

// ---------------- COMPONENT ----------------
function Card({ title, value, color }) {
  return (
    <div className="rounded-3xl bg-white p-5 shadow-lg">
      <div className={`mb-4 h-3 w-20 rounded-full ${color}`} />
      <p className="text-sm text-slate-500">{title}</p>
      <h2 className="mt-2 text-3xl font-extrabold">{value || 0}</h2>
    </div>
  );
}