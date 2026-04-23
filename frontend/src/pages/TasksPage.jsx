import { useEffect, useMemo, useState } from "react";
import { getAvailableTasks, applyForTask } from "../services/api";
import { useLanguage } from "../context/LanguageContext";

export default function TasksPage() {
  const { t } = useLanguage();

  const user = JSON.parse(localStorage.getItem("user") || "null");
  const role = user?.role?.toUpperCase();

  const [tasks, setTasks] = useState([]);
  const [loading, setLoading] = useState(true);
  const [applyingId, setApplyingId] = useState(null);

  const [selectedCategory, setSelectedCategory] = useState("ALL");
  const [selectedStatus, setSelectedStatus] = useState("ALL");
  const [searchTerm, setSearchTerm] = useState("");

  useEffect(() => {
    fetchTasks();
  }, []);

  async function fetchTasks() {
    try {
      setLoading(true);

      const res =
        role === "WORKER"
          ? await getAvailableTasks()
          : await getAvailableTasks();

      setTasks(res || []);
    } catch (error) {
      console.error(error);
      alert(error.message || t("failedFetchTasks"));
    } finally {
      setLoading(false);
    }
  }

  // ---------------- APPLY ----------------
  const handleApply = async (taskId) => {
    try {
      setApplyingId(taskId);

      await applyForTask(taskId);

      alert("Applied successfully 🎉");

      fetchTasks(); // refresh
    } catch (error) {
      console.error(error);
      alert(error.message || "Apply failed");
    } finally {
      setApplyingId(null);
    }
  };

  // ---------------- FILTERS ----------------
  const categories = useMemo(() => {
    const unique = [...new Set(tasks.map((t) => t.category))];
    return ["ALL", ...unique];
  }, [tasks]);

  const filteredTasks = useMemo(() => {
    return tasks.filter((task) => {
      const matchCategory =
        selectedCategory === "ALL" || task.category === selectedCategory;

      const matchStatus =
        selectedStatus === "ALL" || task.status === selectedStatus;

      const matchSearch =
        task.title?.toLowerCase().includes(searchTerm.toLowerCase()) ||
        task.location?.toLowerCase().includes(searchTerm.toLowerCase());

      return matchCategory && matchStatus && matchSearch;
    });
  }, [tasks, selectedCategory, selectedStatus, searchTerm]);

  return (
    <div className="min-h-[calc(100vh-72px)] bg-slate-50 p-4 md:p-8">
      <div className="mx-auto max-w-7xl space-y-6">

        {/* HEADER */}
        <div className="bg-white p-6 rounded-3xl shadow-lg">
          <h1 className="text-3xl font-bold">{t("tasksPageTitle")}</h1>
        </div>

        {/* FILTER */}
        <div className="bg-white p-5 rounded-3xl shadow-lg grid md:grid-cols-4 gap-4">
          <input
            placeholder="Search..."
            className="border px-3 py-2 rounded"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
          />

          <select
            value={selectedCategory}
            onChange={(e) => setSelectedCategory(e.target.value)}
            className="border px-3 py-2 rounded"
          >
            {categories.map((c) => (
              <option key={c}>{c}</option>
            ))}
          </select>

          <select
            value={selectedStatus}
            onChange={(e) => setSelectedStatus(e.target.value)}
            className="border px-3 py-2 rounded"
          >
            <option value="ALL">All</option>
            <option value="Open">Open</option>
            <option value="Assigned">Assigned</option>
            <option value="Completed">Completed</option>
          </select>

          <div className="flex items-center justify-center">
            Total: {filteredTasks.length}
          </div>
        </div>

        {/* TASK LIST */}
        {loading ? (
          <div className="bg-white p-10 text-center">Loading...</div>
        ) : (
          <div className="grid md:grid-cols-3 gap-5">
            {filteredTasks.map((task) => (
              <div key={task.id} className="bg-white p-5 rounded-2xl shadow">

                <h2 className="font-bold text-lg">{task.title}</h2>
                <p className="text-sm text-gray-500">{task.category}</p>
                <p className="text-sm">{task.location}</p>

                <p className="text-[#1F6E8C] font-bold mt-2">
                  Rs. {task.budget}
                </p>

                <p className="text-sm mt-1">{task.status}</p>

                {/* APPLY BUTTON */}
                {role === "WORKER" && task.status === "Open" && (
                  <button
                    onClick={() => handleApply(task.id)}
                    disabled={applyingId === task.id}
                    className="mt-3 w-full bg-green-600 text-white py-2 rounded"
                  >
                    {applyingId === task.id ? "Applying..." : "Apply"}
                  </button>
                )}

              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}