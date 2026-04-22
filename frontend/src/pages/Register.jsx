import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { registerUser } from "../services/api";

export default function Register() {
  const navigate = useNavigate();

  const [formData, setFormData] = useState({
    first_name: "",
    last_name: "",
    email: "",
    phone: "",
    role: "",
    district: "",
    town: "",
    password: "",
    confirmPassword: "",
  });

  const [loading, setLoading] = useState(false);

  const handleChange = (e) => {
    setFormData((prev) => ({
      ...prev,
      [e.target.name]: e.target.value,
    }));
  };

  const handleRegister = async (e) => {
    e.preventDefault();

    if (formData.password !== formData.confirmPassword) {
      alert("Passwords do not match");
      return;
    }

    try {
      setLoading(true);

      const payload = {
        first_name: formData.first_name,
        last_name: formData.last_name,
        email: formData.email,
        phone: formData.phone,
        role: formData.role,
        district: formData.district,
        town: formData.town,
        password: formData.password,
      };

      const res = await registerUser(payload);
      alert(res.message || "Registered successfully");
      navigate("/login");
    } catch (error) {
      alert(error.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={styles.page}>
      <div style={styles.leftSection}>
        <div style={styles.card}>
          <div style={styles.logoWrap}>
            <div style={styles.logoCircle}>IWS</div>
            <h1 style={styles.logoText}>Create Account</h1>
            <p style={styles.subText}>Join IWS.LK as a client or skilled worker</p>
          </div>

          <form style={styles.form} onSubmit={handleRegister}>
            <div style={styles.doubleRow}>
              <input
                type="text"
                name="first_name"
                placeholder="First Name"
                style={styles.input}
                value={formData.first_name}
                onChange={handleChange}
                required
              />
              <input
                type="text"
                name="last_name"
                placeholder="Last Name"
                style={styles.input}
                value={formData.last_name}
                onChange={handleChange}
                required
              />
            </div>

            <input
              type="email"
              name="email"
              placeholder="Email Address"
              style={styles.input}
              value={formData.email}
              onChange={handleChange}
              required
            />

            <input
              type="text"
              name="phone"
              placeholder="Phone Number"
              style={styles.input}
              value={formData.phone}
              onChange={handleChange}
              required
            />

            <div style={styles.doubleRow}>
              <select
                name="role"
                style={styles.input}
                value={formData.role}
                onChange={handleChange}
                required
              >
                <option value="">Select Role</option>
                <option value="CLIENT">Client</option>
                <option value="WORKER">Worker</option>
              </select>

              <select
                name="district"
                style={styles.input}
                value={formData.district}
                onChange={handleChange}
                required
              >
                <option value="">Select District</option>
                <option value="Colombo">Colombo</option>
                <option value="Gampaha">Gampaha</option>
                <option value="Kalutara">Kalutara</option>
                <option value="Kandy">Kandy</option>
                <option value="Jaffna">Jaffna</option>
              </select>
            </div>

            <input
              type="text"
              name="town"
              placeholder="Town / City"
              style={styles.input}
              value={formData.town}
              onChange={handleChange}
              required
            />

            <input
              type="password"
              name="password"
              placeholder="Password"
              style={styles.input}
              value={formData.password}
              onChange={handleChange}
              required
            />

            <input
              type="password"
              name="confirmPassword"
              placeholder="Confirm Password"
              style={styles.input}
              value={formData.confirmPassword}
              onChange={handleChange}
              required
            />

            <button type="submit" style={styles.registerBtn}>
              {loading ? "Creating..." : "Create Account"}
            </button>

            <p style={styles.loginText}>
              Already have an account?{" "}
              <Link to="/login" style={styles.loginLink}>
                Login
              </Link>
            </p>
          </form>
        </div>
      </div>

      <div style={styles.rightSection}>
        <div style={styles.overlay}>
          <div style={styles.heroContent}>
            <h2 style={styles.heroTitle}>Start Your Journey with IWS.LK</h2>
            <p style={styles.heroText}>
              Whether you are looking for trusted workers or searching for new jobs,
              create your account and get started today.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}

const styles = {
  page: {
    minHeight: "calc(100vh - 72px)",
    display: "grid",
    gridTemplateColumns: "1fr 1fr",
    backgroundColor: "#f8fafc",
  },
  leftSection: {
    background: "linear-gradient(135deg, #dff3fb 0%, #f8fbfd 100%)",
    display: "flex",
    justifyContent: "center",
    alignItems: "center",
    padding: "40px",
  },
  card: {
    width: "100%",
    maxWidth: "520px",
    backgroundColor: "#ffffff",
    borderRadius: "20px",
    padding: "32px 28px",
    boxShadow: "0 12px 30px rgba(0,0,0,0.08)",
  },
  logoWrap: {
    textAlign: "center",
    marginBottom: "24px",
  },
  logoCircle: {
    width: "72px",
    height: "72px",
    borderRadius: "50%",
    background: "linear-gradient(135deg, #1F6E8C 0%, #2E8A99 100%)",
    color: "#fff",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    margin: "0 auto 14px auto",
    fontWeight: "bold",
    fontSize: "24px",
  },
  logoText: {
    margin: 0,
    fontSize: "32px",
    color: "#1F6E8C",
    fontWeight: "800",
  },
  subText: {
    marginTop: "8px",
    color: "#64748b",
    fontSize: "14px",
  },
  form: {
    display: "flex",
    flexDirection: "column",
    gap: "14px",
  },
  doubleRow: {
    display: "grid",
    gridTemplateColumns: "1fr 1fr",
    gap: "12px",
  },
  input: {
    padding: "14px 14px",
    borderRadius: "10px",
    border: "1px solid #cbd5e1",
    fontSize: "15px",
    outline: "none",
    width: "100%",
    boxSizing: "border-box",
    backgroundColor: "#fff",
  },
  registerBtn: {
    padding: "14px",
    borderRadius: "10px",
    border: "none",
    background: "linear-gradient(135deg, #2E8A99 0%, #1F6E8C 100%)",
    color: "#fff",
    fontSize: "15px",
    fontWeight: "700",
    cursor: "pointer",
    marginTop: "4px",
  },
  loginText: {
    textAlign: "center",
    color: "#475569",
    fontSize: "14px",
    marginTop: "6px",
  },
  loginLink: {
    color: "#1F6E8C",
    textDecoration: "none",
    fontWeight: "700",
  },
  rightSection: {
    position: "relative",
    backgroundImage:
      "url('https://images.unsplash.com/photo-1517048676732-d65bc937f952?auto=format&fit=crop&w=1200&q=80')",
    backgroundSize: "cover",
    backgroundPosition: "center",
    minHeight: "calc(100vh - 72px)",
  },
  overlay: {
    position: "absolute",
    inset: 0,
    background: "linear-gradient(180deg, rgba(15,23,42,0.18), rgba(15,23,42,0.45))",
    display: "flex",
    alignItems: "flex-end",
    padding: "50px",
  },
  heroContent: {
    maxWidth: "520px",
    color: "#fff",
  },
  heroTitle: {
    fontSize: "40px",
    lineHeight: 1.15,
    marginBottom: "14px",
    fontWeight: "800",
  },
  heroText: {
    fontSize: "17px",
    lineHeight: 1.6,
    color: "rgba(255,255,255,0.92)",
  },
};