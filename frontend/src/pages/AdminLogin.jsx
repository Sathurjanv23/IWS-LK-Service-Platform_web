import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  ShieldCheck,
  Lock,
  Mail,
  Eye,
  EyeOff,
  Sparkles,
  AlertCircle,
  ArrowLeft,
  Globe,
  CheckCircle2,
} from "lucide-react";
import { adminLogin } from "../services/api";
import { useLanguage } from "../context/useLanguage";
import { useAuth } from "../context/useAuth";
import { AUTH_STATES } from "../context/authStateHelpers";
import MfaChallengePanel from "../components/auth/MfaChallengePanel";

const LANGUAGE_LABELS = {
  en: "English",
  ta: "தமிழ்",
  si: "සිංහල",
};

export default function AdminLogin() {
  const navigate = useNavigate();
  const { t, language, setLanguage } = useLanguage();
  const { status, mfaChallenge, applyAuthPayload, clearSession } = useAuth();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMessage("");

    const normalizedEmail = email.trim().toLowerCase();
    if (!normalizedEmail || !password) {
      setErrorMessage("Please enter both administrative email and password.");
      return;
    }

    try {
      setLoading(true);
      const res = await adminLogin({ email: normalizedEmail, password });
      const nextState = applyAuthPayload(res);

      if (nextState === AUTH_STATES.MFA_REQUIRED) {
        setErrorMessage(t("mfaStepRequiredNotice"));
        return;
      }

      if (!res.user) {
        throw new Error("Invalid authentication response received.");
      }

      navigate("/admin-dashboard", { replace: true });
    } catch (err) {
      console.error("Admin login error:", err);
      const waitHint = err.retryAfter ? ` (${err.retryAfter}s)` : "";
      if (err.status === 423 || err.status === 429) {
        setErrorMessage(`${err.message || t("accountTemporarilyLocked")}${waitHint}`);
      } else {
        setErrorMessage(err.message || t("invalidAdminCredentials"));
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-900 via-slate-800 to-[#0F566B] flex flex-col justify-center py-12 px-4 sm:px-6 lg:px-8 text-white relative">

      {/* TOP CONTROLS: BACK TO SITE & LANGUAGE */}
      <div className="absolute top-6 left-6 right-6 flex items-center justify-between">
        <Link
          to="/login"
          className="flex items-center gap-1.5 text-xs font-bold text-slate-300 hover:text-white transition bg-white/10 hover:bg-white/15 px-3.5 py-2 rounded-xl backdrop-blur border border-white/10"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>{t("backToMainSite") || "Back to Main Site"}</span>
        </Link>

        <div className="flex items-center gap-1 bg-white/10 backdrop-blur p-1 rounded-xl border border-white/10">
          <Globe className="w-3.5 h-3.5 text-sky-300 ml-1.5" />
          {Object.entries(LANGUAGE_LABELS).map(([code, name]) => (
            <button
              key={code}
              onClick={() => setLanguage(code)}
              className={`px-2.5 py-1 text-xs font-bold rounded-lg transition ${
                language === code
                  ? "bg-white text-slate-900 shadow-sm"
                  : "text-white/80 hover:text-white"
              }`}
            >
              {name}
            </button>
          ))}
        </div>
      </div>

      {/* LOGIN CONTAINER CARD */}
      <div className="sm:mx-auto sm:w-full sm:max-w-md">
        <div className="text-center space-y-2">
          <div className="inline-flex items-center justify-center w-16 h-16 rounded-3xl bg-gradient-to-tr from-[#167D95] to-sky-400 text-white shadow-xl shadow-sky-900/30 mb-2 ring-8 ring-white/5">
            <ShieldCheck className="w-8 h-8" />
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-white">
            IWS.LK <span className="text-sky-300">Admin Portal</span>
          </h1>
          <p className="text-xs sm:text-sm text-slate-300">
            {t("secureAdminAccess") || "Secure administrative access & management"}
          </p>
        </div>

        <div className="mt-8 bg-white text-slate-900 py-8 px-6 sm:px-10 shadow-2xl rounded-3xl border border-slate-100/20">

          {errorMessage && (
            <div className="mb-5 flex items-start gap-2.5 p-3.5 bg-rose-50 border border-rose-200 text-rose-800 text-xs font-bold rounded-2xl animate-in fade-in">
              <AlertCircle className="w-4 h-4 text-rose-600 flex-shrink-0 mt-0.5" />
              <span>{errorMessage}</span>
            </div>
          )}

          {status === AUTH_STATES.MFA_REQUIRED && mfaChallenge ? (
            <MfaChallengePanel
              mfaChallenge={mfaChallenge}
              dark
              onAuthenticated={async (verifiedRes) => {
                applyAuthPayload(verifiedRes);
                if (verifiedRes?.user) {
                  navigate("/admin-dashboard", { replace: true });
                }
              }}
              onCancel={() => {
                clearSession(AUTH_STATES.EXPIRED, "", false);
                setErrorMessage("");
              }}
            />
          ) : (
          <form onSubmit={handleSubmit} className="space-y-4 text-xs">
            {/* EMAIL */}
            <div>
              <label htmlFor="admin-email" className="block font-bold text-slate-700 mb-1">
                {t("email") || "Admin Email Address"}
              </label>
              <div className="relative">
                <Mail className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  id="admin-email"
                  type="email"
                  autoComplete="username"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="admin@iws.lk"
                  required
                  className="w-full pl-10 pr-3.5 py-3 rounded-2xl border border-slate-200 text-xs font-semibold outline-none focus:border-[#0F566B] focus:ring-2 focus:ring-[#0F566B]/20 transition"
                />
              </div>
            </div>

            {/* PASSWORD */}
            <div>
              <div className="flex items-center justify-between mb-1">
                <label htmlFor="admin-password" className="font-bold text-slate-700">
                  {t("password") || "Password"}
                </label>
                <Link
                  to="/forgot-password"
                  className="text-[11px] font-bold text-[#0F566B] hover:underline"
                >
                  {t("forgotPassword") || "Forgot Password?"}
                </Link>
              </div>
              <div className="relative">
                <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  id="admin-password"
                  type={showPassword ? "text" : "password"}
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••••••"
                  required
                  className="w-full pl-10 pr-10 py-3 rounded-2xl border border-slate-200 text-xs font-semibold outline-none focus:border-[#0F566B] focus:ring-2 focus:ring-[#0F566B]/20 transition"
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
            </div>

            {/* SIGN IN BUTTON */}
            <div className="pt-2">
              <button
                type="submit"
                disabled={loading}
                className="w-full flex items-center justify-center gap-2 py-3.5 px-4 bg-[#0F566B] hover:bg-[#0c4454] text-white text-xs font-extrabold rounded-2xl shadow-lg shadow-[#0F566B]/25 transition disabled:opacity-50"
              >
                {loading ? (
                  <>
                    <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
                    <span>{t("signingIn") || "Authenticating..."}</span>
                  </>
                ) : (
                  <>
                    <ShieldCheck className="w-4 h-4" />
                    <span>{t("login") || "Sign In to Admin Portal"}</span>
                  </>
                )}
              </button>
            </div>
          </form>
          )}

          {/* NOTICE FOOTER */}
          <div className="mt-6 pt-4 border-t border-slate-100 text-center text-[11px] text-slate-400">
            <p>Access is restricted to authorized administrative personnel.</p>
            <p className="mt-0.5">All login attempts and activities are monitored and audited.</p>
          </div>

        </div>
      </div>
    </div>
  );
}
