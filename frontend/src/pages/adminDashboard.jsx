import { useMemo } from "react";
import { useNavigate } from "react-router-dom";
import { t } from "../services/api";

export default function AdminDashboard() {
  const navigate = useNavigate();
  const user = JSON.parse(localStorage.getItem("user") || "null");

  const stats = useMemo(
    () => [
      { title: t("totalUsers"), value: 150, color: "bg-blue-500" },
      { title: t("totalClients"), value: 70, color: "bg-cyan-500" },
      { title: t("totalWorkers"), value: 65, color: "bg-green-500" },
      { title: t("totalAdmins"), value: 3, color: "bg-purple-500" },
      { title: t("totalTasks"), value: 84, color: "bg-amber-500" },
      { title: t("openTasks"), value: 31, color: "bg-emerald-500" },
      { title: t("pendingTasks"), value: 22, color: "bg-yellow-500" },
      { title: t("completedTasks"), value: 31, color: "bg-rose-500" },
    ],
    []
  );

  const recentUsers = useMemo(
    () => [
      {
        id: 1,
        name: "Kamal Perera",
        role: "CLIENT",
        email: "kamal@gmail.com",
        status: "Active",
      },
      {
        id: 2,
        name: "Saman Silva",
        role: "WORKER",
        email: "saman@gmail.com",
        status: "Active",
      },
      {
        id: 3,
        name: "Admin User",
        role: "ADMIN",
        email: "admin@gmail.com",
        status: "Active",
      },
      {
        id: 4,
        name: "Nadeesha Fernando",
        role: "CLIENT",
        email: "nadeesha@gmail.com",
        status: "Pending",
      },
    ],
    []
  );

  const recentTasks = useMemo(
    () => [
      {
        id: 1,
        title: "Fix water leak",
        category: "Plumbing",
        budget: "Rs. 5000",
        status: "Open",
        owner: "Kamal Perera",
      },
      {
        id: 2,
        title: "Paint bedroom wall",
        category: "House Painting",
        budget: "Rs. 10000",
        status: "Pending",
        owner: "Nadeesha Fernando",
      },
      {
        id: 3,
        title: "Install ceiling fan",
        category: "Electrical",
        budget: "Rs. 4500",
        status: "Completed",
        owner: "Saman Silva",
      },
    ],
    []
  );

  const translateRole = (role) => {
    if (role === "ADMIN") return t("admin");
    if (role === "CLIENT") return t("client");
    return t("worker");
  };

  const translateStatus = (status) => {
    if (status === "Active") return t("active");
    if (status === "Pending") return t("pending");
    if (status === "Open") return t("open");
    if (status === "Completed") return t("completed");
    return status;
  };

  return (
    <div className="min-h-[calc(100vh-72px)] bg-slate-50 p-4 md:p-8">
      <div className="mx-auto max-w-7xl space-y-6">

        {/* Header */}
        <div className="rounded-3xl bg-white p-6 shadow-lg">
          <h1 className="text-3xl font-extrabold text-slate-900">
            {t("adminDashboard")}
          </h1>
          <p className="mt-2 text-slate-500">
            {t("welcomeBack")} {user?.first_name || "Admin"} 👋
          </p>
        </div>

        {/* Stats */}
        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {stats.map((item, index) => (
            <div key={index} className="rounded-3xl bg-white p-5 shadow-lg">
              <div className={`mb-4 h-3 w-20 rounded-full ${item.color}`}></div>
              <p className="text-sm text-slate-500">{item.title}</p>
              <h2 className="mt-2 text-3xl font-extrabold text-slate-900">
                {item.value}
              </h2>
            </div>
          ))}
        </div>

        {/* Users */}
        <div className="rounded-3xl bg-white p-6 shadow-lg">
          <h2 className="text-2xl font-bold">{t("recentUsers")}</h2>

          {recentUsers.map((u) => (
            <div key={u.id} className="mt-4 p-3 border rounded-xl">
              <p>{u.name}</p>
              <p>{u.email}</p>
              <p>{translateRole(u.role)}</p>
              <p>{translateStatus(u.status)}</p>
            </div>
          ))}
        </div>

        {/* Tasks */}
        <div className="rounded-3xl bg-white p-6 shadow-lg">
          <h2 className="text-2xl font-bold">{t("recentTasks")}</h2>

          {recentTasks.map((task) => (
            <div key={task.id} className="mt-4 p-3 border rounded-xl">
              <p>{task.title}</p>
              <p>{task.category}</p>
              <p>{task.budget}</p>
              <p>{translateStatus(task.status)}</p>
              <p>{t("postedBy")} {task.owner}</p>
            </div>
          ))}
        </div>

        {/* Actions */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <button onClick={() => navigate("/profile")}>
            {t("adminProfile")}
          </button>

          <button onClick={() => navigate("/tasks")}>
            {t("monitorTasks")}
          </button>

          <button onClick={() => navigate("/my-jobs")}>
            {t("systemJobs")}
          </button>
        </div>

      </div>
    </div>
  );
}