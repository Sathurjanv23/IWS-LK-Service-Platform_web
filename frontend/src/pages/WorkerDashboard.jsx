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
  const [stats, setStats] = useState({
    availableJobs: 0,
    appliedJobs: 0,
    assignedJobs: 0,
    completedJobs: 0,
    averageRating: 0,
  });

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

      setStats({
        availableJobs: dashboard?.stats?.availableJobs || 0,
        appliedJobs: dashboard?.stats?.appliedJobs || 0,
        assignedJobs: dashboard?.stats?.assignedJobs || 0,
        completedJobs: dashboard?.stats?.completedJobs || 0,
        averageRating: dashboard?.stats?.averageRating || 0,
      });

      setAssignedJobs(Array.isArray(jobs) ? jobs : []);
      setApplications(Array.isArray(apps) ? apps : []);
    } catch (error) {
      console.error("Worker dashboard error:", error);
      alert(error.message || "Failed to load worker dashboard");
    } finally {
      setLoading(false);
    }
  }

  const handleComplete = async (taskId) => {
    const confirmComplete = window.confirm(
      "Are you sure you want to mark this job as completed?"
    );

    if (!confirmComplete) return;

    try {
      await markJobComplete(taskId);
      alert("Job marked as complete ✅");
      fetchData();
    } catch (error) {
      console.error("Complete job error:", error);
      alert(error.message || "Failed to complete job");
    }
  };

  if (loading) {
    return (
      <div className="flex min-h-[calc(100vh-72px)] items-center justify-center bg-slate-50">
        <p className="text-lg font-semibold text-slate-600">
          Loading Worker Dashboard...
        </p>
      </div>
    );
  }

  return (
    <div className="min-h-[calc(100vh-72px)] bg-slate-50 p-4 md:p-8">
      <div className="mx-auto max-w-7xl space-y-6">
        <div className="rounded-3xl bg-gradient-to-r from-[#1F6E8C] to-[#2E8A99] p-6 text-white shadow-lg">
          <h1 className="text-3xl font-extrabold">
            {t("workerDashboard") || "Worker Dashboard"}
          </h1>

          <p className="mt-2 text-white/90">
            {t("welcomeBack") || "Welcome back"}{" "}
            {user?.name || user?.first_name || "Worker"} 👋
          </p>

          <p className="mt-1 text-sm text-white/80">
            Your account only shows your own applications, assigned jobs, and
            public available tasks.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-5">
          <Card
            title={t("availableJobs") || "Available Jobs"}
            value={stats.availableJobs}
          />
          <Card
            title={t("appliedJobs") || "Applied Jobs"}
            value={stats.appliedJobs}
          />
          <Card
            title={t("assignedJobs") || "Assigned Jobs"}
            value={stats.assignedJobs}
          />
          <Card
            title={t("completedJobs") || "Completed Jobs"}
            value={stats.completedJobs}
          />
          <Card
            title={t("averageRating") || "Average Rating"}
            value={stats.averageRating}
          />
        </div>

        <div className="grid grid-cols-1 gap-6 xl:grid-cols-[1.1fr_0.9fr]">
          <div className="rounded-3xl bg-white p-6 shadow-lg">
            <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h2 className="text-xl font-bold">
                  {t("assignedJobs") || "Assigned Jobs"}
                </h2>
                <p className="text-sm text-gray-500">
                  Jobs accepted by clients and assigned to you.
                </p>
              </div>

              <button
                onClick={() => navigate("/my-jobs")}
                className="rounded-xl bg-[#1F6E8C] px-4 py-2 font-semibold text-white transition hover:bg-[#15566f]"
              >
                {t("viewAll") || "View All"}
              </button>
            </div>

            {assignedJobs.length === 0 ? (
              <EmptyBox text="No assigned jobs yet." />
            ) : (
              assignedJobs.slice(0, 5).map((job) => (
                <JobCard
                  key={job.id}
                  job={job}
                  onComplete={() => handleComplete(job.id)}
                />
              ))
            )}
          </div>

          <div className="rounded-3xl bg-white p-6 shadow-lg">
            <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h2 className="text-xl font-bold">
                  {t("recentApplications") || "Recent Applications"}
                </h2>
                <p className="text-sm text-gray-500">
                  Your latest applied task requests.
                </p>
              </div>

              <button
                onClick={() => navigate("/tasks")}
                className="rounded-xl bg-[#1F6E8C] px-4 py-2 font-semibold text-white transition hover:bg-[#15566f]"
              >
                {t("exploreTasks") || "Explore Tasks"}
              </button>
            </div>

            {applications.length === 0 ? (
              <EmptyBox text="No applications yet. Apply for a task first." />
            ) : (
              applications.slice(0, 5).map((app) => (
                <ApplicationCard key={app.id} app={app} />
              ))
            )}
          </div>
        </div>

        <div className="grid grid-cols-1 gap-5 md:grid-cols-4">
          <ActionCard
            title={t("workerProfile") || "Worker Profile"}
            desc={
              t("workerProfileDescription") ||
              "Manage your personal worker profile."
            }
            onClick={() => navigate("/profile")}
          />

          <ActionCard
            title={t("exploreTasks") || "Explore Tasks"}
            desc={
              t("exploreTasksDescription") ||
              "Find public available tasks near you."
            }
            onClick={() => navigate("/tasks")}
          />

          <ActionCard
            title={t("myJobs") || "My Jobs"}
            desc={t("myJobsDescription") || "View your assigned jobs."}
            onClick={() => navigate("/my-jobs")}
          />

          <ActionCard
            title={t("applications") || "Applications"}
            desc="Check your applied, accepted, and rejected job requests."
            onClick={() => navigate("/my-jobs")}
          />
        </div>
      </div>
    </div>
  );
}

function Card({ title, value }) {
  return (
    <div className="rounded-3xl bg-white p-5 shadow-lg transition hover:-translate-y-1 hover:shadow-xl">
      <p className="text-sm font-medium text-gray-500">{title}</p>
      <h2 className="mt-2 text-2xl font-extrabold text-slate-900">
        {value ?? 0}
      </h2>
    </div>
  );
}

function JobCard({ job, onComplete }) {
  const isCompleted = job.status === "Completed";

  return (
    <div className="mb-3 rounded-2xl border border-gray-100 bg-slate-50 p-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h3 className="text-lg font-bold text-slate-900">
            {job.title || "Untitled Job"}
          </h3>

          <p className="text-sm text-gray-500">
            {job.category || "General Service"}
          </p>

          <p className="mt-1 font-bold text-[#1F6E8C]">
            Rs. {job.budget || "0"}
          </p>

          <div className="mt-2 space-y-1 text-sm text-gray-600">
            <p>Client: {job.clientName || job.ownerName || "Client"}</p>
            <p>Location: {job.location || "Not specified"}</p>
            <p>District: {job.district || "Not specified"}</p>
            <p>Town: {job.town || "Not specified"}</p>
          </div>
        </div>

        <StatusBadge status={job.status} />
      </div>

      {!isCompleted && (
        <button
          onClick={onComplete}
          className="mt-4 rounded-xl bg-green-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-green-700"
        >
          Mark Complete
        </button>
      )}
    </div>
  );
}

function ApplicationCard({ app }) {
  return (
    <div className="mb-3 rounded-2xl border border-gray-100 bg-slate-50 p-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 className="font-bold text-slate-900">
            {app.title || "Untitled Task"}
          </h3>

          <p className="text-sm text-gray-500">
            {app.category || "General Service"}
          </p>

          <p className="mt-1 font-bold text-[#1F6E8C]">
            Rs. {app.budget || "0"}
          </p>

          <p className="mt-1 text-sm text-gray-600">
            Location: {app.location || "Not specified"}
          </p>
        </div>

        <StatusBadge status={app.status || "APPLIED"} />
      </div>
    </div>
  );
}

function StatusBadge({ status }) {
  const cleanStatus = status || "Pending";

  const color =
    cleanStatus === "Completed"
      ? "bg-green-100 text-green-700"
      : cleanStatus === "Assigned" || cleanStatus === "ACCEPTED"
      ? "bg-blue-100 text-blue-700"
      : cleanStatus === "REJECTED"
      ? "bg-red-100 text-red-700"
      : "bg-yellow-100 text-yellow-700";

  return (
    <span
      className={`whitespace-nowrap rounded-full px-3 py-1 text-xs font-bold ${color}`}
    >
      {cleanStatus}
    </span>
  );
}

function EmptyBox({ text }) {
  return (
    <div className="rounded-2xl border border-dashed border-gray-300 p-6 text-center text-sm text-gray-500">
      {text}
    </div>
  );
}

function ActionCard({ title, desc, onClick }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="rounded-3xl bg-white p-5 text-left shadow-lg transition hover:-translate-y-1 hover:shadow-xl"
    >
      <h3 className="font-bold text-slate-900">{title}</h3>
      <p className="mt-2 text-sm text-gray-500">{desc}</p>
    </button>
  );
}