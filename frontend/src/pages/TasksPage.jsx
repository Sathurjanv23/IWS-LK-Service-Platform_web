import { useEffect, useMemo, useState } from "react";
import { MapPin, Clock, Star, Search, Grid3X3, Bell, ChevronDown } from "lucide-react";
import { getTasks, applyForTask } from "../services/api";

export default function TasksPage() {
  const [tasks, setTasks] = useState([]);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [district, setDistrict] = useState("");
  const [sort, setSort] = useState("newest");
  const [loading, setLoading] = useState(true);
  const [applyingId, setApplyingId] = useState(null);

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

  const districts = [
    "Colombo",
    "Gampaha",
    "Kalutara",
    "Kandy",
    "Galle",
    "Jaffna",
    "Kegalle",
    "Kurunegala",
  ];

  const categoryImages = {
    Gardening:
      "https://images.unsplash.com/photo-1416879595882-3373a0480b5b?w=600&auto=format&fit=crop",
    Carpentry:
      "https://images.unsplash.com/photo-1504917595217-d4dc5ebe6122?w=600&auto=format&fit=crop",
    Plumbing:
      "https://images.unsplash.com/photo-1607472586893-edb57bdc0e39?w=600&auto=format&fit=crop",
    Electrical:
      "https://images.unsplash.com/photo-1621905251189-08b45d6a269e?w=600&auto=format&fit=crop",
    Painting:
      "https://images.unsplash.com/photo-1562259949-e8e7689d7828?w=600&auto=format&fit=crop",
    Cleaning:
      "https://images.unsplash.com/photo-1581578731548-c64695cc6952?w=600&auto=format&fit=crop",
  };

  const fallbackImage =
    "https://images.unsplash.com/photo-1503387762-592deb58ef4e?w=600&auto=format&fit=crop";

  useEffect(() => {
    loadTasks();
  }, []);

  const loadTasks = async () => {
    try {
      setLoading(true);
      const data = await getTasks();
      setTasks(Array.isArray(data) ? data : []);
    } catch (error) {
      alert(error.message || "Failed to load tasks");
    } finally {
      setLoading(false);
    }
  };

  const handleApply = async (taskId) => {
    try {
      setApplyingId(taskId);
      await applyForTask(taskId);
      alert("Applied successfully ✅");
    } catch (error) {
      alert(error.message || "Apply failed");
    } finally {
      setApplyingId(null);
    }
  };

  const filteredTasks = useMemo(() => {
    let result = [...tasks];

    if (search.trim()) {
      const q = search.toLowerCase();
      result = result.filter(
        (task) =>
          task.title?.toLowerCase().includes(q) ||
          task.category?.toLowerCase().includes(q) ||
          task.town?.toLowerCase().includes(q) ||
          task.district?.toLowerCase().includes(q) ||
          task.location?.toLowerCase().includes(q)
      );
    }

    if (category) {
      result = result.filter((task) =>
        task.category?.toLowerCase().includes(category.toLowerCase())
      );
    }

    if (district) {
      result = result.filter((task) =>
        task.district?.toLowerCase().includes(district.toLowerCase())
      );
    }

    if (sort === "newest") {
      result.sort((a, b) => new Date(b.createdAt || 0) - new Date(a.createdAt || 0));
    }

    return result;
  }, [tasks, search, category, district, sort]);

  return (
    <div className="min-h-screen bg-[#f5f7f8] px-6 py-8">
      <div className="mx-auto max-w-7xl">
        <div className="mb-8 rounded-3xl bg-white p-8 shadow-lg">
          <h1 className="text-4xl font-extrabold text-gray-900">Available tasks page</h1>
          <p className="mt-2 text-gray-500">View full work details and apply for nearby jobs.</p>
        </div>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-[240px_1fr]">
          <aside className="rounded-2xl bg-white p-5 shadow-md">
            <button className="mb-4 flex w-full items-center justify-center gap-2 rounded-xl bg-green-700 px-4 py-3 font-semibold text-white">
              <Search size={18} />
              Search
            </button>

            <div className="space-y-3">
              {categories.map((item) => (
                <button
                  key={item}
                  onClick={() => setCategory(item)}
                  className={`flex w-full items-center justify-between rounded-lg px-4 py-3 text-left font-medium ${
                    category === item
                      ? "bg-green-700 text-white"
                      : "bg-gray-100 text-gray-700 hover:bg-gray-200"
                  }`}
                >
                  {item}
                  <ChevronDown size={16} />
                </button>
              ))}
            </div>

            <button
              onClick={() => {
                setSearch("");
                setCategory("");
                setDistrict("");
              }}
              className="mt-5 w-full rounded-xl bg-green-700 px-4 py-3 font-semibold text-white"
            >
              Reset All
            </button>

            <div className="mt-6 rounded-xl border border-dashed p-5 text-center">
              <h3 className="font-bold text-gray-700">Advertise Here</h3>
              <p className="mt-2 text-sm text-gray-500">Space Available for Your Advertisements</p>
              <button className="mt-4 rounded-lg bg-green-700 px-4 py-2 text-sm font-semibold text-white">
                Learn More
              </button>
            </div>
          </aside>

          <main>
            <div className="mb-6 rounded-2xl bg-white p-5 shadow-md">
              <div className="grid grid-cols-1 gap-4 md:grid-cols-[1fr_200px_160px]">
                <div className="relative">
                  <Search className="absolute left-4 top-3.5 text-gray-400" size={20} />
                  <input
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Search for jobs..."
                    className="w-full rounded-xl border px-12 py-3 outline-none focus:border-green-700"
                  />
                </div>

                <select
                  value={sort}
                  onChange={(e) => setSort(e.target.value)}
                  className="rounded-xl border px-4 py-3 outline-none focus:border-green-700"
                >
                  <option value="newest">Newest</option>
                </select>

                <div className="flex items-center justify-end gap-4">
                  <Grid3X3 size={22} />
                  <Bell size={22} />
                  <ChevronDown size={22} />
                </div>
              </div>
            </div>

            <div className="mb-5 flex items-center justify-between">
              <h2 className="text-xl font-bold text-gray-800">
                {filteredTasks.length} jobs found
              </h2>

              <select
                value={district}
                onChange={(e) => setDistrict(e.target.value)}
                className="rounded-xl border bg-white px-4 py-2 outline-none"
              >
                <option value="">All Districts</option>
                {districts.map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </select>
            </div>

            {loading ? (
              <div className="rounded-2xl bg-white p-8 text-center shadow-md">
                Loading tasks...
              </div>
            ) : filteredTasks.length === 0 ? (
              <div className="rounded-2xl bg-white p-8 text-center shadow-md">
                No tasks found
              </div>
            ) : (
              <div className="grid grid-cols-1 gap-6 md:grid-cols-2 xl:grid-cols-3">
                {filteredTasks.map((task) => (
                  <div
                    key={task.id}
                    className="overflow-hidden rounded-2xl bg-white shadow-md transition hover:-translate-y-1 hover:shadow-xl"
                  >
                    <img
                      src={categoryImages[task.category] || fallbackImage}
                      alt={task.title}
                      className="h-44 w-full object-cover"
                    />

                    <div className="p-5">
                      <h3 className="line-clamp-2 text-lg font-extrabold text-gray-900">
                        {task.title}
                      </h3>

                      <p className="mt-2 text-xl font-extrabold text-green-700">
                        Rs. {task.budget || "-"}
                      </p>

                      <div className="mt-3 space-y-2 text-sm text-gray-600">
                        <p className="flex items-center gap-2">
                          <span className="h-3 w-3 rounded-full border-2 border-red-400"></span>
                          {task.category || "Other"}
                        </p>

                        <p className="flex items-center gap-2">
                          <MapPin size={16} className="text-blue-500" />
                          {task.town || task.location || "Location not specified"}
                        </p>

                        <p className="flex items-center gap-2">
                          <Clock size={16} className="text-gray-500" />
                          {task.createdAt ? "Recently posted" : "No date"}
                        </p>
                      </div>

                      <div className="mt-4 flex items-center justify-between">
                        <span className="rounded-full bg-green-100 px-3 py-1 text-xs font-bold text-green-700">
                          {task.status || "OPEN"}
                        </span>

                        <Star size={20} className="text-gray-500" />
                      </div>

                      <button
                        onClick={() => handleApply(task.id)}
                        disabled={applyingId === task.id}
                        className="mt-5 w-full rounded-xl bg-green-700 px-4 py-3 font-bold text-white hover:bg-green-800 disabled:opacity-60"
                      >
                        {applyingId === task.id ? "Applying..." : "Apply for Work"}
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </main>
        </div>
      </div>
    </div>
  );
}