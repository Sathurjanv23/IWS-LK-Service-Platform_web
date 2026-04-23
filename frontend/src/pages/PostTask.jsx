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
    district: "",
    town: "",
  });

  const [loading, setLoading] = useState(false);

  const handleChange = (e) => {
    const { name, value } = e.target;

    setFormData((prev) => ({
      ...prev,
      [name]: value,
    }));
  };

  const getErrorMessage = (error) => {
    if (!error) return "Failed to post task";

    if (typeof error === "string") return error;
    if (typeof error.message === "string") return error.message;
    if (typeof error.detail === "string") return error.detail;

    try {
      return JSON.stringify(error);
    } catch {
      return "Failed to post task";
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();

    const title = String(formData.title || "").trim();
    const description = String(formData.description || "").trim();
    const category = String(formData.category || "").trim();
    const budget = String(formData.budget || "").trim();
    const town = String(formData.town || "").trim();
    const district = String(formData.district || "").trim();

    if (!title || !description || !category || !budget || !town || !district) {
      alert("Please fill all fields");
      return;
    }

    if (Number(budget) <= 0) {
      alert("Please enter a valid budget");
      return;
    }

    try {
      setLoading(true);

      const payload = {
        title: String(title),
        description: String(description),
        category: String(category),
        budget: String(budget),
        location: String(`${town}, ${district}`),
        status: "Open",
      };

      console.log("Create Task Payload:", payload);

      const res = await createTask(payload);

      alert(
        typeof res?.message === "string"
          ? res.message
          : "Task created successfully 🎉"
      );

      setFormData({
        title: "",
        description: "",
        category: "",
        budget: "",
        district: "",
        town: "",
      });

      navigate("/client-dashboard");
    } catch (error) {
      console.error("Create task error:", error);
      alert(getErrorMessage(error));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl p-6">
      <h1 className="mb-4 text-2xl font-bold">Post Task</h1>

      <form onSubmit={handleSubmit} className="space-y-4">
        <input
          name="title"
          type="text"
          placeholder="Task Title"
          value={formData.title}
          onChange={handleChange}
          className="w-full rounded border p-3"
          required
        />

        <textarea
          name="description"
          placeholder="Task Description"
          value={formData.description}
          onChange={handleChange}
          className="w-full rounded border p-3"
          rows={5}
          required
        />

        <select
          name="category"
          value={formData.category}
          onChange={handleChange}
          className="w-full rounded border p-3"
          required
        >
          <option value="">Select Category</option>
          <option value="Plumbing">Plumbing</option>
          <option value="Electrical">Electrical</option>
          <option value="Cleaning">Cleaning</option>
          <option value="House Painting">House Painting</option>
        </select>

        <input
          name="budget"
          type="number"
          placeholder="Budget"
          value={formData.budget}
          onChange={handleChange}
          className="w-full rounded border p-3"
          min="1"
          required
        />

        <input
          name="town"
          type="text"
          placeholder="Town"
          value={formData.town}
          onChange={handleChange}
          className="w-full rounded border p-3"
          required
        />

        <input
          name="district"
          type="text"
          placeholder="District"
          value={formData.district}
          onChange={handleChange}
          className="w-full rounded border p-3"
          required
        />

        <button
          type="submit"
          disabled={loading}
          className="w-full rounded bg-blue-600 py-3 text-white disabled:cursor-not-allowed disabled:opacity-70"
        >
          {loading ? "Posting..." : "Post Task"}
        </button>
      </form>
    </div>
  );
}