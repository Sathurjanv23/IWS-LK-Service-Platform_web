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
    urgency: "MEDIUM",
    district: "",
    town: "",
    address: "",
    contact_number: "",
  });

  const [loading, setLoading] = useState(false);

  const handleChange = (e) => {
    setFormData((prev) => ({
      ...prev,
      [e.target.name]: e.target.value,
    }));
  };

  const getErrorMessage = (error) => {
    if (!error) return "Failed to post task";
    if (typeof error === "string") return error;
    if (typeof error.message === "string") return error.message;
    return "Failed to post task";
  };

  const handleSubmit = async (e) => {
    e.preventDefault();

    const town = String(formData.town || "").trim();
    const district = String(formData.district || "").trim();
    const budget = String(formData.budget || "").trim();

    const payload = {
      title: String(formData.title || "").trim(),
      description: String(formData.description || "").trim(),
      category: String(formData.category || "").trim(),
      budget,
      location: `${town}, ${district}`,
      urgency: String(formData.urgency || "MEDIUM").trim().toUpperCase(),
      district,
      town,
      address: String(formData.address || "").trim(),
      contact_number: String(formData.contact_number || "").trim(),
      status: "Open",
    };

    console.log("FINAL TASK PAYLOAD:", payload);

    if (
      !payload.title ||
      !payload.description ||
      !payload.category ||
      !payload.budget ||
      !payload.location ||
      !payload.urgency ||
      !payload.district ||
      !payload.town ||
      !payload.address ||
      !payload.contact_number
    ) {
      alert("Please fill all fields");
      return;
    }

    if (Number(payload.budget) <= 0) {
      alert("Please enter a valid budget");
      return;
    }

    try {
      setLoading(true);

      const res = await createTask(payload);

      alert(res?.message || "Task created successfully 🎉");

      setFormData({
        title: "",
        description: "",
        category: "",
        budget: "",
        urgency: "MEDIUM",
        district: "",
        town: "",
        address: "",
        contact_number: "",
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
    <div className="mx-auto max-w-4xl p-6">
      <div className="mb-6 rounded-2xl bg-white p-6 shadow">
        <h1 className="text-3xl font-bold">Post New Work</h1>
        <p className="mt-2 text-gray-500">
          Add full work details so nearby workers can view and apply.
        </p>
      </div>

      <form
        onSubmit={handleSubmit}
        className="space-y-4 rounded-2xl bg-white p-6 shadow"
      >
        <input
          name="title"
          type="text"
          placeholder="Work Title"
          value={formData.title}
          onChange={handleChange}
          className="w-full rounded-xl border p-3"
        />

        <textarea
          name="description"
          placeholder="Work Description"
          value={formData.description}
          onChange={handleChange}
          className="w-full rounded-xl border p-3"
          rows={5}
        />

        <select
          name="category"
          value={formData.category}
          onChange={handleChange}
          className="w-full rounded-xl border p-3"
        >
          <option value="">Select Category</option>
          <option value="Plumbing">Plumbing</option>
          <option value="Electrical">Electrical</option>
          <option value="Cleaning">Cleaning</option>
          <option value="House Painting">House Painting</option>
          <option value="Carpentry">Carpentry</option>
          <option value="Gardening">Gardening</option>
          <option value="Other">Other</option>
        </select>

        <input
          name="budget"
          type="number"
          placeholder="Budget"
          value={formData.budget}
          onChange={handleChange}
          className="w-full rounded-xl border p-3"
          min="1"
        />

        <select
          name="urgency"
          value={formData.urgency}
          onChange={handleChange}
          className="w-full rounded-xl border p-3"
        >
          <option value="LOW">Low</option>
          <option value="MEDIUM">Medium</option>
          <option value="HIGH">High</option>
          <option value="URGENT">Urgent</option>
        </select>

        <input
          name="town"
          type="text"
          placeholder="Town"
          value={formData.town}
          onChange={handleChange}
          className="w-full rounded-xl border p-3"
        />

        <input
          name="district"
          type="text"
          placeholder="District"
          value={formData.district}
          onChange={handleChange}
          className="w-full rounded-xl border p-3"
        />

        <textarea
          name="address"
          placeholder="Full Address"
          value={formData.address}
          onChange={handleChange}
          className="w-full rounded-xl border p-3"
          rows={3}
        />

        <input
          name="contact_number"
          type="text"
          placeholder="Contact Number"
          value={formData.contact_number}
          onChange={handleChange}
          className="w-full rounded-xl border p-3"
        />

        <button
          type="submit"
          disabled={loading}
          className="w-full rounded-xl bg-[#1F7895] py-3 font-semibold text-white disabled:cursor-not-allowed disabled:opacity-70"
        >
          {loading ? "Posting..." : "Post Work"}
        </button>
      </form>
    </div>
  );
}