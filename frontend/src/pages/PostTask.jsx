import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { createTask } from "../services/api";

export default function PostTask() {
  const navigate = useNavigate();

  const [formData, setFormData] = useState({
    title: "",
    description: "",
    category: "",
    budget: "",
    urgency: "",
    district: "",
    town: "",
    contact_number: "",
  });

  const [loading, setLoading] = useState(false);

  const handleChange = (e) => {
    setFormData((prev) => ({
      ...prev,
      [e.target.name]: e.target.value,
    }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();

    try {
      setLoading(true);

      const payload = {
        ...formData,
        budget: Number(formData.budget),
      };

      const res = await createTask(payload);
      alert(res.message || "Task created successfully");
      navigate("/tasks");
    } catch (error) {
      alert(error.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-[calc(100vh-72px)] bg-gradient-to-br from-sky-50 to-slate-50 p-4 md:p-8">
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[360px_1fr]">
        {/* Left panel */}
        <div className="rounded-3xl bg-white p-7 shadow-lg lg:sticky lg:top-24 lg:h-fit">
          <h1 className="text-3xl font-extrabold text-slate-900">
            Post a New Task
          </h1>
          <p className="mt-3 text-sm leading-7 text-slate-500">
            Describe the work clearly so skilled workers can quickly understand
            your requirement and apply for the task.
          </p>

          <div className="mt-7 rounded-2xl border border-sky-100 bg-slate-50 p-5">
            <h3 className="mb-3 text-lg font-bold text-[#1F6E8C]">
              Tips for a better task post
            </h3>
            <ul className="list-disc space-y-2 pl-5 text-sm leading-7 text-slate-600">
              <li>Add a clear and simple task title</li>
              <li>Explain the work in detail</li>
              <li>Set budget and urgency correctly</li>
              <li>Choose the correct category and location</li>
            </ul>
          </div>
        </div>

        {/* Form */}
        <div className="rounded-3xl bg-white p-6 shadow-lg md:p-8">
          <form onSubmit={handleSubmit} className="space-y-5">
            <div>
              <label className="mb-2 block text-sm font-bold text-slate-700">
                Task Title
              </label>
              <input
                type="text"
                name="title"
                placeholder="e.g. Install a new water tank"
                value={formData.title}
                onChange={handleChange}
                required
                className="w-full rounded-xl border border-slate-300 px-4 py-3 text-sm outline-none focus:border-sky-600"
              />
            </div>

            <div>
              <label className="mb-2 block text-sm font-bold text-slate-700">
                Description
              </label>
              <textarea
                name="description"
                placeholder="Explain the work, condition, required materials, size, and more..."
                value={formData.description}
                onChange={handleChange}
                required
                rows="5"
                className="w-full rounded-xl border border-slate-300 px-4 py-3 text-sm outline-none focus:border-sky-600"
              />
            </div>

            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div>
                <label className="mb-2 block text-sm font-bold text-slate-700">
                  Category
                </label>
                <select
                  name="category"
                  value={formData.category}
                  onChange={handleChange}
                  required
                  className="w-full rounded-xl border border-slate-300 px-4 py-3 text-sm"
                >
                  <option value="">Select Category</option>
                  <option value="Plumbing">Plumbing</option>
                  <option value="Electrical">Electrical</option>
                  <option value="Masonry">Masonry</option>
                  <option value="House Painting">House Painting</option>
                  <option value="Cleaning">Cleaning</option>
                  <option value="Carpentry">Carpentry</option>
                  <option value="Other">Other</option>
                </select>
              </div>

              <div>
                <label className="mb-2 block text-sm font-bold text-slate-700">
                  Budget (Rs.)
                </label>
                <input
                  type="number"
                  name="budget"
                  placeholder="e.g. 8000"
                  value={formData.budget}
                  onChange={handleChange}
                  required
                  className="w-full rounded-xl border border-slate-300 px-4 py-3 text-sm outline-none focus:border-sky-600"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div>
                <label className="mb-2 block text-sm font-bold text-slate-700">
                  Urgency
                </label>
                <select
                  name="urgency"
                  value={formData.urgency}
                  onChange={handleChange}
                  required
                  className="w-full rounded-xl border border-slate-300 px-4 py-3 text-sm"
                >
                  <option value="">Select Urgency</option>
                  <option value="Low">Low</option>
                  <option value="Medium">Medium</option>
                  <option value="High">High</option>
                </select>
              </div>

              <div>
                <label className="mb-2 block text-sm font-bold text-slate-700">
                  District
                </label>
                <select
                  name="district"
                  value={formData.district}
                  onChange={handleChange}
                  required
                  className="w-full rounded-xl border border-slate-300 px-4 py-3 text-sm"
                >
                  <option value="">Select District</option>
                  <option value="Colombo">Colombo</option>
                  <option value="Gampaha">Gampaha</option>
                  <option value="Kalutara">Kalutara</option>
                  <option value="Kandy">Kandy</option>
                  <option value="Jaffna">Jaffna</option>
                  <option value="Kegalle">Kegalle</option>
                </select>
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div>
                <label className="mb-2 block text-sm font-bold text-slate-700">
                  Town / City
                </label>
                <input
                  type="text"
                  name="town"
                  placeholder="e.g. Panadura"
                  value={formData.town}
                  onChange={handleChange}
                  required
                  className="w-full rounded-xl border border-slate-300 px-4 py-3 text-sm outline-none focus:border-sky-600"
                />
              </div>

              <div>
                <label className="mb-2 block text-sm font-bold text-slate-700">
                  Contact Number
                </label>
                <input
                  type="text"
                  name="contact_number"
                  placeholder="e.g. 0712345678"
                  value={formData.contact_number}
                  onChange={handleChange}
                  required
                  className="w-full rounded-xl border border-slate-300 px-4 py-3 text-sm outline-none focus:border-sky-600"
                />
              </div>
            </div>

            <button
              type="submit"
              className="w-full rounded-xl bg-gradient-to-r from-[#2E8A99] to-[#1F6E8C] py-3 text-base font-extrabold text-white transition hover:opacity-95"
            >
              {loading ? "Posting..." : "Post Task"}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}