import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { registerUser } from "../services/api";
import { useLanguage } from "../context/LanguageContext";

export default function Register() {
  const navigate = useNavigate();
  const { t, language, setLanguage } = useLanguage();

  const [formData, setFormData] = useState({
    first_name: "",
    last_name: "",
    email: "",
    phone: "",
    role: "",
    district: "",
    town: "",
    password: "",
    confirm_password: "",
  });

  const [loading, setLoading] = useState(false);

  const handleChange = (e) => {
    setFormData((prev) => ({
      ...prev,
      [e.target.name]: e.target.value,
    }));
  };

  const validateForm = () => {
    if (!formData.first_name.trim()) {
      alert("First name is required");
      return false;
    }

    if (!formData.last_name.trim()) {
      alert("Last name is required");
      return false;
    }

    if (!formData.email.trim()) {
      alert("Email is required");
      return false;
    }

    if (!formData.phone.trim()) {
      alert("Phone number is required");
      return false;
    }

    if (!formData.role.trim()) {
      alert("Please select a role");
      return false;
    }

    if (!formData.district.trim()) {
      alert("District is required");
      return false;
    }

    if (!formData.town.trim()) {
      alert("Town is required");
      return false;
    }

    if (!formData.password.trim()) {
      alert("Password is required");
      return false;
    }

    if (formData.password.length < 6) {
      alert("Password must be at least 6 characters");
      return false;
    }

    if (formData.password !== formData.confirm_password) {
      alert("Passwords do not match");
      return false;
    }

    return true;
  };

  const handleRegister = async (e) => {
    e.preventDefault();

    if (!validateForm()) return;

    try {
      setLoading(true);

      const payload = {
        first_name: formData.first_name.trim(),
        last_name: formData.last_name.trim(),
        email: formData.email.trim().toLowerCase(),
        phone: formData.phone.trim(),
        role: formData.role.trim().toUpperCase(),
        district: formData.district.trim(),
        town: formData.town.trim(),
        password: formData.password,
      };

      const res = await registerUser(payload);

      alert(res.message || t("registerSuccess"));
      navigate("/login", { replace: true });
    } catch (error) {
      console.error("Register error:", error);
      alert(error.message || t("failedRegister"));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-[calc(100vh-72px)] items-center justify-center bg-slate-50 px-4 py-8">
      <div className="w-full max-w-lg rounded-3xl bg-white p-8 shadow-xl">
        <h1 className="mb-6 text-center text-3xl font-bold text-[#1F6E8C]">
          {t("createAccount")}
        </h1>

        <form onSubmit={handleRegister} className="flex flex-col gap-4">
          <div className="flex flex-col gap-4 md:flex-row">
            <input
              name="first_name"
              value={formData.first_name}
              placeholder={t("firstName")}
              onChange={handleChange}
              required
              className="w-full rounded-xl border border-slate-300 p-3 outline-none focus:border-[#1F6E8C]"
            />

            <input
              name="last_name"
              value={formData.last_name}
              placeholder={t("lastName")}
              onChange={handleChange}
              required
              className="w-full rounded-xl border border-slate-300 p-3 outline-none focus:border-[#1F6E8C]"
            />
          </div>

          <input
            name="email"
            type="email"
            value={formData.email}
            placeholder={t("email")}
            onChange={handleChange}
            required
            className="rounded-xl border border-slate-300 p-3 outline-none focus:border-[#1F6E8C]"
          />

          <input
            name="phone"
            value={formData.phone}
            placeholder={t("phone")}
            onChange={handleChange}
            required
            className="rounded-xl border border-slate-300 p-3 outline-none focus:border-[#1F6E8C]"
          />

          <select
            name="role"
            value={formData.role}
            onChange={handleChange}
            required
            className="rounded-xl border border-slate-300 p-3 outline-none focus:border-[#1F6E8C]"
          >
            <option value="">{t("selectRole")}</option>
            <option value="ADMIN">{t("admin")}</option>
            <option value="CLIENT">{t("client")}</option>
            <option value="WORKER">{t("worker")}</option>
          </select>

          <input
            name="district"
            value={formData.district}
            placeholder={t("district")}
            onChange={handleChange}
            required
            className="rounded-xl border border-slate-300 p-3 outline-none focus:border-[#1F6E8C]"
          />

          <input
            name="town"
            value={formData.town}
            placeholder={t("town")}
            onChange={handleChange}
            required
            className="rounded-xl border border-slate-300 p-3 outline-none focus:border-[#1F6E8C]"
          />

          <input
            type="password"
            name="password"
            value={formData.password}
            placeholder={t("password")}
            onChange={handleChange}
            required
            className="rounded-xl border border-slate-300 p-3 outline-none focus:border-[#1F6E8C]"
          />

          <input
            type="password"
            name="confirm_password"
            value={formData.confirm_password}
            placeholder={t("confirmPassword")}
            onChange={handleChange}
            required
            className="rounded-xl border border-slate-300 p-3 outline-none focus:border-[#1F6E8C]"
          />

          <button
            type="submit"
            disabled={loading}
            className="rounded-xl bg-[#1F6E8C] p-3 font-bold text-white transition hover:opacity-95 disabled:cursor-not-allowed disabled:opacity-70"
          >
            {loading ? t("creating") : t("createAccount")}
          </button>

          <p className="text-center text-sm text-slate-600">
            {t("alreadyAccount")}{" "}
            <Link to="/login" className="font-semibold text-blue-600">
              {t("login")}
            </Link>
          </p>
        </form>

        <div className="mt-6 flex justify-center">
          <select
            value={language}
            onChange={(e) => setLanguage(e.target.value)}
            className="rounded-xl border border-slate-300 px-4 py-2"
          >
            <option value="en">English</option>
            <option value="ta">Tamil</option>
            <option value="si">Sinhala</option>
          </select>
        </div>
      </div>
    </div>
  );
}