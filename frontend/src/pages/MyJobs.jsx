import { useMemo, useState } from "react";

export default function MyJobs() {
  const [activeTab, setActiveTab] = useState("posted");
  const user = JSON.parse(localStorage.getItem("user") || "null");

  const postedJobs = useMemo(
    () => [
      {
        id: 1,
        title: "Fix kitchen water leak",
        budget: "Rs. 5,000",
        description: "Need a plumber to repair leaking kitchen pipe.",
        status: "Open",
        location: "Panadura, Colombo",
        category: "Plumbing",
      },
      {
        id: 2,
        title: "Paint living room walls",
        budget: "Rs. 18,000",
        description: "Need house painting for a small living room area.",
        status: "Pending",
        location: "Kalutara, Sri Lanka",
        category: "House Painting",
      },
    ],
    []
  );

  const appliedJobs = useMemo(
    () => [
      {
        id: 3,
        title: "Garden cleaning work",
        budget: "Rs. 10,000",
        description: "Need assistance for garden cleaning and waste removal.",
        status: "Applied",
        location: "Gampaha, Sri Lanka",
        category: "Cleaning",
      },
      {
        id: 4,
        title: "Install ceiling fan",
        budget: "Rs. 4,500",
        description: "Need an electrician to install a new ceiling fan.",
        status: "Accepted",
        location: "Moratuwa, Colombo",
        category: "Electrical",
      },
    ],
    []
  );

  const completedJobs = useMemo(
    () => [
      {
        id: 5,
        title: "Bathroom tile fixing",
        budget: "Rs. 12,000",
        description: "Tile repair work completed successfully.",
        status: "Completed",
        location: "Kegalle, Sri Lanka",
        category: "Masonry",
      },
    ],
    []
  );

  const currentJobs =
    activeTab === "posted"
      ? postedJobs
      : activeTab === "applied"
      ? appliedJobs
      : completedJobs;

  return (
    <div className="min-h-[calc(100vh-72px)] bg-slate-50 p-4 md:p-8">
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[280px_1fr]">
        {/* Sidebar */}
        <aside className="rounded-3xl bg-white p-6 shadow-lg">
          <div className="mb-6 border-b border-slate-200 pb-5 text-center">
            <div className="mx-auto mb-3 flex h-20 w-20 items-center justify-center rounded-full bg-sky-400 text-2xl font-bold text-white">
              {user?.first_name?.[0] || "U"}
            </div>
            <h3 className="text-xl font-bold text-slate-900">
              {user ? `${user.first_name} ${user.last_name}` : "User"}
            </h3>
            <p className="mt-1 text-sm text-slate-500">{user?.role || "Member"}</p>
          </div>

          <h3 className="mb-4 text-lg font-bold text-slate-900">My Jobs</h3>

          <div className="space-y-3">
            <button
              onClick={() => setActiveTab("posted")}
              className={`w-full rounded-xl px-4 py-3 text-left font-semibold transition ${
                activeTab === "posted"
                  ? "bg-[#1F6E8C] text-white"
                  : "bg-slate-200 text-slate-700 hover:bg-slate-300"
              }`}
            >
              Posted by Me
            </button>

            <button
              onClick={() => setActiveTab("applied")}
              className={`w-full rounded-xl px-4 py-3 text-left font-semibold transition ${
                activeTab === "applied"
                  ? "bg-[#1F6E8C] text-white"
                  : "bg-slate-200 text-slate-700 hover:bg-slate-300"
              }`}
            >
              Applied by Me
            </button>

            <button
              onClick={() => setActiveTab("completed")}
              className={`w-full rounded-xl px-4 py-3 text-left font-semibold transition ${
                activeTab === "completed"
                  ? "bg-[#1F6E8C] text-white"
                  : "bg-slate-200 text-slate-700 hover:bg-slate-300"
              }`}
            >
              Completed
            </button>
          </div>

          <div className="mt-6 rounded-2xl border border-slate-200 bg-slate-50 p-4">
            <p className="mb-3 font-bold text-slate-800">Quick Summary</p>
            <div className="space-y-2 text-sm text-slate-600">
              <div className="flex justify-between">
                <span>Posted</span>
                <strong>{postedJobs.length}</strong>
              </div>
              <div className="flex justify-between">
                <span>Applied</span>
                <strong>{appliedJobs.length}</strong>
              </div>
              <div className="flex justify-between">
                <span>Completed</span>
                <strong>{completedJobs.length}</strong>
              </div>
            </div>
          </div>
        </aside>

        {/* Main content */}
        <main className="rounded-3xl bg-white p-6 shadow-lg md:p-8">
          <div className="mb-6 flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
            <div>
              <h2 className="text-3xl font-extrabold text-slate-900">
                {activeTab === "posted"
                  ? "Posted by Me"
                  : activeTab === "applied"
                  ? "Applied by Me"
                  : "Completed Jobs"}
              </h2>
              <p className="mt-1 text-sm text-slate-500">
                {currentJobs.length} job{currentJobs.length !== 1 ? "s" : ""} available
              </p>
            </div>

            <select className="rounded-xl border border-slate-300 px-4 py-3 text-sm outline-none">
              <option>Newest First</option>
              <option>Oldest First</option>
              <option>Highest Budget</option>
            </select>
          </div>

          <div className="space-y-5">
            {currentJobs.map((job) => (
              <div
                key={job.id}
                className="flex flex-col gap-4 rounded-2xl border border-slate-200 bg-slate-50 p-5 shadow-sm transition hover:shadow-md md:flex-row"
              >
                <div className="h-14 w-14 rounded-xl bg-sky-200"></div>

                <div className="flex-1">
                  <div className="mb-2 flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
                    <h3 className="text-xl font-bold text-slate-900">{job.title}</h3>

                    <span
                      className={`w-fit rounded-full px-3 py-1 text-xs font-bold ${
                        job.status === "Completed"
                          ? "bg-green-100 text-green-700"
                          : job.status === "Accepted"
                          ? "bg-blue-100 text-blue-700"
                          : job.status === "Applied"
                          ? "bg-yellow-100 text-yellow-700"
                          : job.status === "Pending"
                          ? "bg-red-100 text-red-600"
                          : "bg-slate-200 text-slate-700"
                      }`}
                    >
                      {job.status}
                    </span>
                  </div>

                  <p className="mb-2 text-lg font-extrabold text-[#1F6E8C]">
                    {job.budget}
                  </p>

                  <p className="mb-3 text-sm leading-6 text-slate-600">
                    {job.description}
                  </p>

                  <div className="mb-4 flex flex-wrap items-center gap-2 text-sm text-slate-500">
                    <span>{job.category}</span>
                    <span>•</span>
                    <span>{job.location}</span>
                  </div>

                  <div className="flex flex-wrap gap-3">
                    <button className="rounded-xl bg-gradient-to-r from-[#2E8A99] to-[#1F6E8C] px-4 py-3 font-bold text-white">
                      View Details
                    </button>
                    <button className="rounded-xl border border-slate-300 bg-white px-4 py-3 font-semibold text-slate-700">
                      More
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </main>
      </div>
    </div>
  );
}