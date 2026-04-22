import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { loginUser } from "../services/api";

export default function Login() {
  const navigate = useNavigate();

  const [formData, setFormData] = useState({
    email: "",
    password: "",
  });

  const [loading, setLoading] = useState(false);

  const handleChange = (e) => {
    setFormData((prev) => ({
      ...prev,
      [e.target.name]: e.target.value,
    }));
  };

  const handleLogin = async (e) => {
    e.preventDefault();

    try {
      setLoading(true);

      const res = await loginUser(formData);

      localStorage.setItem("token", res.token);
      localStorage.setItem("user", JSON.stringify(res.user));

      alert(res.message || "Login successful");
      navigate("/tasks");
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
            <h1 style={styles.logoText}>IWS.LK</h1>
            <p style={styles.subText}>Find trusted workers and tasks easily</p>
          </div>

          <form style={styles.form} onSubmit={handleLogin}>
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
              type="password"
              name="password"
              placeholder="Password"
              style={styles.input}
              value={formData.password}
              onChange={handleChange}
              required
            />

            <div style={styles.row}>
              <span style={styles.remember}>Remember me</span>
              <Link to="#" style={styles.forgot}>
                Forgot Password?
              </Link>
            </div>

            <button type="submit" style={styles.loginBtn}>
              {loading ? "Logging in..." : "Log In"}
            </button>

            <div style={styles.divider}>
              <span style={styles.dividerLine}></span>
              <span style={styles.dividerText}>or</span>
              <span style={styles.dividerLine}></span>
            </div>

            <button type="button" style={styles.googleBtn}>Sign in with Google</button>
            <button type="button" style={styles.magicBtn}>Sign in with Magic Link</button>

            <p style={styles.registerText}>
              Don&apos;t have an account?{" "}
              <Link to="/register" style={styles.registerLink}>
                Register
              </Link>
            </p>
          </form>
        </div>

        <div style={styles.languageWrap}>
          <select style={styles.select}>
            <option>English</option>
            <option>Tamil</option>
            <option>Sinhala</option>
          </select>
        </div>
      </div>

      <div style={styles.rightSection}>
        <div style={styles.overlay}>
          <div style={styles.heroContent}>
            <h2 style={styles.heroTitle}>Connect Skilled Workers with Real Opportunities</h2>
            <p style={styles.heroText}>
              A smarter platform for plumbing, electrical, painting, cleaning, and many more
              service jobs across Sri Lanka.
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
    flexDirection: "column",
    justifyContent: "space-between",
    padding: "40px 50px",
  },
  card: {
    maxWidth: "420px",
    backgroundColor: "#ffffff",
    borderRadius: "20px",
    padding: "36px 30px",
    boxShadow: "0 12px 30px rgba(0,0,0,0.08)",
    marginTop: "20px",
  },
  logoWrap: {
    textAlign: "center",
    marginBottom: "28px",
  },
  logoCircle: {
    width: "74px",
    height: "74px",
    borderRadius: "50%",
    background: "linear-gradient(135deg, #1F6E8C 0%, #2E8A99 100%)",
    color: "#fff",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    margin: "0 auto 14px auto",
    fontWeight: "bold",
    fontSize: "24px",
    letterSpacing: "1px",
  },
  logoText: {
    margin: 0,
    fontSize: "34px",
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
  input: {
    padding: "14px 14px",
    borderRadius: "10px",
    border: "1px solid #cbd5e1",
    fontSize: "15px",
    outline: "none",
  },
  row: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    fontSize: "13px",
  },
  remember: {
    color: "#475569",
  },
  forgot: {
    color: "#1F6E8C",
    textDecoration: "none",
    fontWeight: "600",
  },
  loginBtn: {
    padding: "14px",
    borderRadius: "10px",
    border: "none",
    background: "linear-gradient(135deg, #2E8A99 0%, #1F6E8C 100%)",
    color: "#fff",
    fontSize: "15px",
    fontWeight: "700",
    cursor: "pointer",
  },
  divider: {
    display: "flex",
    alignItems: "center",
    gap: "10px",
    margin: "4px 0",
  },
  dividerLine: {
    flex: 1,
    height: "1px",
    backgroundColor: "#e2e8f0",
  },
  dividerText: {
    color: "#94a3b8",
    fontSize: "13px",
  },
  googleBtn: {
    padding: "13px",
    borderRadius: "10px",
    border: "1px solid #d1d5db",
    backgroundColor: "#fff",
    fontSize: "14px",
    fontWeight: "600",
    cursor: "pointer",
  },
  magicBtn: {
    padding: "13px",
    borderRadius: "10px",
    border: "none",
    backgroundColor: "#0f172a",
    color: "#fff",
    fontSize: "14px",
    fontWeight: "600",
    cursor: "pointer",
  },
  registerText: {
    textAlign: "center",
    color: "#475569",
    fontSize: "14px",
    marginTop: "8px",
  },
  registerLink: {
    color: "#1F6E8C",
    textDecoration: "none",
    fontWeight: "700",
  },
  languageWrap: {
    marginTop: "20px",
  },
  select: {
    padding: "10px 14px",
    borderRadius: "10px",
    border: "1px solid #cbd5e1",
    backgroundColor: "#fff",
    fontSize: "14px",
  },
  rightSection: {
    position: "relative",
    backgroundImage:
      "url('https://images.unsplash.com/photo-1581092918056-0c4c3acd3789?auto=format&fit=crop&w=1200&q=80')",
    backgroundSize: "cover",
    backgroundPosition: "center",
    minHeight: "calc(100vh - 72px)",
  },
  overlay: {
    position: "absolute",
    inset: 0,
    background: "linear-gradient(180deg, rgba(15,23,42,0.20), rgba(15,23,42,0.45))",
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