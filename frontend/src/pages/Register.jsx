import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { registerUser, t, getLanguage, setLanguage } from "../services/api";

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
  });

  const [loading, setLoading] = useState(false);
  const [lang, setLang] = useState(getLanguage());

  const handleChange = (e) => {
    setFormData((prev) => ({
      ...prev,
      [e.target.name]: e.target.value,
    }));
  };

  const handleLanguageChange = (e) => {
    const newLang = e.target.value;
    setLang(newLang);
    setLanguage(newLang);
    window.location.reload();
  };

  const handleRegister = async (e) => {
    e.preventDefault();

    try {
      setLoading(true);

      const payload = {
        ...formData,
        email: formData.email.trim().toLowerCase(),
        role: formData.role.toUpperCase(),
      };

      const res = await registerUser(payload);

      alert(res.message || t("registerSuccess"));
      navigate("/login");
    } catch (error) {
      alert(error.message || t("failedRegister"));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4">
      <div className="w-full max-w-lg rounded-3xl bg-white p-8 shadow-xl">

        <h1 className="mb-6 text-center text-3xl font-bold text-[#1F6E8C]">
          {t("createAccount")}
        </h1>

        <form onSubmit={handleRegister} className="flex flex-col gap-4">

          <div className="flex gap-3">
            <input
              name="first_name"
              placeholder={t("firstName")}
              onChange={handleChange}
              required
              className="w-full rounded-xl border p-3"
            />

            <input
              name="last_name"
              placeholder={t("lastName")}
              onChange={handleChange}
              required
              className="w-full rounded-xl border p-3"
            />
          </div>

          <input
            name="email"
            type="email"
            placeholder={t("email")}
            onChange={handleChange}
            required
            className="rounded-xl border p-3"
          />

          <input
            name="phone"
            placeholder={t("phone")}
            onChange={handleChange}
            required
            className="rounded-xl border p-3"
          />

          {/* ROLE */}
          <select
            name="role"
            onChange={handleChange}
            required
            className="rounded-xl border p-3"
          >
            <option value="">{t("selectRole")}</option>
            <option value="ADMIN">{t("admin")}</option>
            <option value="CLIENT">{t("client")}</option>
            <option value="WORKER">{t("worker")}</option>
          </select>

          <input
            name="district"
            placeholder={t("district")}
            onChange={handleChange}
            required
            className="rounded-xl border p-3"
          />

          <input
            name="town"
            placeholder={t("town")}
            onChange={handleChange}
            required
            className="rounded-xl border p-3"
          />

          <input
            type="password"
            name="password"
            placeholder={t("password")}
            onChange={handleChange}
            required
            className="rounded-xl border p-3"
          />

          <button
            type="submit"
            disabled={loading}
            className="rounded-xl bg-[#1F6E8C] p-3 text-white font-bold"
          >
            {loading ? t("creating") : t("createAccount")}
          </button>

          <p className="text-center text-sm">
            {t("alreadyAccount")}{" "}
            <Link to="/login" className="text-blue-600">
              {t("login")}
            </Link>
          </p>

        </form>

        {/* 🌍 Language Selector */}
        <div className="mt-6 flex justify-center">
          <select
            value={lang}
            onChange={handleLanguageChange}
            className="rounded-xl border px-4 py-2"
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