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
    <div style={styles.page}>
      <div style={styles.wrapper}>
        <div style={styles.leftPanel}>
          <h1 style={styles.heading}>Post a New Task</h1>
          <p style={styles.subText}>
            Describe the work clearly so skilled workers can find and apply for your task quickly.
          </p>

          <div style={styles.tipBox}>
            <h3 style={styles.tipTitle}>Tips for a better task post</h3>
            <ul style={styles.tipList}>
              <li>Add a clear task title</li>
              <li>Explain the work in simple detail</li>
              <li>Set budget and urgency properly</li>
              <li>Choose correct location and category</li>
            </ul>
          </div>
        </div>

        <div style={styles.formCard}>
          <form onSubmit={handleSubmit} style={styles.form}>
            <div style={styles.group}>
              <label style={styles.label}>Task Title</label>
              <input
                type="text"
                name="title"
                placeholder="e.g. Install a new water tank"
                value={formData.title}
                onChange={handleChange}
                style={styles.input}
                required
              />
            </div>

            <div style={styles.group}>
              <label style={styles.label}>Description</label>
              <textarea
                name="description"
                placeholder="Explain what work you need, size, condition, materials, etc."
                value={formData.description}
                onChange={handleChange}
                style={styles.textarea}
                rows="5"
                required
              />
            </div>

            <div style={styles.row}>
              <div style={styles.group}>
                <label style={styles.label}>Category</label>
                <select
                  name="category"
                  value={formData.category}
                  onChange={handleChange}
                  style={styles.input}
                  required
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

              <div style={styles.group}>
                <label style={styles.label}>Budget (Rs.)</label>
                <input
                  type="number"
                  name="budget"
                  placeholder="e.g. 8000"
                  value={formData.budget}
                  onChange={handleChange}
                  style={styles.input}
                  required
                />
              </div>
            </div>

            <div style={styles.row}>
              <div style={styles.group}>
                <label style={styles.label}>Urgency</label>
                <select
                  name="urgency"
                  value={formData.urgency}
                  onChange={handleChange}
                  style={styles.input}
                  required
                >
                  <option value="">Select Urgency</option>
                  <option value="Low">Low</option>
                  <option value="Medium">Medium</option>
                  <option value="High">High</option>
                </select>
              </div>

              <div style={styles.group}>
                <label style={styles.label}>District</label>
                <select
                  name="district"
                  value={formData.district}
                  onChange={handleChange}
                  style={styles.input}
                  required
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

            <div style={styles.row}>
              <div style={styles.group}>
                <label style={styles.label}>Town / City</label>
                <input
                  type="text"
                  name="town"
                  placeholder="e.g. Panadura"
                  value={formData.town}
                  onChange={handleChange}
                  style={styles.input}
                  required
                />
              </div>

              <div style={styles.group}>
                <label style={styles.label}>Contact Number</label>
                <input
                  type="text"
                  name="contact_number"
                  placeholder="e.g. 0712345678"
                  value={formData.contact_number}
                  onChange={handleChange}
                  style={styles.input}
                  required
                />
              </div>
            </div>

            <button type="submit" style={styles.submitBtn}>
              {loading ? "Posting..." : "Post Task"}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}

const styles = {
  page: {
    minHeight: "calc(100vh - 72px)",
    background: "linear-gradient(135deg, #eef8fc 0%, #f8fafc 100%)",
    padding: "32px",
  },
  wrapper: {
    display: "grid",
    gridTemplateColumns: "360px 1fr",
    gap: "24px",
    alignItems: "start",
  },
  leftPanel: {
    backgroundColor: "#ffffff",
    borderRadius: "20px",
    padding: "28px",
    boxShadow: "0 10px 30px rgba(0,0,0,0.06)",
    position: "sticky",
    top: "90px",
  },
  heading: {
    margin: 0,
    fontSize: "34px",
    lineHeight: 1.2,
    color: "#0f172a",
    fontWeight: "800",
  },
  subText: {
    marginTop: "12px",
    color: "#64748b",
    fontSize: "15px",
    lineHeight: 1.7,
  },
  tipBox: {
    marginTop: "28px",
    backgroundColor: "#f8fafc",
    border: "1px solid #dbeafe",
    borderRadius: "16px",
    padding: "18px",
  },
  tipTitle: {
    margin: "0 0 12px 0",
    color: "#1F6E8C",
    fontSize: "18px",
  },
  tipList: {
    margin: 0,
    paddingLeft: "18px",
    color: "#475569",
    lineHeight: 1.9,
    fontSize: "14px",
  },
  formCard: {
    backgroundColor: "#ffffff",
    borderRadius: "20px",
    padding: "28px",
    boxShadow: "0 10px 30px rgba(0,0,0,0.06)",
  },
  form: {
    display: "flex",
    flexDirection: "column",
    gap: "18px",
  },
  row: {
    display: "grid",
    gridTemplateColumns: "1fr 1fr",
    gap: "16px",
  },
  group: {
    display: "flex",
    flexDirection: "column",
    gap: "8px",
  },
  label: {
    fontSize: "14px",
    fontWeight: "700",
    color: "#334155",
  },
  input: {
    padding: "14px 14px",
    borderRadius: "12px",
    border: "1px solid #cbd5e1",
    fontSize: "15px",
    outline: "none",
    backgroundColor: "#fff",
  },
  textarea: {
    padding: "14px 14px",
    borderRadius: "12px",
    border: "1px solid #cbd5e1",
    fontSize: "15px",
    outline: "none",
    backgroundColor: "#fff",
    resize: "vertical",
    minHeight: "120px",
  },
  submitBtn: {
    marginTop: "8px",
    padding: "15px",
    borderRadius: "12px",
    border: "none",
    background: "linear-gradient(135deg, #2E8A99 0%, #1F6E8C 100%)",
    color: "#fff",
    fontWeight: "800",
    fontSize: "16px",
    cursor: "pointer",
  },
};