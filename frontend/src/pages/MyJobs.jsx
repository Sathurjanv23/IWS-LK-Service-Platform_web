import { useEffect, useState } from "react";
import {
  getClientTasks,
  getApplicationsForTask,
  acceptApplication,
  rejectApplication,
  getWorkerApplications,
  getAssignedJobs,
  markJobComplete,
} from "../services/api";

export default function MyJobs() {
  const user = JSON.parse(localStorage.getItem("user") || "null");
  const role = user?.role?.toUpperCase();

  const [tasks, setTasks] = useState([]);
  const [applications, setApplications] = useState({});
  const [workerApps, setWorkerApps] = useState([]);
  const [assignedJobs, setAssignedJobs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState(false);

  useEffect(() => {
    fetchData();
  }, []);

  async function fetchData() {
    try {
      setLoading(true);

      if (role === "CLIENT") {
        const tasksRes = await getClientTasks();
        const safeTasks = Array.isArray(tasksRes) ? tasksRes : [];
        setTasks(safeTasks);

        const appsMap = {};

        for (const task of safeTasks) {
          try {
            const apps = await getApplicationsForTask(task.id);
            appsMap[task.id] = Array.isArray(apps) ? apps : [];
          } catch (error) {
            console.error("Applications fetch error:", error);
            appsMap[task.id] = [];
          }
        }

        setApplications(appsMap);
      }

      if (role === "WORKER") {
        const apps = await getWorkerApplications();
        const jobs = await getAssignedJobs();

        setWorkerApps(Array.isArray(apps) ? apps : []);
        setAssignedJobs(Array.isArray(jobs) ? jobs : []);
      }
    } catch (err) {
      console.error("MyJobs fetch error:", err);
      alert(err.message || "Failed to load jobs");
    } finally {
      setLoading(false);
    }
  }

  const handleAccept = async (id) => {
    const ok = window.confirm("Are you sure you want to accept this worker?");
    if (!ok) return;

    try {
      setActionLoading(true);
      await acceptApplication(id);
      alert("Application accepted ✅");
      fetchData();
    } catch (error) {
      console.error(error);
      alert(error.message || "Accept failed");
    } finally {
      setActionLoading(false);
    }
  };

  const handleReject = async (id) => {
    const ok = window.confirm("Are you sure you want to reject this worker?");
    if (!ok) return;

    try {
      setActionLoading(true);
      await rejectApplication(id);
      alert("Application rejected ❌");
      fetchData();
    } catch (error) {
      console.error(error);
      alert(error.message || "Reject failed");
    } finally {
      setActionLoading(false);
    }
  };

  const handleComplete = async (taskId) => {
    const ok = window.confirm("Mark this job as completed?");
    if (!ok) return;

    try {
      setActionLoading(true);
      await markJobComplete(taskId);
      alert("Job marked as complete ✅");
      fetchData();
    } catch (error) {
      console.error(error);
      alert(error.message || "Complete job failed");
    } finally {
      setActionLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="flex min-h-[calc(100vh-72px)] items-center justify-center bg-slate-50">
        <p className="text-lg font-semibold text-slate-600">Loading jobs...</p>
      </div>
    );
  }

  if (!role) {
    return (
      <div className="p-10 text-center">
        <h1 className="text-2xl font-bold text-red-600">Not logged in</h1>
        <p className="mt-2 text-gray-500">Please login again.</p>
      </div>
    );
  }

  return (
    <div className="min-h-[calc(100vh-72px)] bg-slate-50 p-4 md:p-8">
      <div className="mx-auto max-w-7xl space-y-6">
        <div className="rounded-3xl bg-gradient-to-r from-[#1F6E8C] to-[#2E8A99] p-6 text-white shadow-lg">
          <h1 className="text-3xl font-extrabold">
            {role === "CLIENT" ? "My Posted Tasks" : "My Jobs"}
          </h1>
          <p className="mt-2 text-white/90">
            {role === "CLIENT"
              ? "Manage your posted tasks and worker applications."
              : "View your applications and assigned jobs."}
          </p>
        </div>

        {role === "CLIENT" && (
          <ClientView
            tasks={tasks}
            applications={applications}
            onAccept={handleAccept}
            onReject={handleReject}
            actionLoading={actionLoading}
          />
        )}

        {role === "WORKER" && (
          <WorkerView
            workerApps={workerApps}
            assignedJobs={assignedJobs}
            onComplete={handleComplete}
            actionLoading={actionLoading}
          />
        )}

        {role === "ADMIN" && (
          <div className="rounded-3xl bg-white p-8 text-center shadow-lg">
            <h2 className="text-xl font-bold">Admin View</h2>
            <p className="mt-2 text-gray-500">
              Please use the Admin Dashboard to manage all tasks and users.
            </p>
          </div>
        )}
      </div>
    </div>
  );
}

function ClientView({
  tasks,
  applications,
  onAccept,
  onReject,
  actionLoading,
}) {
  if (tasks.length === 0) {
    return <EmptyBox text="You have not posted any tasks yet." />;
  }

  return (
    <div className="space-y-5">
      {tasks.map((task) => {
        const taskApps = applications[task.id] || [];

        return (
          <div key={task.id} className="rounded-3xl bg-white p-6 shadow-lg">
            <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
              <div>
                <h2 className="text-xl font-bold text-slate-900">
                  {task.title || "Untitled Task"}
                </h2>
                <p className="mt-1 text-sm text-gray-500">
                  {task.category || "General Service"}
                </p>
                <p className="mt-2 font-bold text-[#1F6E8C]">
                  Rs. {task.budget || "0"}
                </p>

                <div className="mt-2 grid gap-1 text-sm text-gray-600 md:grid-cols-2">
                  <p>Location: {task.location || "Not specified"}</p>
                  <p>District: {task.district || "Not specified"}</p>
                  <p>Town: {task.town || "Not specified"}</p>
                  <p>Urgency: {task.urgency || "Not specified"}</p>
                </div>
              </div>

              <StatusBadge status={task.status} />
            </div>

            <div className="mt-5 border-t pt-4">
              <h3 className="font-bold text-slate-900">Applications</h3>

              {taskApps.length === 0 ? (
                <div className="mt-3">
                  <EmptyBox text="No worker applications for this task yet." />
                </div>
              ) : (
                <div className="mt-3 grid gap-3">
                  {taskApps.map((app) => (
                    <div
                      key={app.id}
                      className="rounded-2xl border border-gray-100 bg-slate-50 p-4"
                    >
                      <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
                        <div>
                          <h4 className="font-bold text-slate-900">
                            {app.workerName || "Worker"}
                          </h4>
                          <p className="text-sm text-gray-600">
                            Email: {app.workerEmail || "Not available"}
                          </p>
                          <p className="text-sm text-gray-600">
                            Phone: {app.workerPhone || "Not available"}
                          </p>
                          <p className="text-sm text-gray-600">
                            Applied for: {app.title || "Task"}
                          </p>
                        </div>

                        <StatusBadge status={app.status} />
                      </div>

                      {app.status === "APPLIED" && (
                        <div className="mt-4 flex flex-wrap gap-2">
                          <button
                            disabled={actionLoading}
                            onClick={() => onAccept(app.id)}
                            className="rounded-xl bg-green-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-green-700 disabled:opacity-60"
                          >
                            Accept
                          </button>

                          <button
                            disabled={actionLoading}
                            onClick={() => onReject(app.id)}
                            className="rounded-xl bg-red-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-red-700 disabled:opacity-60"
                          >
                            Reject
                          </button>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}

function WorkerView({
  workerApps,
  assignedJobs,
  onComplete,
  actionLoading,
}) {
  return (
    <div className="grid grid-cols-1 gap-6 xl:grid-cols-[0.9fr_1.1fr]">
      <div className="rounded-3xl bg-white p-6 shadow-lg">
        <h2 className="text-xl font-bold text-slate-900">My Applications</h2>
        <p className="mt-1 text-sm text-gray-500">
          Tasks you have applied for.
        </p>

        <div className="mt-4">
          {workerApps.length === 0 ? (
            <EmptyBox text="No applications yet. Apply for available tasks first." />
          ) : (
            <div className="space-y-3">
              {workerApps.map((app) => (
                <div
                  key={app.id}
                  className="rounded-2xl border border-gray-100 bg-slate-50 p-4"
                >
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
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="rounded-3xl bg-white p-6 shadow-lg">
        <h2 className="text-xl font-bold text-slate-900">Assigned Jobs</h2>
        <p className="mt-1 text-sm text-gray-500">
          Jobs accepted by clients and assigned to you.
        </p>

        <div className="mt-4">
          {assignedJobs.length === 0 ? (
            <EmptyBox text="No assigned jobs yet." />
          ) : (
            <div className="space-y-3">
              {assignedJobs.map((job) => (
                <div
                  key={job.id}
                  className="rounded-2xl border border-gray-100 bg-slate-50 p-4"
                >
                  <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
                    <div>
                      <h3 className="font-bold text-slate-900">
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
                        <p>Contact: {job.contact_number || job.clientPhone || "Hidden"}</p>
                      </div>
                    </div>

                    <StatusBadge status={job.status} />
                  </div>

                  {job.status !== "Completed" && (
                    <button
                      disabled={actionLoading}
                      onClick={() => onComplete(job.id)}
                      className="mt-4 rounded-xl bg-green-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-green-700 disabled:opacity-60"
                    >
                      Mark Complete
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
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
      : cleanStatus === "Open"
      ? "bg-emerald-100 text-emerald-700"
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