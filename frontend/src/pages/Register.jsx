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

  const validateEmail = (email) => {
    const emailValue = email.trim().toLowerCase();
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

    const allowedDomains = [
      "gmail.com",
      "yahoo.com",
      "outlook.com",
      "hotmail.com",
      "icloud.com",
    ];

    if (!emailRegex.test(emailValue)) {
      return "Please enter a valid email address 📧";
    }

    const domain = emailValue.split("@")[1];

    if (!allowedDomains.includes(domain)) {
      return "Please use Gmail, Yahoo, Outlook, Hotmail, or iCloud";
    }

    return "";
  };

  const validatePassword = (password) => {
    if (password.length < 8) return "Password must be at least 8 characters long";
    if (!/[A-Z]/.test(password)) return "Password must contain at least one uppercase letter";
    if (!/[a-z]/.test(password)) return "Password must contain at least one lowercase letter";
    if (!/\d/.test(password)) return "Password must contain at least one number";
    if (!/[@$!%*?&]/.test(password)) {
      return "Password must contain at least one special character (@ $ ! % * ? &)";
    }
    return "";
  };

  const handleChange = (e) => {
    setFormData((prev) => ({
      ...prev,
      [e.target.name]: e.target.value,
    }));
  };

  const validateForm = () => {
    if (!formData.first_name.trim()) return alert("First name is required"), false;
    if (!formData.last_name.trim()) return alert("Last name is required"), false;
    if (!formData.email.trim()) return alert("Email is required"), false;

    const emailError = validateEmail(formData.email);
    if (emailError) return alert(emailError), false;

    if (!formData.phone.trim()) return alert("Phone number is required"), false;
    if (!/^[0-9]{9,12}$/.test(formData.phone.trim())) {
      return alert("Please enter a valid phone number. Use 9 to 12 digits only."), false;
    }

    if (!formData.role.trim()) return alert("Please select a role"), false;

    if (formData.role.trim().toUpperCase() === "ADMIN") {
      return alert("Admin registration is not allowed"), false;
    }

    if (!formData.district.trim()) return alert("District is required"), false;
    if (!formData.town.trim()) return alert("Town is required"), false;
    if (!formData.password.trim()) return alert("Password is required"), false;

    const passwordError = validatePassword(formData.password);
    if (passwordError) return alert(passwordError), false;

    if (!formData.confirm_password.trim()) return alert("Confirm password is required"), false;
    if (formData.password !== formData.confirm_password) {
      return alert("Passwords do not match"), false;
    }

    return true;
  };

  const getErrorMessage = (error) => {
    if (!error) return t("failedRegister") || "Register failed";
    if (typeof error === "string") return error;
    if (typeof error.message === "string") return error.message;
    if (typeof error.detail === "string") return error.detail;

    try {
      return JSON.stringify(error);
    } catch {
      return t("failedRegister") || "Register failed";
    }
  };

  const handleRegister = async (e) => {
    e.preventDefault();

    if (!validateForm()) return;

    try {
      setLoading(true);

      const email = formData.email.trim().toLowerCase();

      const payload = {
        first_name: formData.first_name.trim(),
        last_name: formData.last_name.trim(),
        email,
        phone: formData.phone.trim(),
        role: formData.role.trim().toUpperCase(),
        district: formData.district.trim(),
        town: formData.town.trim(),
        password: formData.password,
      };

      const res = await registerUser(payload);

      alert(
        res.message ||
          "Account created successfully. Please verify your email with OTP."
      );

      navigate(`/verify-otp?email=${encodeURIComponent(email)}`, {
        replace: true,
      });
    } catch (error) {
      console.error("Register error:", error);
      alert(getErrorMessage(error));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-[calc(100vh-72px)] items-center justify-center bg-slate-50 px-4 py-8">
      <div className="w-full max-w-lg rounded-3xl bg-white p-8 shadow-xl">
        <h1 className="mb-6 text-center text-3xl font-bold text-[#1F6E8C]">
          {t("createAccount") || "Create Account"}
        </h1>

        <form onSubmit={handleRegister} className="flex flex-col gap-4">
          <div className="flex flex-col gap-4 md:flex-row">
            <input
              name="first_name"
              value={formData.first_name}
              placeholder={t("firstName") || "First Name"}
              onChange={handleChange}
              required
              className="w-full rounded-xl border border-slate-300 p-3 outline-none focus:border-[#1F6E8C]"
            />

            <input
              name="last_name"
              value={formData.last_name}
              placeholder={t("lastName") || "Last Name"}
              onChange={handleChange}
              required
              className="w-full rounded-xl border border-slate-300 p-3 outline-none focus:border-[#1F6E8C]"
            />
          </div>

          <input
            name="email"
            type="email"
            value={formData.email}
            placeholder={t("email") || "Email"}
            onChange={handleChange}
            required
            className="rounded-xl border border-slate-300 p-3 outline-none focus:border-[#1F6E8C]"
          />

          <input
            name="phone"
            value={formData.phone}
            placeholder={t("phone") || "Phone"}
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
            <option value="">{t("selectRole") || "Select Role"}</option>
            <option value="CLIENT">{t("client") || "Client"}</option>
            <option value="WORKER">{t("worker") || "Worker"}</option>
          </select>

          <input
            name="district"
            value={formData.district}
            placeholder={t("district") || "District"}
            onChange={handleChange}
            required
            className="rounded-xl border border-slate-300 p-3 outline-none focus:border-[#1F6E8C]"
          />

          <input
            name="town"
            value={formData.town}
            placeholder={t("town") || "Town"}
            onChange={handleChange}
            required
            className="rounded-xl border border-slate-300 p-3 outline-none focus:border-[#1F6E8C]"
          />

          <input
            type="password"
            name="password"
            value={formData.password}
            placeholder={t("password") || "Password"}
            onChange={handleChange}
            required
            className="rounded-xl border border-slate-300 p-3 outline-none focus:border-[#1F6E8C]"
          />

          <p className="text-xs text-slate-500">
            Password must have 8+ characters, uppercase, lowercase, number, and
            special character.
          </p>

          <input
            type="password"
            name="confirm_password"
            value={formData.confirm_password}
            placeholder={t("confirmPassword") || "Confirm Password"}
            onChange={handleChange}
            required
            className="rounded-xl border border-slate-300 p-3 outline-none focus:border-[#1F6E8C]"
          />

          <button
            type="submit"
            disabled={loading}
            className="rounded-xl bg-[#1F6E8C] p-3 font-bold text-white transition hover:opacity-95 disabled:cursor-not-allowed disabled:opacity-70"
          >
            {loading ? "Creating..." : t("createAccount") || "Create Account"}
          </button>

          <p className="text-center text-sm text-slate-600">
            {t("alreadyAccount") || "Already have an account?"}{" "}
            <Link to="/login" className="font-semibold text-blue-600">
              {t("login") || "Login"}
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