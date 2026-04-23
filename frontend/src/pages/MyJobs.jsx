import { useEffect, useState } from "react";
import {
  getClientTasks,
  getApplicationsForTask,
  acceptApplication,
  rejectApplication,
  getWorkerApplications,
  getAssignedJobs,
} from "../services/api";

export default function MyJobs() {
  const user = JSON.parse(localStorage.getItem("user") || "null");
  const role = user?.role?.toUpperCase();

  const [tasks, setTasks] = useState([]);
  const [applications, setApplications] = useState({});
  const [workerApps, setWorkerApps] = useState([]);
  const [assignedJobs, setAssignedJobs] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchData();
  }, []);

  async function fetchData() {
    try {
      setLoading(true);

      if (role === "CLIENT") {
        const tasksRes = await getClientTasks();
        setTasks(tasksRes || []);

        // fetch applications per task
        const appsMap = {};
        for (let t of tasksRes) {
          const apps = await getApplicationsForTask(t.id);
          appsMap[t.id] = apps;
        }
        setApplications(appsMap);
      }

      if (role === "WORKER") {
        const apps = await getWorkerApplications();
        const jobs = await getAssignedJobs();

        setWorkerApps(apps || []);
        setAssignedJobs(jobs || []);
      }
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  }

  // -------- CLIENT ACTIONS --------
  const handleAccept = async (id) => {
    await acceptApplication(id);
    alert("Accepted");
    fetchData();
  };

  const handleReject = async (id) => {
    await rejectApplication(id);
    alert("Rejected");
    fetchData();
  };

  // -------- UI --------
  if (loading) return <div className="p-10 text-center">Loading...</div>;

  return (
    <div className="p-6 space-y-6">

      {/* CLIENT VIEW */}
      {role === "CLIENT" && (
        <>
          <h1 className="text-2xl font-bold">My Posted Tasks</h1>

          {tasks.map((task) => (
            <div key={task.id} className="border p-4 rounded-xl">

              <h2 className="font-bold">{task.title}</h2>
              <p>{task.category}</p>
              <p>Rs. {task.budget}</p>
              <p>Status: {task.status}</p>

              <h3 className="mt-3 font-semibold">Applications</h3>

              {applications[task.id]?.length === 0 ? (
                <p>No applications</p>
              ) : (
                applications[task.id]?.map((app) => (
                  <div key={app.id} className="border mt-2 p-3 rounded">

                    <p>{app.workerName}</p>
                    <p>{app.workerEmail}</p>
                    <p>Status: {app.status}</p>

                    {app.status === "APPLIED" && (
                      <div className="flex gap-2 mt-2">
                        <button
                          onClick={() => handleAccept(app.id)}
                          className="bg-green-600 text-white px-3 py-2 rounded"
                        >
                          Accept
                        </button>

                        <button
                          onClick={() => handleReject(app.id)}
                          className="bg-red-600 text-white px-3 py-2 rounded"
                        >
                          Reject
                        </button>
                      </div>
                    )}

                  </div>
                ))
              )}

            </div>
          ))}
        </>
      )}

      {/* WORKER VIEW */}
      {role === "WORKER" && (
        <>
          <h1 className="text-2xl font-bold">My Applications</h1>

          {workerApps.map((app) => (
            <div key={app.id} className="border p-4 rounded-xl">
              <h2>{app.title}</h2>
              <p>Status: {app.status}</p>
            </div>
          ))}

          <h1 className="text-2xl font-bold mt-6">Assigned Jobs</h1>

          {assignedJobs.map((job) => (
            <div key={job.id} className="border p-4 rounded-xl">
              <h2>{job.title}</h2>
              <p>Client: {job.clientName}</p>
              <p>Status: {job.status}</p>
            </div>
          ))}
        </>
      )}

    </div>
  );
}