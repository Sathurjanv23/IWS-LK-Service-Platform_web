import { useMemo } from "react";
import { useNavigate } from "react-router-dom";

export default function ClientDashboard() {
  const navigate = useNavigate();
  const user = JSON.parse(localStorage.getItem("user") || "null");

  const stats = useMemo(
    () => [
      { title: "Tasks Posted", value: 12, color: "bg-blue-500" },
      { title: "Open Tasks", value: 5, color: "bg-green-500" },
      { title: "Pending Applications", value: 7, color: "bg-amber-500" },
      { title: "Completed Jobs", value: 9, color: "bg-purple-500" },
    ],
    []
  );

  const myTasks = useMemo(
    () => [
      {
        id: 1,
        title: "Fix water pipe",
        category: "Plumbing",
        budget: "Rs. 5000",
        status: "Open",
        location: "Panadura, Colombo",
      },
      {
        id: 2,
        title: "Paint bedroom wall",
        category: "House Painting",
        budget: "Rs. 10000",
        status: "Pending",
        location: "Kalutara, Sri Lanka",
      },
      {
        id: 3,
        title: "Install fan",
        category: "Electrical",
        budget: "Rs. 4500",
        status: "Completed",
        location: "Moratuwa, Colombo",
      },
    ],
    []
  );

  const recentWorkers = useMemo(
    () => [
      {
        id: 1,
        name: "Saman Silva",
        skill: "Plumbing",
        rating: "4.8",
      },
      {
        id: 2,
        name: "Nuwan Perera",
        skill: "Electrical",
        rating: "4.6",
      },
      {
        id: 3,
        name: "Kamal Fernando",
        skill: "Painting",
        rating: "4.9",
      },
    ],
    []
  );

  return (
    <div className="min-h-[calc(100vh-72px)] bg-slate-50 p-4 md:p-8">
      <div className="mx-auto max-w-7xl space-y-6">
        <div className="rounded-3xl bg-white p-6 shadow-lg">
          <h1 className="text-3xl font-extrabold text-slate-900">
            Client Dashboard
          </h1>
          <p className="mt-2 text-slate-500">
            Welcome back, {user?.first_name || "Client"} 👋 Manage your tasks,
            review workers, and track progress here.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 xl:grid-cols-4">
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

        <div className="grid grid-cols-1 gap-6 xl:grid-cols-[1.1fr_0.9fr]">
          <div className="rounded-3xl bg-white p-6 shadow-lg">
            <div className="mb-5 flex items-center justify-between">
              <h2 className="text-2xl font-bold text-slate-900">My Recent Tasks</h2>
              <button
                onClick={() => navigate("/post-task")}
                className="rounded-xl bg-[#1F6E8C] px-4 py-2 text-sm font-semibold text-white"
              >
                Post New Task
              </button>
            </div>

            <div className="space-y-4">
              {myTasks.map((task) => (
                <div
                  key={task.id}
                  className="rounded-2xl border border-slate-200 bg-slate-50 p-4"
                >
                  <div className="mb-2 flex items-center justify-between gap-3">
                    <h3 className="font-bold text-slate-900">{task.title}</h3>
                    <span
                      className={`rounded-full px-3 py-1 text-xs font-bold ${
                        task.status === "Open"
                          ? "bg-green-100 text-green-700"
                          : task.status === "Pending"
                          ? "bg-yellow-100 text-yellow-700"
                          : "bg-purple-100 text-purple-700"
                      }`}
                    >
                      {task.status}
                    </span>
                  </div>

                  <p className="text-sm text-slate-500">{task.category}</p>
                  <p className="mt-2 font-bold text-[#1F6E8C]">{task.budget}</p>
                  <p className="mt-1 text-sm text-slate-500">{task.location}</p>

                  <div className="mt-4 flex gap-3">
                    <button className="rounded-xl bg-slate-900 px-4 py-2 text-sm font-semibold text-white">
                      View
                    </button>
                    <button className="rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700">
                      Edit
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-3xl bg-white p-6 shadow-lg">
            <div className="mb-5 flex items-center justify-between">
              <h2 className="text-2xl font-bold text-slate-900">Top Workers</h2>
              <button
                onClick={() => navigate("/tasks")}
                className="rounded-xl bg-[#1F6E8C] px-4 py-2 text-sm font-semibold text-white"
              >
                Browse More
              </button>
            </div>

            <div className="space-y-4">
              {recentWorkers.map((worker) => (
                <div
                  key={worker.id}
                  className="flex items-center justify-between rounded-2xl border border-slate-200 bg-slate-50 p-4"
                >
                  <div>
                    <h3 className="font-bold text-slate-900">{worker.name}</h3>
                    <p className="text-sm text-slate-500">{worker.skill}</p>
                  </div>

                  <div className="text-right">
                    <p className="text-sm font-bold text-amber-600">
                      ⭐ {worker.rating}
                    </p>
                    <button className="mt-2 rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-700">
                      View
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-5 md:grid-cols-3">
          <button
            onClick={() => navigate("/post-task")}
            className="rounded-3xl bg-white p-5 text-left shadow-lg transition hover:shadow-xl"
          >
            <h3 className="text-xl font-bold text-slate-900">Post New Task</h3>
            <p className="mt-2 text-sm leading-6 text-slate-500">
              Create a new service request and find workers quickly.
            </p>
          </button>

          <button
            onClick={() => navigate("/my-jobs")}
            className="rounded-3xl bg-white p-5 text-left shadow-lg transition hover:shadow-xl"
          >
            <h3 className="text-xl font-bold text-slate-900">Track My Jobs</h3>
            <p className="mt-2 text-sm leading-6 text-slate-500">
              Monitor your current, pending, and completed job requests.
            </p>
          </button>

          <button
            onClick={() => navigate("/profile")}
            className="rounded-3xl bg-white p-5 text-left shadow-lg transition hover:shadow-xl"
          >
            <h3 className="text-xl font-bold text-slate-900">Update Profile</h3>
            <p className="mt-2 text-sm leading-6 text-slate-500">
              Manage your personal account settings and contact details.
            </p>
          </button>
        </div>
      </div>
    </div>
  );
}