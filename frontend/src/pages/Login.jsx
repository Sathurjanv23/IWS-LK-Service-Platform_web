import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  loginUser,
  sendMagicLink,
  verifyMagicLink,
  t,
  getLanguage,
  setLanguage,
} from "../services/api";

export default function Login() {
  const navigate = useNavigate();

  const [formData, setFormData] = useState({
    email: "",
    password: "",
  });

  const [loading, setLoading] = useState(false);
  const [magicLoading, setMagicLoading] = useState(false);
  const [selectedLanguage, setSelectedLanguage] = useState(getLanguage());

  const redirectByRole = (user) => {
    if (!user || !user.role) {
      navigate("/tasks");
      return;
    }

    const role = String(user.role).trim().toUpperCase();

    if (role === "ADMIN") {
      navigate("/admin-dashboard");
    } else if (role === "CLIENT") {
      navigate("/client-dashboard");
    } else if (role === "WORKER") {
      navigate("/worker-dashboard");
    } else {
      navigate("/tasks");
    }
  };

  useEffect(() => {
    const existingToken = localStorage.getItem("token");
    const existingUser = JSON.parse(localStorage.getItem("user") || "null");
    const tokenFromUrl = new URLSearchParams(window.location.search).get("token");

    if (existingToken && existingUser && !tokenFromUrl) {
      redirectByRole(existingUser);
      return;
    }

    async function handleMagicLogin() {
      if (!tokenFromUrl) return;

      try {
        setMagicLoading(true);

        const res = await verifyMagicLink(tokenFromUrl);

        localStorage.setItem("token", res.token);
        localStorage.setItem("user", JSON.stringify(res.user));

        alert(res.message || t("magicLoginSuccess"));
        redirectByRole(res.user);
      } catch (error) {
        console.error("Magic login error:", error);
        alert(error.message || t("failedVerifyMagicLink"));
      } finally {
        setMagicLoading(false);
      }
    }

    handleMagicLogin();
  }, [navigate]);

  const handleChange = (e) => {
    setFormData((prev) => ({
      ...prev,
      [e.target.name]: e.target.value,
    }));
  };

  const handleLanguageChange = (e) => {
    const newLang = e.target.value;
    setSelectedLanguage(newLang);
    setLanguage(newLang);
    window.location.reload();
  };

  const handleLogin = async (e) => {
    e.preventDefault();

    try {
      setLoading(true);

      const payload = {
        email: formData.email.trim().toLowerCase(),
        password: formData.password,
      };

      const res = await loginUser(payload);

      localStorage.setItem("token", res.token);
      localStorage.setItem("user", JSON.stringify(res.user));

      alert(res.message || t("loginSuccess"));
      redirectByRole(res.user);
    } catch (error) {
      console.error("Login error:", error);
      alert(error.message || t("failedLogin"));
    } finally {
      setLoading(false);
    }
  };

  const handleMagicLink = async () => {
    try {
      if (!formData.email.trim()) {
        alert(t("enterEmailFirst"));
        return;
      }

      setMagicLoading(true);

      const res = await sendMagicLink(formData.email.trim().toLowerCase());
      alert(res.message || t("magicLinkSent"));
    } catch (error) {
      console.error("Magic link error:", error);
      alert(error.message || t("failedMagicLink"));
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

            <h1 className="text-4xl font-extrabold text-[#1F6E8C]">IWS.LK</h1>
            <p className="mt-2 text-sm text-slate-500">{t("platformTagline")}</p>
          </div>

          <form onSubmit={handleLogin} className="flex flex-col gap-4">
            <input
              type="email"
              name="email"
              placeholder={t("email")}
              value={formData.email}
              onChange={handleChange}
              required
              className="rounded-xl border border-slate-300 px-4 py-3 text-sm outline-none transition focus:border-sky-600"
            />

            <input
              type="password"
              name="password"
              placeholder={t("password")}
              value={formData.password}
              onChange={handleChange}
              required
              className="rounded-xl border border-slate-300 px-4 py-3 text-sm outline-none transition focus:border-sky-600"
            />

            <div className="flex items-center justify-between text-sm">
              <span className="text-slate-600">{t("rememberMe")}</span>
              <Link to="#" className="font-semibold text-[#1F6E8C]">
                {t("forgotPassword")}
              </Link>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="rounded-xl bg-gradient-to-r from-[#2E8A99] to-[#1F6E8C] px-4 py-3 font-bold text-white transition hover:opacity-95 disabled:cursor-not-allowed disabled:opacity-70"
            >
              {loading ? t("loggingIn") : t("login")}
            </button>

            <div className="flex items-center gap-3">
              <span className="h-px flex-1 bg-slate-200"></span>
              <span className="text-xs text-slate-400">{t("or")}</span>
              <span className="h-px flex-1 bg-slate-200"></span>
            </div>

            <button
              type="button"
              onClick={handleGoogleLogin}
              className="rounded-xl border border-slate-300 bg-white px-4 py-3 text-sm font-semibold text-slate-800"
            >
              {t("googleLogin")}
            </button>

            <button
              type="button"
              onClick={handleMagicLink}
              disabled={magicLoading}
              className="rounded-xl bg-slate-900 px-4 py-3 text-sm font-semibold text-white disabled:cursor-not-allowed disabled:opacity-70"
            >
              {magicLoading ? t("sending") : t("magicLink")}
            </button>

            <p className="mt-2 text-center text-sm text-slate-600">
              {t("noAccount")}{" "}
              <Link to="/register" className="font-bold text-[#1F6E8C]">
                {t("register")}
              </Link>
            </p>
          </form>
        </div>

        <div className="mt-6">
          <select
            value={selectedLanguage}
            onChange={handleLanguageChange}
            className="rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm"
          >
            <option value="en">English</option>
            <option value="ta">Tamil</option>
            <option value="si">Sinhala</option>
          </select>
        </div>
      </div>

      <div
        className="relative hidden min-h-[calc(100vh-72px)] bg-cover bg-center md:block"
        style={{
          backgroundImage:
            "url('https://images.unsplash.com/photo-1581092918056-0c4c3acd3789?auto=format&fit=crop&w=1200&q=80')",
        }}
      >
        <div className="absolute inset-0 flex items-end bg-gradient-to-b from-slate-900/20 to-slate-900/45 p-12">
          <div className="max-w-xl text-white">
            <h2 className="mb-4 text-4xl font-extrabold leading-tight">
              {t("heroTitle")}
            </h2>
            <p className="text-lg leading-7 text-white/90">{t("heroDescription")}</p>
          </div>
        </div>
      </div>
    </div>
  );
}