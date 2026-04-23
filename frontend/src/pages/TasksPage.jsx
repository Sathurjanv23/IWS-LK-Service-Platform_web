import { useEffect, useState } from "react";
import { getTasks } from "../services/api";

export default function TasksPage() {
  const [tasks, setTasks] = useState([]);
  const [loading, setLoading] = useState(true);

  const categories = [
    "Technicians",
    "Vehicles",
    "IT",
    "Professional",
    "Personalised Services",
    "Printing",
    "House",
    "Beauty & Event",
    "Other",
  ];

  useEffect(() => {
    async function fetchTasks() {
      try {
        const data = await getTasks();
        setTasks(data);
      } catch (error) {
        alert("Failed to load tasks");
      } finally {
        setLoading(false);
      }
    }

    fetchTasks();
  }, []);

  return (
    <div className="min-h-[calc(100vh-72px)] bg-slate-50 p-4 md:p-7">
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[280px_1fr]">
        {/* Sidebar */}
        <aside className="rounded-2xl bg-white p-5 shadow-md lg:sticky lg:top-24">
          <div className="mb-5 flex flex-col gap-3">
            <input
              type="text"
              placeholder="Search for jobs..."
              className="rounded-xl border border-slate-300 px-4 py-3 text-sm outline-none focus:border-sky-600"
            />
            <button className="rounded-xl bg-gradient-to-r from-[#2E8A99] to-[#1F6E8C] py-3 font-bold text-white">
              Search
            </button>
          </div>

          <div className="flex flex-col gap-3">
            {categories.map((category, index) => (
              <button
                key={index}
                className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-700 transition hover:bg-slate-100"
              >
                <span>{category}</span>
                <span>▾</span>
              </button>
            ))}
          </div>

          <button className="mt-4 w-full rounded-xl bg-green-600 py-3 font-bold text-white">
            Reset All
          </button>

          <div className="mt-5 rounded-2xl border border-dashed border-slate-300 bg-slate-50 p-4 text-center">
            <h4 className="mb-2 font-bold text-slate-800">Advertise Here</h4>
            <p className="mb-3 text-sm leading-6 text-slate-500">
              Space available for your advertisements
            </p>
            <button className="rounded-xl bg-[#1F6E8C] px-4 py-2 font-semibold text-white">
              Learn More
            </button>
          </div>
        </aside>

        {/* Main content */}
        <main className="rounded-2xl bg-white p-5 shadow-md">
          <div className="mb-6 flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
            <div>
              <h2 className="text-3xl font-bold text-slate-900">
                Available Tasks
              </h2>
              <p className="mt-1 text-sm text-slate-500">
                {loading ? "Loading..." : `${tasks.length} jobs found`}
              </p>
            </div>

            <select className="rounded-xl border border-slate-300 px-4 py-3 text-sm outline-none">
              <option>Newest</option>
              <option>Oldest</option>
              <option>Highest Budget</option>
              <option>Lowest Budget</option>
            </select>
          </div>

          {loading ? (
            <p className="text-slate-500">Loading tasks...</p>
          ) : tasks.length === 0 ? (
            <p className="text-slate-500">No tasks found</p>
          ) : (
            <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 xl:grid-cols-3">
              {tasks.map((task) => (
                <div
                  key={task._id}
                  className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm transition hover:-translate-y-1 hover:shadow-lg"
                >
                  <img
                    src="https://images.unsplash.com/photo-1504307651254-35680f356dfd?auto=format&fit=crop&w=800&q=80"
                    alt={task.title}
                    className="h-44 w-full object-cover"
                  />

                  <div className="p-4">
                    <div className="mb-2 flex justify-end">
                      <span
                        className={`rounded-full px-3 py-1 text-xs font-bold ${
                          task.urgency === "High"
                            ? "bg-red-100 text-red-600"
                            : task.urgency === "Medium"
                            ? "bg-yellow-100 text-yellow-700"
                            : "bg-green-100 text-green-700"
                        }`}
                      >
                        {task.urgency}
                      </span>
                    </div>

                    <h3 className="mb-2 text-xl font-bold text-slate-900">
                      {task.title}
                    </h3>

                    <p className="mb-2 text-lg font-extrabold text-[#1F6E8C]">
                      Rs. {task.budget}
                    </p>

                    <p className="mb-1 text-sm text-slate-600">
                      {task.category}
                    </p>
                    <p className="mb-4 text-sm text-slate-600">
                      {task.town}, {task.district}
                    </p>

                    <button className="w-full rounded-xl bg-gradient-to-r from-[#2E8A99] to-[#1F6E8C] py-3 font-bold text-white">
                      Apply Now
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </main>
      </div>
    </div>
  );
}