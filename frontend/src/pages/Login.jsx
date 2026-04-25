import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  loginUser,
  sendMagicLink,
  verifyMagicLink,
  getCurrentUser,
} from "../services/api";
import { useLanguage } from "../context/LanguageContext";

export default function Login() {
  const navigate = useNavigate();
  const { t, language, setLanguage } = useLanguage();

  const [formData, setFormData] = useState({
    email: "",
    password: "",
  });

  const [loading, setLoading] = useState(false);
  const [magicLoading, setMagicLoading] = useState(false);

  const validateEmail = (email) => {
    return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim().toLowerCase());
  };

  const clearAuthStorage = () => {
    localStorage.removeItem("token");
    localStorage.removeItem("user");
  };

  const saveAuth = (tokenValue, user) => {
    localStorage.setItem("token", tokenValue);
    localStorage.setItem("user", JSON.stringify(user));
  };

  const redirectByRole = (user) => {
    if (!user || !user.role) {
      navigate("/tasks");
      return;
    }

    const role = String(user.role).trim().toUpperCase();

    if (role === "ADMIN") return navigate("/admin-dashboard");
    if (role === "CLIENT") return navigate("/client-dashboard");
    if (role === "WORKER") return navigate("/worker-dashboard");

    navigate("/tasks");
  };

  const goToOtpPage = (email) => {
    navigate(`/verify-otp?email=${encodeURIComponent(email)}`);
  };

  useEffect(() => {
    const tokenFromUrl = new URLSearchParams(window.location.search).get("token");

    async function bootstrapLogin() {
      const token = localStorage.getItem("token");
      const storedUser = JSON.parse(localStorage.getItem("user") || "null");

      if (tokenFromUrl) {
        try {
          setMagicLoading(true);
          clearAuthStorage();

          const res = await verifyMagicLink(tokenFromUrl);
          const tokenValue = res.token || res.access_token;

          if (!tokenValue) {
            throw new Error("Token not received from magic login");
          }

          localStorage.setItem("token", tokenValue);

          const currentUser = await getCurrentUser();
          saveAuth(tokenValue, currentUser);

          alert(res.message || t("magicLoginSuccess"));

          window.history.replaceState({}, document.title, "/login");
          redirectByRole(currentUser);
          return;
        } catch (error) {
          console.error("Magic login error:", error);
          clearAuthStorage();

          const errorMessage = error.message || t("failedVerifyMagicLink");
          alert(errorMessage);

          if (errorMessage.toLowerCase().includes("verify your email")) {
            const email = formData.email.trim().toLowerCase();
            if (email) goToOtpPage(email);
          }

          return;
        } finally {
          setMagicLoading(false);
        }
      }

      if (token) {
        try {
          const currentUser = await getCurrentUser();
          saveAuth(token, currentUser);
          redirectByRole(currentUser);
          return;
        } catch (error) {
          console.error("Stored token invalid:", error);
          clearAuthStorage();
        }
      }

      if (!token && storedUser) {
        clearAuthStorage();
      }
    }

    bootstrapLogin();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [navigate, t]);

  const handleChange = (e) => {
    setFormData((prev) => ({
      ...prev,
      [e.target.name]: e.target.value,
    }));
  };

  const handleLogin = async (e) => {
    e.preventDefault();

    const email = formData.email.trim().toLowerCase();

    if (!email) {
      alert("Email is required");
      return;
    }

    if (!validateEmail(email)) {
      alert("Please enter a valid email address");
      return;
    }

    if (!formData.password.trim()) {
      alert("Password is required");
      return;
    }

    try {
      setLoading(true);
      clearAuthStorage();

      const payload = {
        email,
        password: formData.password,
      };

      const res = await loginUser(payload);
      const tokenValue = res.token || res.access_token;

      if (!tokenValue) {
        throw new Error("Login token not received");
      }

      localStorage.setItem("token", tokenValue);

      const currentUser = await getCurrentUser();
      saveAuth(tokenValue, currentUser);

      alert(res.message || t("loginSuccess"));
      redirectByRole(currentUser);
    } catch (error) {
      console.error("Login error:", error);
      clearAuthStorage();

      const errorMessage = error.message || t("failedLogin");
      alert(errorMessage);

      if (errorMessage.toLowerCase().includes("verify your email")) {
        goToOtpPage(email);
      }
    } finally {
      setLoading(false);
    }
  };

  const handleMagicLink = async () => {
    try {
      const email = formData.email.trim().toLowerCase();

      if (!email) {
        alert(t("enterEmailFirst"));
        return;
      }

      if (!validateEmail(email)) {
        alert("Please enter a valid email address");
        return;
      }

      setMagicLoading(true);

      const res = await sendMagicLink(email);
      alert(res.message || t("magicLinkSent"));
    } catch (error) {
      console.error("Magic link error:", error);

      const errorMessage = error.message || t("failedMagicLink");
      alert(errorMessage);

      if (errorMessage.toLowerCase().includes("verify your email")) {
        const email = formData.email.trim().toLowerCase();
        if (email) goToOtpPage(email);
      }
    } finally {
      setMagicLoading(false);
    }
  };

  const handleGoogleLogin = () => {
    alert(t("googleNotConnected"));
  };

  return (
    <div className="grid min-h-[calc(100vh-72px)] grid-cols-1 bg-slate-50 md:grid-cols-2">
      <div className="flex flex-col justify-between bg-gradient-to-br from-sky-100 to-slate-50 px-6 py-10 md:px-12">
        <div className="mx-auto mt-4 w-full max-w-md rounded-3xl bg-white p-8 shadow-xl">
          <div className="mb-7 text-center">
            <div className="mx-auto mb-4 flex h-[74px] w-[74px] items-center justify-center rounded-full bg-gradient-to-br from-[#1F6E8C] to-[#2E8A99] text-2xl font-bold text-white">
              IWS
            </div>

            <h1 className="text-4xl font-extrabold text-[#1F6E8C]">
              IWS.LK
            </h1>

            <p className="mt-2 text-sm text-slate-500">
              {t("platformTagline")}
            </p>
          </div>

          <form onSubmit={handleLogin} className="flex flex-col gap-4">
            <input
              type="email"
              name="email"
              placeholder={t("email")}
              value={formData.email}
              onChange={handleChange}
              required
              className="rounded-xl border px-4 py-3 text-sm outline-none focus:border-[#1F6E8C]"
            />

            <input
              type="password"
              name="password"
              placeholder={t("password")}
              value={formData.password}
              onChange={handleChange}
              required
              className="rounded-xl border px-4 py-3 text-sm outline-none focus:border-[#1F6E8C]"
            />

            <div className="flex justify-between">
              <button
                type="button"
                onClick={() => {
                  const email = formData.email.trim().toLowerCase();
                  if (email && validateEmail(email)) {
                    goToOtpPage(email);
                  } else {
                    navigate("/verify-otp");
                  }
                }}
                className="text-sm font-medium text-[#1F6E8C] hover:underline"
              >
                Verify Email
              </button>

              <button
                type="button"
                onClick={() => navigate("/forgot-password")}
                 className="text-sm font-medium text-[#1F6E8C] hover:underline"
              >
                Forgot Password?
              </button>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="rounded-xl bg-[#1F6E8C] py-3 font-bold text-white disabled:opacity-70"
            >
              {loading ? t("loggingIn") : t("login")}
            </button>

            <button
              type="button"
              onClick={handleGoogleLogin}
              className="rounded-xl border py-3"
            >
              {t("googleLogin")}
            </button>

            <button
              type="button"
              onClick={handleMagicLink}
              disabled={magicLoading}
              className="rounded-xl bg-black py-3 text-white disabled:opacity-70"
            >
              {magicLoading ? t("sending") : t("magicLink")}
            </button>

            <p className="text-center text-sm">
              {t("Don't have an account?")}{" "}
              <Link to="/register" className="font-bold text-[#1F6E8C]">
                {t("register")}
              </Link>
            </p>
          </form>
        </div>

        <select
          value={language}
          onChange={(e) => setLanguage(e.target.value)}
          className="mt-4 w-32 text-xs rounded-md border border-gray-300 px-2 py-1 bg-white shadow-sm focus:outline-none focus:ring-2 focus:ring-cyan-400"
        >
          <option value="en">English</option>
          <option value="ta">Tamil</option>
          <option value="si">Sinhala</option>
        </select>
      </div>

      <div
        className="hidden bg-cover bg-center md:block"
        style={{
          backgroundImage:
            "url('https://images.unsplash.com/photo-1581092918056-0c4c3acd3789')",
        }}
      />
    </div>
  );
}