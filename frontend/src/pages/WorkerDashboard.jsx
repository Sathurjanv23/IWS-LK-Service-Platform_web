import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useLanguage } from "../context/LanguageContext";
import {
  getWorkerDashboard,
  getAssignedJobs,
  getWorkerApplications,
  markJobComplete,
} from "../services/api";

export default function WorkerDashboard() {
  const navigate = useNavigate();
  const { t } = useLanguage();

  const user = JSON.parse(localStorage.getItem("user") || "null");

  const [loading, setLoading] = useState(true);
  const [stats, setStats] = useState({});
  const [assignedJobs, setAssignedJobs] = useState([]);
  const [applications, setApplications] = useState([]);

  useEffect(() => {
    fetchData();
  }, []);

  async function fetchData() {
    try {
      setLoading(true);

      const dashboard = await getWorkerDashboard();
      const jobs = await getAssignedJobs();
      const apps = await getWorkerApplications();

      setStats(dashboard.stats || {});
      setAssignedJobs(jobs || []);
      setApplications(apps || []);
    } catch (error) {
      console.error("Worker dashboard error:", error);
    } finally {
      setLoading(false);
    }
  }

  const handleComplete = async (taskId) => {
    try {
      await markJobComplete(taskId);
      alert("Job marked as complete");
      fetchData(); // refresh
    } catch (error) {
      console.error(error);
      alert("Failed to complete job");
    }
  };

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
          <h1 className="text-3xl font-extrabold">
            {t("workerDashboard")}
          </h1>
          <p className="text-slate-500 mt-2">
            {t("welcomeBack")} {user?.name || user?.first_name} 👋
          </p>
        </div>

        {/* STATS */}
        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
          <Card title={t("appliedJobs")} value={stats.appliedJobs} />
          <Card title={t("assignedJobs")} value={stats.assignedJobs} />
          <Card title={t("completedJobs")} value={stats.completedJobs} />
          <Card title={t("averageRating")} value={stats.averageRating} />
        </div>

        {/* MAIN */}
        <div className="grid grid-cols-1 gap-6 xl:grid-cols-[1.1fr_0.9fr]">

          {/* ASSIGNED JOBS */}
          <div className="bg-white p-6 rounded-3xl shadow-lg">
            <div className="flex justify-between mb-4">
              <h2 className="text-xl font-bold">{t("assignedJobs")}</h2>
              <button
                onClick={() => navigate("/my-jobs")}
                className="bg-[#1F6E8C] text-white px-4 py-2 rounded-xl"
              >
                {t("viewAll")}
              </button>
            </div>

            {assignedJobs.length === 0 ? (
              <p>No assigned jobs</p>
            ) : (
              assignedJobs.slice(0, 5).map((job) => (
                <div key={job.id} className="p-4 border mb-3 rounded-xl">
                  <h3 className="font-bold">{job.title}</h3>
                  <p className="text-sm text-gray-500">{job.category}</p>
                  <p className="text-[#1F6E8C] font-bold">Rs. {job.budget}</p>
                  <p className="text-sm">Client: {job.clientName}</p>

                  <button
                    onClick={() => handleComplete(job.id)}
                    className="mt-2 bg-green-600 text-white px-3 py-2 rounded"
                  >
                    {t("markComplete")}
                  </button>
                </div>
              ))
            )}
          </div>

          {/* APPLICATIONS */}
          <div className="bg-white p-6 rounded-3xl shadow-lg">
            <div className="flex justify-between mb-4">
              <h2 className="text-xl font-bold">{t("recentApplications")}</h2>
              <button
                onClick={() => navigate("/tasks")}
                className="bg-[#1F6E8C] text-white px-4 py-2 rounded-xl"
              >
                {t("exploreTasks")}
              </button>
            </div>

            {applications.length === 0 ? (
              <p>No applications</p>
            ) : (
              applications.slice(0, 5).map((app) => (
                <div key={app.id} className="p-4 border mb-3 rounded-xl">
                  <h3 className="font-bold">{app.title}</h3>
                  <p className="text-sm text-gray-500">{app.category}</p>
                  <p className="text-[#1F6E8C] font-bold">Rs. {app.budget}</p>
                  <p className="text-sm">{app.status}</p>
                </div>
              ))
            )}
          </div>
        </div>

        {/* QUICK ACTIONS */}
        <div className="grid grid-cols-1 gap-5 md:grid-cols-4">
          <ActionCard
            title={t("workerProfile")}
            desc={t("workerProfileDescription")}
            onClick={() => navigate("/profile")}
          />
          <ActionCard
            title={t("exploreTasks")}
            desc={t("exploreTasksDescription")}
            onClick={() => navigate("/tasks")}
          />
          <ActionCard
            title={t("myJobs")}
            desc={t("myJobsDescription")}
            onClick={() => navigate("/my-jobs")}
          />
          <ActionCard
            title={t("performance")}
            desc={t("performanceDescription")}
          />
        </div>

      </div>
    </div>
  );
}

// ---------- COMPONENTS ----------

function Card({ title, value }) {
  return (
    <div className="bg-white p-5 rounded-3xl shadow-lg">
      <p className="text-sm text-gray-500">{title}</p>
      <h2 className="text-2xl font-bold">{value || 0}</h2>
    </div>
  );
}

function ActionCard({ title, desc, onClick }) {
  return (
    <button
      onClick={onClick}
      className="bg-white p-5 rounded-3xl shadow-lg text-left"
    >
      <h3 className="font-bold">{title}</h3>
      <p className="text-sm text-gray-500 mt-2">{desc}</p>
    </button>
  );
}