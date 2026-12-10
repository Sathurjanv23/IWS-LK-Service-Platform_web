import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  User,
  Mail,
  Phone,
  Lock,
  Eye,
  EyeOff,
  Sparkles,
  ShieldCheck,
  Globe,
  HelpCircle,
  AlertCircle,
  CheckCircle2,
  ArrowRight,
  ArrowLeft,
  MapPin,
  Briefcase,
  Building2,
  Check,
  X,
} from "lucide-react";
import { registerUser, getGoogleAuthUrl } from "../services/api";
import { API_BASE_URL } from "../config/env";
import { useLanguage } from "../context/useLanguage";
import {
  SRI_LANKA_DISTRICTS,
  SRI_LANKA_LOCATIONS,
} from "../data/sriLankaLocations";

const LANGUAGE_LABELS = {
  en: "English",
  ta: "தமிழ்",
  si: "සිංහල",
};

export default function Register() {
  const navigate = useNavigate();
  const { t, language, setLanguage } = useLanguage();

  // Multi-step state: Step 1 = Personal Details, Step 2 = Account Setup
  const [step, setStep] = useState(1);

  // Form State
  const [formData, setFormData] = useState({
    first_name: "",
    last_name: "",
    email: "",
    phone: "",
    role: "CLIENT",
    district: "Colombo",
    town: "",
    password: "",
    confirm_password: "",
    terms_agreed: false,
  });

  // UI state
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [googleLoading, setGoogleLoading] = useState(false);
  const [errors, setErrors] = useState({});
  const [pageError, setPageError] = useState("");
  const [langMenuOpen, setLangMenuOpen] = useState(false);

  // Password rules validation helpers
  const pwHasLength = formData.password.length >= 8;
  const pwHasUpper = /[A-Z]/.test(formData.password);
  const pwHasLower = /[a-z]/.test(formData.password);
  const pwHasNumber = /\d/.test(formData.password);
  const pwHasSpecial = /[@$!%*?&#^()_\-+=[{}|]/.test(formData.password);
  const isPasswordValid =
    pwHasLength && pwHasUpper && pwHasLower && pwHasNumber && pwHasSpecial;
  const isPasswordMatch =
    Boolean(formData.password) &&
    formData.password === formData.confirm_password;

  // Phone Normalization for Sri Lanka (+94 / 07XXXXXXXX)
  const normalizePhone = (val) => {
    let clean = val.replace(/[^0-9+]/g, "").trim();
    if (clean.startsWith("+94")) {
      clean = "0" + clean.slice(3);
    }
    return clean;
  };

  const validatePhone = (val) => {
    const cleaned = normalizePhone(val);
    return /^07\d{8}$/.test(cleaned) || /^0[1-9]\d{7,8}$/.test(cleaned);
  };

  const validateEmail = (val) => {
    return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(val.trim().toLowerCase());
  };

  const handleChange = (e) => {
    const { name, value, type, checked } = e.target;
    setFormData((prev) => {
      const updated = {
        ...prev,
        [name]: type === "checkbox" ? checked : value,
      };
      // Reset town when district changes
      if (name === "district") {
        const availableTowns = SRI_LANKA_LOCATIONS[value] || [];
        updated.town = availableTowns[0] || "";
      }
      return updated;
    });

    // Clear field-specific error on change
    if (errors[name]) {
      setErrors((prev) => ({ ...prev, [name]: "" }));
    }
    setPageError("");
  };

  // Validate Step 1
  const validateStep1 = () => {
    const newErrors = {};
    if (!formData.first_name.trim()) {
      newErrors.first_name = "First name is required";
    }
    if (!formData.last_name.trim()) {
      newErrors.last_name = "Last name is required";
    }
    if (!formData.email.trim()) {
      newErrors.email = "Email address is required";
    } else if (!validateEmail(formData.email)) {
      newErrors.email = "Please enter a valid email address";
    }
    if (!formData.phone.trim()) {
      newErrors.phone = "Phone number is required";
    } else if (!validatePhone(formData.phone)) {
      newErrors.phone = t("phoneValidationMsg") || "Enter a valid Sri Lankan mobile number (e.g. 0771234567)";
    }

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  // Validate Step 2
  const validateStep2 = () => {
    const newErrors = {};
    if (!formData.role) {
      newErrors.role = "Please select an account role";
    }
    if (!formData.district) {
      newErrors.district = "Please select your district";
    }
    if (!formData.town.trim()) {
      newErrors.town = "Please select your town/city";
    }
    if (!formData.password) {
      newErrors.password = "Password is required";
    } else if (!isPasswordValid) {
      newErrors.password = "Password does not satisfy security requirements";
    } else if (new TextEncoder().encode(formData.password).length > 128) {
      newErrors.password = "Password must not exceed 128 UTF-8 bytes";
    }
    if (!formData.confirm_password) {
      newErrors.confirm_password = "Confirm password is required";
    } else if (formData.password !== formData.confirm_password) {
      newErrors.confirm_password = t("pwMismatch") || "Passwords do not match";
    }
    if (!formData.terms_agreed) {
      newErrors.terms_agreed = "You must accept the Terms of Service to create an account";
    }

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleNextStep = (e) => {
    e.preventDefault();
    if (validateStep1()) {
      // If town not set, default to first town of selected district
      if (!formData.town && formData.district) {
        const availableTowns = SRI_LANKA_LOCATIONS[formData.district] || [];
        setFormData((prev) => ({
          ...prev,
          town: availableTowns[0] || "",
        }));
      }
      setStep(2);
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
  };

  const handlePrevStep = () => {
    setErrors({});
    setPageError("");
    setStep(1);
  };

  // Handle final submission at Step 2
  const handleRegister = async (e) => {
    e.preventDefault();
    setPageError("");

    if (!validateStep2()) return;

    try {
      setLoading(true);

      const normalizedEmail = formData.email.trim().toLowerCase();
      const normalizedPhone = normalizePhone(formData.phone);

      const payload = {
        first_name: formData.first_name.trim(),
        last_name: formData.last_name.trim(),
        email: normalizedEmail,
        phone: normalizedPhone,
        role: formData.role.trim().toUpperCase(),
        district: formData.district.trim(),
        town: formData.town.trim(),
        password: formData.password,
      };

      await registerUser(payload);

      // Redirect directly to existing email OTP verification flow
      navigate(`/verify-otp?email=${encodeURIComponent(normalizedEmail)}`, {
        replace: true,
      });
    } catch (err) {
      console.error("Registration failed:", err);
      const msg = err.message || "";
      if (msg.toLowerCase().includes("reach the backend") || msg.toLowerCase().includes("failed to fetch")) {
        setPageError("We could not reach the IWS.LK server. Please check your connection and try again.");
      } else if (msg.toLowerCase().includes("already registered") || msg.toLowerCase().includes("already exists")) {
        setPageError("An account with this email address already exists. Please sign in instead.");
      } else {
        setPageError(msg || "Registration could not be completed. Please check your details and try again.");
      }
    } finally {
      setLoading(false);
    }
  };

  // Google OAuth registration action
  const handleGoogleRegister = async () => {
    try {
      setGoogleLoading(true);
      const res = await getGoogleAuthUrl();
      if (res?.url) {
        window.location.href = res.url;
      } else {
        window.location.href = `${API_BASE_URL}/auth/google/login`;
      }
    } catch (err) {
      console.error("Google OAuth error:", err);
      window.location.href = `${API_BASE_URL}/auth/google/login`;
    } finally {
      setGoogleLoading(false);
    }
  };

  const currentTowns = SRI_LANKA_LOCATIONS[formData.district] || [];

  return (
    <div className="min-h-screen w-full flex flex-col font-sans bg-slate-50">

      {/* ── MINIMAL AUTHENTICATION HEADER ───────────────────────────────── */}
      <header className="h-16 sm:h-[68px] w-full bg-white border-b border-slate-200/80 px-6 sm:px-10 flex items-center justify-between sticky top-0 z-30 shadow-sm flex-shrink-0">
        <div className="w-full flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2 group focus:outline-none" aria-label="IWS.LK Home">
            <div className="w-8 h-8 rounded-xl bg-gradient-to-tr from-[#167D95] to-sky-400 flex items-center justify-center shadow-sm">
              <Sparkles className="w-4 h-4 text-white" />
            </div>
            <span className="text-xl font-extrabold tracking-tight text-[#0F566B]">
              IWS<span className="text-[#167D95]">.LK</span>
            </span>
          </Link>

          <div className="flex items-center gap-3">
            {/* LANGUAGE SELECTOR */}
            <div className="relative">
              <button
                type="button"
                onClick={() => setLangMenuOpen(!langMenuOpen)}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-slate-200 text-xs font-bold text-slate-700 bg-white hover:bg-slate-50 transition"
              >
                <Globe className="w-3.5 h-3.5 text-[#167D95]" />
                <span>{LANGUAGE_LABELS[language] || "English"}</span>
              </button>

              {langMenuOpen && (
                <div className="absolute right-0 mt-2 w-36 rounded-2xl bg-white text-slate-800 shadow-xl border border-slate-100 p-1.5 z-50 animate-in fade-in">
                  {Object.entries(LANGUAGE_LABELS).map(([code, name]) => (
                    <button
                      key={code}
                      onClick={() => {
                        setLanguage(code);
                        setLangMenuOpen(false);
                      }}
                      className={`w-full text-left px-3 py-2 text-xs font-bold rounded-xl transition flex items-center justify-between ${
                        language === code ? "bg-[#0F566B] text-white" : "hover:bg-slate-100"
                      }`}
                    >
                      <span>{name}</span>
                      {language === code && <CheckCircle2 className="w-3.5 h-3.5 text-sky-300" />}
                    </button>
                  ))}
                </div>
              )}
            </div>

            {/* HELP LINK */}
            <Link
              to="/emergency-help"
              className="flex items-center gap-1 text-xs font-bold text-slate-500 hover:text-[#0F566B] p-2 transition"
            >
              <HelpCircle className="w-4 h-4 text-slate-400" />
              <span className="hidden sm:inline">Help</span>
            </Link>
          </div>
        </div>
      </header>

      {/* ── MAIN TWO-COLUMN BODY ────────────────────────────────────────── */}
      <main className="flex-1 w-full flex flex-col md:flex-row min-h-0">

        {/* LEFT COLUMN: REGISTRATION CARD (50%) */}
        <div className="w-full md:w-[52%] lg:w-[48%] xl:w-[45%] p-6 sm:p-10 lg:p-12 flex flex-col justify-center bg-white md:border-r border-slate-100">
          <div className="max-w-[460px] w-full mx-auto space-y-6">

            {/* HEADING & SUBTITLE */}
            <div className="space-y-1.5">
              <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">
                {t("createYourAccount")}
              </h1>
              <p className="text-xs sm:text-sm text-slate-500 font-medium">
                {t("registerSubtitle")}
              </p>
            </div>

            {/* TWO-STEP PROGRESS INDICATOR */}
            <div className="bg-slate-50 p-3 rounded-2xl border border-slate-200/80 flex items-center justify-between text-xs font-bold">
              <button
                type="button"
                onClick={() => setStep(1)}
                className={`flex items-center gap-2 px-3 py-1.5 rounded-xl transition ${
                  step === 1
                    ? "bg-[#0F566B] text-white shadow-sm"
                    : "text-slate-600 hover:bg-slate-200/60"
                }`}
              >
                <span className={`w-5 h-5 rounded-full flex items-center justify-center text-[10px] font-extrabold ${
                  step === 1 ? "bg-white text-[#0F566B]" : "bg-emerald-600 text-white"
                }`}>
                  {step > 1 ? <Check className="w-3 h-3" /> : "1"}
                </span>
                <span>{t("step1Title")}</span>
              </button>

              <div className="h-[2px] w-6 bg-slate-200" />

              <div
                className={`flex items-center gap-2 px-3 py-1.5 rounded-xl ${
                  step === 2
                    ? "bg-[#0F566B] text-white shadow-sm"
                    : "text-slate-400"
                }`}
              >
                <span className={`w-5 h-5 rounded-full flex items-center justify-center text-[10px] font-extrabold ${
                  step === 2 ? "bg-white text-[#0F566B]" : "bg-slate-200 text-slate-500"
                }`}>
                  2
                </span>
                <span>{t("step2Title")}</span>
              </div>
            </div>

            {/* GENERAL ERROR BANNER */}
            {pageError && (
              <div className="p-4 bg-rose-50 border border-rose-200 text-rose-800 text-xs font-semibold rounded-2xl flex items-start gap-2.5 animate-in fade-in">
                <AlertCircle className="w-4 h-4 text-rose-600 flex-shrink-0 mt-0.5" />
                <span>{pageError}</span>
              </div>
            )}

            {/* ── STEP 1: PERSONAL DETAILS ──────────────────────────────── */}
            {step === 1 && (
              <form onSubmit={handleNextStep} className="space-y-4 text-xs">
                {/* FIRST & LAST NAME */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div>
                    <label htmlFor="reg-first-name" className="block font-bold text-slate-700 mb-1">
                      {t("firstName")} <span className="text-rose-500">*</span>
                    </label>
                    <div className="relative">
                      <User className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                      <input
                        id="reg-first-name"
                        name="first_name"
                        type="text"
                        autoComplete="given-name"
                        value={formData.first_name}
                        onChange={handleChange}
                        placeholder="John"
                        className={`w-full pl-10 pr-3.5 py-3 rounded-2xl border text-xs font-semibold outline-none transition ${
                          errors.first_name ? "border-rose-400 bg-rose-50/20" : "border-slate-200 focus:border-[#0F566B]"
                        }`}
                      />
                    </div>
                    {errors.first_name && (
                      <p className="text-[11px] text-rose-600 font-semibold mt-1">{errors.first_name}</p>
                    )}
                  </div>

                  <div>
                    <label htmlFor="reg-last-name" className="block font-bold text-slate-700 mb-1">
                      {t("lastName")} <span className="text-rose-500">*</span>
                    </label>
                    <div className="relative">
                      <User className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                      <input
                        id="reg-last-name"
                        name="last_name"
                        type="text"
                        autoComplete="family-name"
                        value={formData.last_name}
                        onChange={handleChange}
                        placeholder="Silva"
                        className={`w-full pl-10 pr-3.5 py-3 rounded-2xl border text-xs font-semibold outline-none transition ${
                          errors.last_name ? "border-rose-400 bg-rose-50/20" : "border-slate-200 focus:border-[#0F566B]"
                        }`}
                      />
                    </div>
                    {errors.last_name && (
                      <p className="text-[11px] text-rose-600 font-semibold mt-1">{errors.last_name}</p>
                    )}
                  </div>
                </div>

                {/* EMAIL ADDRESS */}
                <div>
                  <label htmlFor="reg-email" className="block font-bold text-slate-700 mb-1">
                    {t("emailAddress")} <span className="text-rose-500">*</span>
                  </label>
                  <div className="relative">
                    <Mail className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                    <input
                      id="reg-email"
                      name="email"
                      type="email"
                      autoComplete="email"
                      value={formData.email}
                      onChange={handleChange}
                      placeholder="name@example.com"
                      className={`w-full pl-10 pr-3.5 py-3 rounded-2xl border text-xs font-semibold outline-none transition ${
                        errors.email ? "border-rose-400 bg-rose-50/20" : "border-slate-200 focus:border-[#0F566B]"
                      }`}
                    />
                  </div>
                  {errors.email && (
                    <p className="text-[11px] text-rose-600 font-semibold mt-1">{errors.email}</p>
                  )}
                </div>

                {/* PHONE NUMBER */}
                <div>
                  <label htmlFor="reg-phone" className="block font-bold text-slate-700 mb-1">
                    {t("phone")} <span className="text-rose-500">*</span>
                  </label>
                  <div className="relative flex items-center">
                    <div className="absolute left-3.5 flex items-center gap-1 text-slate-400 text-xs font-bold pointer-events-none">
                      <Phone className="w-3.5 h-3.5" />
                      <span className="text-slate-600">+94</span>
                    </div>
                    <input
                      id="reg-phone"
                      name="phone"
                      type="tel"
                      autoComplete="tel"
                      value={formData.phone}
                      onChange={handleChange}
                      placeholder="0771234567"
                      className={`w-full pl-16 pr-3.5 py-3 rounded-2xl border text-xs font-semibold outline-none transition ${
                        errors.phone ? "border-rose-400 bg-rose-50/20" : "border-slate-200 focus:border-[#0F566B]"
                      }`}
                    />
                  </div>
                  {errors.phone ? (
                    <p className="text-[11px] text-rose-600 font-semibold mt-1">{errors.phone}</p>
                  ) : (
                    <p className="text-[11px] text-slate-400 mt-1">Accepts Sri Lankan standard format (e.g. 0771234567)</p>
                  )}
                </div>

                {/* NEXT BUTTON */}
                <div className="pt-2">
                  <button
                    type="submit"
                    className="w-full flex items-center justify-center gap-2 py-3.5 px-4 bg-[#0F566B] hover:bg-[#0c4454] text-white text-xs font-extrabold rounded-2xl shadow-md shadow-[#0F566B]/20 transition"
                  >
                    <span>{t("nextStep")}</span>
                    <ArrowRight className="w-4 h-4" />
                  </button>
                </div>
              </form>
            )}

            {/* ── STEP 2: ACCOUNT & SERVICE SETUP ──────────────────────── */}
            {step === 2 && (
              <form onSubmit={handleRegister} className="space-y-4 text-xs">
                {/* ROLE SELECTION */}
                <div>
                  <label className="block font-bold text-slate-700 mb-1.5">
                    {t("selectRole")} <span className="text-rose-500">*</span>
                  </label>
                  <div className="grid grid-cols-3 gap-2">
                    {[
                      { value: "CLIENT", label: t("client") || "Client", icon: <User className="w-4 h-4" /> },
                      { value: "WORKER", label: t("worker") || "Worker", icon: <Briefcase className="w-4 h-4" /> },
                      { value: "BUSINESS", label: t("business") || "Business", icon: <Building2 className="w-4 h-4" /> },
                    ].map((item) => (
                      <button
                        key={item.value}
                        type="button"
                        onClick={() => {
                          setFormData((prev) => ({ ...prev, role: item.value }));
                          if (errors.role) setErrors((prev) => ({ ...prev, role: "" }));
                        }}
                        className={`p-3 rounded-2xl border flex flex-col items-center gap-1 text-center transition ${
                          formData.role === item.value
                            ? "bg-[#0F566B] text-white border-[#0F566B] shadow-sm font-bold"
                            : "bg-white border-slate-200 text-slate-700 hover:bg-slate-50"
                        }`}
                      >
                        {item.icon}
                        <span className="text-[11px] font-extrabold">{item.label}</span>
                      </button>
                    ))}
                  </div>

                  {/* ROLE EXPLANATION BANNER */}
                  <div className="mt-2 p-2.5 bg-sky-50/80 border border-sky-100 rounded-xl text-[11px] text-[#0F566B] font-medium">
                    {formData.role === "CLIENT" && t("clientRoleDesc")}
                    {formData.role === "WORKER" && t("workerRoleDesc")}
                    {formData.role === "BUSINESS" && t("businessRoleDesc")}
                  </div>
                </div>

                {/* SRI LANKA DISTRICT & TOWN SELECTION */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div>
                    <label htmlFor="reg-district" className="block font-bold text-slate-700 mb-1">
                      {t("district")} <span className="text-rose-500">*</span>
                    </label>
                    <div className="relative">
                      <MapPin className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                      <select
                        id="reg-district"
                        name="district"
                        value={formData.district}
                        onChange={handleChange}
                        className="w-full pl-10 pr-3.5 py-3 rounded-2xl border border-slate-200 text-xs font-semibold outline-none focus:border-[#0F566B] bg-white cursor-pointer"
                      >
                        {SRI_LANKA_DISTRICTS.map((dist) => (
                          <option key={dist} value={dist}>
                            {dist}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>

                  <div>
                    <label htmlFor="reg-town" className="block font-bold text-slate-700 mb-1">
                      {t("town")} <span className="text-rose-500">*</span>
                    </label>
                    <div className="relative">
                      <MapPin className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                      <select
                        id="reg-town"
                        name="town"
                        value={formData.town}
                        onChange={handleChange}
                        className="w-full pl-10 pr-3.5 py-3 rounded-2xl border border-slate-200 text-xs font-semibold outline-none focus:border-[#0F566B] bg-white cursor-pointer"
                      >
                        {currentTowns.map((townName) => (
                          <option key={townName} value={townName}>
                            {townName}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>
                </div>

                {/* PASSWORD */}
                <div>
                  <label htmlFor="reg-password" className="block font-bold text-slate-700 mb-1">
                    {t("password")} <span className="text-rose-500">*</span>
                  </label>
                  <div className="relative">
                    <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                    <input
                      id="reg-password"
                      name="password"
                      type={showPassword ? "text" : "password"}
                      autoComplete="new-password"
                      value={formData.password}
                      onChange={handleChange}
                      placeholder="••••••••••••"
                      className="w-full pl-10 pr-10 py-3 rounded-2xl border border-slate-200 text-xs font-semibold outline-none focus:border-[#0F566B]"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword(!showPassword)}
                      className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 p-1"
                      aria-label={showPassword ? "Hide password" : "Show password"}
                    >
                      {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                    </button>
                  </div>

                  {/* LIVE PASSWORD REQUIREMENTS CHECKLIST */}
                  <div className="mt-2.5 p-3 bg-slate-50 border border-slate-200/80 rounded-2xl space-y-1 text-[11px]">
                    <div className={`flex items-center gap-1.5 font-semibold ${pwHasLength ? "text-emerald-600" : "text-slate-400"}`}>
                      {pwHasLength ? <Check className="w-3.5 h-3.5" /> : <X className="w-3.5 h-3.5" />}
                      <span>{t("pwLength")}</span>
                    </div>
                    <div className={`flex items-center gap-1.5 font-semibold ${pwHasUpper ? "text-emerald-600" : "text-slate-400"}`}>
                      {pwHasUpper ? <Check className="w-3.5 h-3.5" /> : <X className="w-3.5 h-3.5" />}
                      <span>{t("pwUpper")}</span>
                    </div>
                    <div className={`flex items-center gap-1.5 font-semibold ${pwHasLower ? "text-emerald-600" : "text-slate-400"}`}>
                      {pwHasLower ? <Check className="w-3.5 h-3.5" /> : <X className="w-3.5 h-3.5" />}
                      <span>{t("pwLower")}</span>
                    </div>
                    <div className={`flex items-center gap-1.5 font-semibold ${pwHasNumber ? "text-emerald-600" : "text-slate-400"}`}>
                      {pwHasNumber ? <Check className="w-3.5 h-3.5" /> : <X className="w-3.5 h-3.5" />}
                      <span>{t("pwNumber")}</span>
                    </div>
                    <div className={`flex items-center gap-1.5 font-semibold ${pwHasSpecial ? "text-emerald-600" : "text-slate-400"}`}>
                      {pwHasSpecial ? <Check className="w-3.5 h-3.5" /> : <X className="w-3.5 h-3.5" />}
                      <span>{t("pwSpecial")}</span>
                    </div>
                  </div>
                </div>

                {/* CONFIRM PASSWORD */}
                <div>
                  <label htmlFor="reg-confirm-password" className="block font-bold text-slate-700 mb-1">
                    {t("confirmPassword")} <span className="text-rose-500">*</span>
                  </label>
                  <div className="relative">
                    <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                    <input
                      id="reg-confirm-password"
                      name="confirm_password"
                      type={showConfirmPassword ? "text" : "password"}
                      autoComplete="new-password"
                      value={formData.confirm_password}
                      onChange={handleChange}
                      placeholder="••••••••••••"
                      className="w-full pl-10 pr-10 py-3 rounded-2xl border border-slate-200 text-xs font-semibold outline-none focus:border-[#0F566B]"
                    />
                    <button
                      type="button"
                      onClick={() => setShowConfirmPassword(!showConfirmPassword)}
                      className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 p-1"
                      aria-label={showConfirmPassword ? "Hide password" : "Show password"}
                    >
                      {showConfirmPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                    </button>
                  </div>
                  {formData.confirm_password && (
                    <p className={`text-[11px] font-semibold mt-1 flex items-center gap-1 ${
                      isPasswordMatch ? "text-emerald-600" : "text-rose-600"
                    }`}>
                      {isPasswordMatch ? <Check className="w-3.5 h-3.5" /> : <X className="w-3.5 h-3.5" />}
                      <span>{isPasswordMatch ? t("pwMatch") : t("pwMismatch")}</span>
                    </p>
                  )}
                </div>

                {/* TERMS & PRIVACY ACCEPTANCE */}
                <div className="pt-1">
                  <label className="flex items-start gap-2.5 cursor-pointer text-slate-600 text-xs font-medium">
                    <input
                      type="checkbox"
                      name="terms_agreed"
                      checked={formData.terms_agreed}
                      onChange={handleChange}
                      className="w-4 h-4 text-[#0F566B] rounded border-slate-300 focus:ring-[#0F566B] mt-0.5"
                    />
                    <span>{t("agreeTerms")}</span>
                  </label>
                  {errors.terms_agreed && (
                    <p className="text-[11px] text-rose-600 font-semibold mt-1">{errors.terms_agreed}</p>
                  )}
                </div>

                {/* ACTION BUTTONS (BACK + SUBMIT) */}
                <div className="flex items-center gap-3 pt-2">
                  <button
                    type="button"
                    onClick={handlePrevStep}
                    className="w-1/3 py-3.5 px-4 border border-slate-200 hover:bg-slate-50 text-slate-700 text-xs font-bold rounded-2xl flex items-center justify-center gap-1.5 transition"
                  >
                    <ArrowLeft className="w-4 h-4" />
                    <span>{t("prevStep")}</span>
                  </button>

                  <button
                    type="submit"
                    disabled={loading || !formData.terms_agreed}
                    className="w-2/3 py-3.5 px-4 bg-[#0F566B] hover:bg-[#0c4454] text-white text-xs font-extrabold rounded-2xl shadow-md shadow-[#0F566B]/20 transition disabled:opacity-50 flex items-center justify-center gap-2"
                  >
                    {loading ? (
                      <>
                        <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
                        <span>Creating Account...</span>
                      </>
                    ) : (
                      <>
                        <span>{t("createAccount")}</span>
                        <ArrowRight className="w-4 h-4" />
                      </>
                    )}
                  </button>
                </div>
              </form>
            )}

            {/* DIVIDER */}
            <div className="relative flex items-center justify-center pt-2">
              <div className="border-t border-slate-200 w-full" />
              <span className="bg-white px-3 text-[11px] text-slate-400 uppercase font-bold tracking-wider absolute">
                {t("orContinueWith")}
              </span>
            </div>

            {/* GOOGLE REGISTRATION BUTTON */}
            <div>
              <button
                type="button"
                onClick={handleGoogleRegister}
                disabled={googleLoading}
                className="w-full py-3 px-4 border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 font-bold rounded-2xl flex items-center justify-center gap-2.5 transition text-xs"
              >
                <svg className="w-4 h-4" viewBox="0 0 24 24">
                  <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" />
                  <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" />
                  <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.06H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.94l2.85-2.22.81-.63z" />
                  <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.06l3.66 2.84c.87-2.6 3.3-4.52 6.16-4.52z" />
                </svg>
                <span>{t("continueWithGoogle")}</span>
              </button>
            </div>

            {/* SIGN IN LINK */}
            <div className="pt-2 text-center text-xs text-slate-600">
              <span>{t("alreadyAccount")} </span>
              <Link to="/login" className="font-extrabold text-[#0F566B] hover:underline">
                {t("signIn")}
              </Link>
            </div>

            {/* SECURITY FOOTNOTE */}
            <div className="pt-4 border-t border-slate-100 flex items-center justify-center gap-1.5 text-[11px] text-slate-400">
              <ShieldCheck className="w-3.5 h-3.5 text-emerald-600 flex-shrink-0" />
              <span>{t("securityNotice")}</span>
            </div>

          </div>
        </div>

        {/* RIGHT COLUMN: BRAND BENEFIT PANEL (48%) */}
        <div className="hidden md:flex flex-1 relative bg-[#0F566B] overflow-hidden items-center justify-center p-10 lg:p-16 text-white">
          {/* BACKGROUND WITH SKILLED WORKFORCE VISUAL */}
          <img
            src="https://images.unsplash.com/photo-1581092918056-0c4c3acd3789?w=1200&auto=format&fit=crop&q=80"
            alt="IWS.LK Workforce Community"
            className="absolute inset-0 w-full h-full object-cover object-center"
          />

          {/* DARK TEAL / NAVY GRADIENT OVERLAY */}
          <div className="absolute inset-0 bg-gradient-to-t from-[#082e3a] via-[#0F566B]/85 to-[#0F566B]/50" />

          {/* BRAND STORY & BENEFIT ITEMS */}
          <div className="relative z-10 space-y-8 max-w-md">
            <div className="space-y-3">
              <span className="text-[11px] font-extrabold tracking-widest text-sky-300 uppercase px-3 py-1 bg-white/10 rounded-full backdrop-blur border border-white/10 inline-block">
                Trusted Services Network
              </span>
              <h2 className="text-2xl sm:text-3xl font-extrabold leading-snug">
                Connect with trusted local professionals.
              </h2>
              <p className="text-xs sm:text-sm text-slate-200 leading-relaxed font-medium">
                Find reliable services. Build your career. Grow with responsible AI.
              </p>
            </div>

            {/* 3 COMPACT BENEFIT ITEMS */}
            <div className="space-y-4 pt-2">
              <div className="p-4 bg-white/10 backdrop-blur rounded-2xl border border-white/10 flex items-start gap-3.5">
                <div className="p-2 rounded-xl bg-sky-400/20 text-sky-300 flex-shrink-0">
                  <ShieldCheck className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-xs font-extrabold">{t("benefit1Title")}</h3>
                  <p className="text-[11px] text-slate-200 mt-0.5">{t("benefit1Desc")}</p>
                </div>
              </div>

              <div className="p-4 bg-white/10 backdrop-blur rounded-2xl border border-white/10 flex items-start gap-3.5">
                <div className="p-2 rounded-xl bg-emerald-400/20 text-emerald-300 flex-shrink-0">
                  <Globe className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-xs font-extrabold">{t("benefit2Title")}</h3>
                  <p className="text-[11px] text-slate-200 mt-0.5">{t("benefit2Desc")}</p>
                </div>
              </div>

              <div className="p-4 bg-white/10 backdrop-blur rounded-2xl border border-white/10 flex items-start gap-3.5">
                <div className="p-2 rounded-xl bg-amber-400/20 text-amber-300 flex-shrink-0">
                  <Sparkles className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-xs font-extrabold">{t("benefit3Title")}</h3>
                  <p className="text-[11px] text-slate-200 mt-0.5">{t("benefit3Desc")}</p>
                </div>
              </div>
            </div>
          </div>
        </div>

      </main>

    </div>
  );
}