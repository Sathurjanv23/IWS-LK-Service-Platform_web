import { useMemo } from "react";
import { useNavigate } from "react-router-dom";

export default function WorkerDashboard() {
  const navigate = useNavigate();
  const user = JSON.parse(localStorage.getItem("user") || "null");

  const stats = useMemo(
    () => [
      { title: "Applied Jobs", value: 18, color: "bg-blue-500" },
      { title: "Assigned Jobs", value: 6, color: "bg-green-500" },
      { title: "Completed Jobs", value: 14, color: "bg-purple-500" },
      { title: "Average Rating", value: "4.8", color: "bg-amber-500" },
    ],
    []
  );

  const assignedJobs = useMemo(
    () => [
      {
        id: 1,
        title: "Fix water pipe leak",
        category: "Plumbing",
        budget: "Rs. 5000",
        status: "Assigned",
        location: "Panadura, Colombo",
      },
      {
        id: 2,
        title: "Install new ceiling fan",
        category: "Electrical",
        budget: "Rs. 4500",
        status: "In Progress",
        location: "Moratuwa, Colombo",
      },
      {
        id: 3,
        title: "Bathroom wall painting",
        category: "House Painting",
        budget: "Rs. 9000",
        status: "Pending",
        location: "Kalutara, Sri Lanka",
      },
    ],
    []
  );

  const recommendedJobs = useMemo(
    () => [
      {
        id: 1,
        title: "Kitchen sink repair",
        category: "Plumbing",
        budget: "Rs. 3500",
        location: "Colombo",
      },
      {
        id: 2,
        title: "Fix switch board",
        category: "Electrical",
        budget: "Rs. 4000",
        location: "Gampaha",
      },
      {
        id: 3,
        title: "Paint bedroom",
        category: "House Painting",
        budget: "Rs. 11000",
        location: "Panadura",
      },
    ],
    []
  );

  return (
    <div className="min-h-[calc(100vh-72px)] bg-slate-50 p-4 md:p-8">
      <div className="mx-auto max-w-7xl space-y-6">
        {/* Header */}
        <div className="rounded-3xl bg-white p-6 shadow-lg">
          <h1 className="text-3xl font-extrabold text-slate-900">
            Worker Dashboard
          </h1>
          <p className="mt-2 text-slate-500">
            Welcome back, {user?.first_name || "Worker"} 👋 View assigned work,
            manage applications, and explore new opportunities.
          </p>
        </div>

        {/* Stats */}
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

        {/* Main content */}
        <div className="grid grid-cols-1 gap-6 xl:grid-cols-[1.1fr_0.9fr]">
          {/* Assigned Jobs */}
          <div className="rounded-3xl bg-white p-6 shadow-lg">
            <div className="mb-5 flex items-center justify-between">
              <h2 className="text-2xl font-bold text-slate-900">
                Assigned Jobs
              </h2>
              <button
                onClick={() => navigate("/my-jobs")}
                className="rounded-xl bg-[#1F6E8C] px-4 py-2 text-sm font-semibold text-white"
              >
                View All
              </button>
            </div>

            <div className="space-y-4">
              {assignedJobs.map((job) => (
                <div
                  key={job.id}
                  className="rounded-2xl border border-slate-200 bg-slate-50 p-4"
                >
                  <div className="mb-2 flex items-center justify-between gap-3">
                    <h3 className="font-bold text-slate-900">{job.title}</h3>
                    <span
                      className={`rounded-full px-3 py-1 text-xs font-bold ${
                        job.status === "Assigned"
                          ? "bg-green-100 text-green-700"
                          : job.status === "In Progress"
                          ? "bg-blue-100 text-blue-700"
                          : "bg-yellow-100 text-yellow-700"
                      }`}
                    >
                      {job.status}
                    </span>
                  </div>

                  <p className="text-sm text-slate-500">{job.category}</p>
                  <p className="mt-2 font-bold text-[#1F6E8C]">{job.budget}</p>
                  <p className="mt-1 text-sm text-slate-500">{job.location}</p>

                  <div className="mt-4 flex gap-3">
                    <button className="rounded-xl bg-slate-900 px-4 py-2 text-sm font-semibold text-white">
                      View
                    </button>
                    <button className="rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700">
                      Update
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Recommended Jobs */}
          <div className="rounded-3xl bg-white p-6 shadow-lg">
            <div className="mb-5 flex items-center justify-between">
              <h2 className="text-2xl font-bold text-slate-900">
                Recommended Jobs
              </h2>
              <button
                onClick={() => navigate("/tasks")}
                className="rounded-xl bg-[#1F6E8C] px-4 py-2 text-sm font-semibold text-white"
              >
                Browse More
              </button>
            </div>

            <div className="space-y-4">
              {recommendedJobs.map((job) => (
                <div
                  key={job.id}
                  className="rounded-2xl border border-slate-200 bg-slate-50 p-4"
                >
                  <h3 className="font-bold text-slate-900">{job.title}</h3>
                  <p className="mt-1 text-sm text-slate-500">{job.category}</p>
                  <p className="mt-2 font-bold text-[#1F6E8C]">{job.budget}</p>
                  <p className="mt-1 text-sm text-slate-500">{job.location}</p>

                  <div className="mt-4 flex gap-3">
                    <button className="rounded-xl bg-[#1F6E8C] px-4 py-2 text-sm font-semibold text-white">
                      Apply
                    </button>
                    <button className="rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700">
                      Save
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Bottom quick actions */}
        <div className="grid grid-cols-1 gap-5 md:grid-cols-3">
          <button
            onClick={() => navigate("/tasks")}
            className="rounded-3xl bg-white p-5 text-left shadow-lg transition hover:shadow-xl"
          >
            <h3 className="text-xl font-bold text-slate-900">Browse Jobs</h3>
            <p className="mt-2 text-sm leading-6 text-slate-500">
              Explore available jobs and apply based on your skills.
            </p>
          </button>

          <button
            onClick={() => navigate("/my-jobs")}
            className="rounded-3xl bg-white p-5 text-left shadow-lg transition hover:shadow-xl"
          >
            <h3 className="text-xl font-bold text-slate-900">Track My Work</h3>
            <p className="mt-2 text-sm leading-6 text-slate-500">
              Monitor assigned, in-progress, and completed jobs.
            </p>
          </button>

          <button
            onClick={() => navigate("/profile")}
            className="rounded-3xl bg-white p-5 text-left shadow-lg transition hover:shadow-xl"
          >
            <h3 className="text-xl font-bold text-slate-900">Update Profile</h3>
            <p className="mt-2 text-sm leading-6 text-slate-500">
              Manage your profile, contact details, and work preferences.
            </p>
          </button>
        </div>
      </div>
    </div>
  );
}