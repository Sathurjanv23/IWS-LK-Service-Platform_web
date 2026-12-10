import { useState, useEffect } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  Mail,
  Lock,
  Eye,
  EyeOff,
  Sparkles,
  ShieldCheck,
  Globe,
  HelpCircle,
  AlertCircle,
  CheckCircle2,
  RefreshCw,
  Send,
  ChevronDown,
  ArrowRight,
} from "lucide-react";
import {
  loginUser,
  sendMagicLink,
  exchangeOAuthCode,
  resendOtp,
  getGoogleAuthUrl,
} from "../services/api";
import { API_BASE_URL } from "../config/env";
import { useLanguage } from "../context/useLanguage";
import { useAuth } from "../context/useAuth";
import { AUTH_STATES, getDashboardPath } from "../context/authStateHelpers";
import MfaChallengePanel from "../components/auth/MfaChallengePanel";
import PasskeyLoginButton from "../components/auth/PasskeyLoginButton";

const LANGUAGE_LABELS = {
  en: "English",
  ta: "தமிழ்",
  si: "සිංහල",
};

export default function Login() {
  const navigate = useNavigate();
  const { t, language, setLanguage } = useLanguage();
  const { status, statusMessage, mfaChallenge, applyAuthPayload, clearSession } = useAuth();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [rememberMe, setRememberMe] = useState(true);
  const [showPassword, setShowPassword] = useState(false);

  const [loading, setLoading] = useState(false);
  const [magicLoading, setMagicLoading] = useState(false);
  const [googleLoading, setGoogleLoading] = useState(false);
  const [resendLoading, setResendLoading] = useState(false);

  const [errorType, setErrorType] = useState(null); // 'INVALID_CREDENTIALS', 'UNVERIFIED', 'LOCKED', 'OFFLINE', 'GENERIC'
  const [customError, setCustomError] = useState("");
  const [toastMessage, setToastMessage] = useState("");
  const [langMenuOpen, setLangMenuOpen] = useState(false);

  const showToast = (msg) => {
    setToastMessage(msg);
    setTimeout(() => setToastMessage(""), 5000);
  };

  const validateEmail = (val) => {
    return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(val.trim().toLowerCase());
  };

  const clearAuthStorage = () => {
    clearSession(AUTH_STATES.EXPIRED, "", false);
  };

  const saveAuth = (payload) => {
    applyAuthPayload(payload);
  };

  const redirectByRole = (user) => {
    navigate(getDashboardPath(user), { replace: true });
  };

  // Handle Google OAuth single-use ?oauth_code= exchange & structured redirect notices
  useEffect(() => {
    const searchParams = new URLSearchParams(window.location.search);
    const oauthCode = searchParams.get("oauth_code");
    const oauthLink = searchParams.get("oauth_link");
    const errorFromUrl = searchParams.get("error");

    if (errorFromUrl) {
      window.history.replaceState({}, document.title, "/login");
      const timer = setTimeout(() => {
        if (errorFromUrl === "google_oauth_cancelled") {
          showToast(t("oauthCancelledAlert"));
        } else if (errorFromUrl === "account_suspended") {
          setErrorType("GENERIC");
          setCustomError(t("oauthSuspendedAlert"));
        } else if (errorFromUrl === "oauth_admin_blocked") {
          setErrorType("GENERIC");
          setCustomError(t("oauthAdminBlockedAlert"));
        } else if (errorFromUrl === "oauth_link_required") {
          setErrorType("GENERIC");
          setCustomError(t("oauthLinkRequiredAlert"));
        } else {
          setErrorType("GENERIC");
          setCustomError(t("oauthExchangeFailedAlert"));
        }
      }, 0);
      return () => clearTimeout(timer);
    }

    if (oauthLink === "google_linked") {
      window.history.replaceState({}, document.title, "/login");
      const timer = setTimeout(() => showToast(t("oauthLinkedSuccess")), 0);
      return () => clearTimeout(timer);
    }

    async function completeOAuthExchange() {
      if (!oauthCode) return;
      window.history.replaceState({}, document.title, "/login");
      try {
        setLoading(true);
        clearAuthStorage();

        const exchanged = await exchangeOAuthCode(oauthCode);
        const nextState = applyAuthPayload(exchanged);
        if (nextState === AUTH_STATES.MFA_REQUIRED) {
          setErrorType("MFA_REQUIRED");
          setCustomError(t("mfaStepRequiredNotice"));
          return;
        }
        if (exchanged?.user) {
          showToast("Welcome to IWS.LK! Authentication successful.");
          redirectByRole(exchanged.user);
        }
      } catch (err) {
        console.error("OAuth code exchange error:", err);
        clearAuthStorage();
        setErrorType("GENERIC");
        setCustomError(err.message || t("oauthExchangeFailedAlert"));
      } finally {
        setLoading(false);
      }
    }

    void completeOAuthExchange();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Standard Email/Password Sign In
  const handleLogin = async (e) => {
    e.preventDefault();
    setErrorType(null);
    setCustomError("");

    const normalizedEmail = email.trim().toLowerCase();

    if (!normalizedEmail) {
      setErrorType("GENERIC");
      setCustomError("Please enter your email address.");
      return;
    }

    if (!validateEmail(normalizedEmail)) {
      setErrorType("GENERIC");
      setCustomError("Please enter a valid email address (e.g. name@example.com).");
      return;
    }

    if (!password) {
      setErrorType("GENERIC");
      setCustomError("Please enter your password.");
      return;
    }

    try {
      setLoading(true);
      clearAuthStorage();

      const res = await loginUser({ email: normalizedEmail, password });
      const nextState = saveAuth(res);

      if (nextState === AUTH_STATES.MFA_REQUIRED) {
        setErrorType("MFA_REQUIRED");
        setCustomError(t("mfaStepRequiredNotice"));
        return;
      }

      if (!res.user) {
        throw new Error("Login response incomplete.");
      }

      redirectByRole(res.user);
    } catch (err) {
      console.error("Login attempt failed:", err);
      clearAuthStorage();

      const msg = String(err.message || "").toLowerCase();

      if (err.status === 423 || err.status === 429 || msg.includes("locked") || msg.includes("too many")) {
        setErrorType("LOCKED");
        const waitHint = err.retryAfter ? ` (${err.retryAfter}s)` : "";
        setCustomError(`${err.message || t("accountLockedAlert")}${waitHint}`);
      } else if (msg.includes("verify your email") || msg.includes("unverified")) {
        setErrorType("UNVERIFIED");
      } else if (msg.includes("network") || msg.includes("reach the backend") || msg.includes("failed to fetch")) {
        setErrorType("OFFLINE");
      } else {
        setErrorType("INVALID_CREDENTIALS");
      }
    } finally {
      setLoading(false);
    }
  };

  // Magic Link Request
  const handleMagicLink = async () => {
    setErrorType(null);
    setCustomError("");

    const normalizedEmail = email.trim().toLowerCase();
    if (!normalizedEmail || !validateEmail(normalizedEmail)) {
      setErrorType("GENERIC");
      setCustomError("Please enter a valid email address in the field above to receive a magic link.");
      return;
    }

    try {
      setMagicLoading(true);
      const res = await sendMagicLink(normalizedEmail);
      showToast(res.message || "A secure magic login link has been sent to your email.");
    } catch (err) {
      console.error("Magic link error:", err);
      const msg = String(err.message || "").toLowerCase();
      if (msg.includes("verify your email")) {
        setErrorType("UNVERIFIED");
      } else {
        setErrorType("GENERIC");
        setCustomError(err.message || "Failed to send magic link.");
      }
    } finally {
      setMagicLoading(false);
    }
  };

  // Resend OTP / Email Verification
  const handleResendOtp = async () => {
    const normalizedEmail = email.trim().toLowerCase();
    if (!normalizedEmail) return;

    try {
      setResendLoading(true);
      await resendOtp(normalizedEmail);
      showToast("A new 6-digit verification code has been dispatched to your email.");
    } catch (err) {
      showToast(err.message || "Failed to resend verification code.");
    } finally {
      setResendLoading(false);
    }
  };

  // Google OAuth Live Action
  const handleGoogleLogin = async () => {
    try {
      setGoogleLoading(true);
      const res = await getGoogleAuthUrl();
      if (res?.url) {
        window.location.href = res.url;
      } else {
        window.location.href = `${API_BASE_URL}/auth/google/login`;
      }
    } catch (err) {
      console.error("Google login error:", err);
      window.location.href = `${API_BASE_URL}/auth/google/login`;
    } finally {
      setGoogleLoading(false);
    }
  };

  return (
    <div className="h-screen w-full flex flex-col font-sans overflow-hidden bg-white">

      {/* ── MINIMAL AUTHENTICATION HEADER (FULL WIDTH) ──────────────────── */}
      <header className="h-16 sm:h-[68px] w-full bg-white border-b border-slate-200/80 px-6 sm:px-10 flex items-center justify-between flex-shrink-0 z-30 shadow-sm">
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
                <ChevronDown className={`w-3 h-3 text-slate-400 transition ${langMenuOpen ? "rotate-180" : ""}`} />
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

      {/* ── TOAST NOTIFICATION ──────────────────────────────────────────── */}
      {toastMessage && (
        <div className="fixed top-20 right-4 z-50 max-w-md bg-slate-900 text-white text-xs font-bold p-4 rounded-2xl shadow-2xl flex items-center gap-3 animate-in slide-in-from-top-2 border border-slate-700">
          <CheckCircle2 className="w-5 h-5 text-emerald-400 flex-shrink-0" />
          <span>{toastMessage}</span>
        </div>
      )}

      {/* ── MAIN TWO-COLUMN FULL-SCREEN BODY ────────────────────────────── */}
      <main className="flex-1 w-full flex flex-col md:flex-row min-h-0 overflow-hidden">

        {/* LEFT COLUMN: AUTHENTICATION FORM (FULL HEIGHT SCROLLABLE) */}
        <div className="w-full md:w-[48%] lg:w-[44%] xl:w-[40%] h-full overflow-y-auto bg-white flex flex-col justify-center items-center px-6 sm:px-12 lg:px-16 py-8 border-r border-slate-100 flex-shrink-0">
          <div className="max-w-[420px] w-full space-y-5 my-auto">

            {/* CARD HEADING */}
            <div className="space-y-1.5">
              <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">
                {t("welcomeBack")}
              </h1>
              <p className="text-xs sm:text-sm text-slate-500">
                {t("signInWorkspace")}
              </p>
            </div>

            {/* INLINE ALERTS */}
            {errorType === "INVALID_CREDENTIALS" && (
              <div className="p-4 bg-rose-50 border border-rose-200 text-rose-800 text-xs font-semibold rounded-2xl space-y-1 animate-in fade-in">
                <div className="flex items-center gap-1.5 font-bold text-rose-900">
                  <AlertCircle className="w-4 h-4 text-rose-600 flex-shrink-0" />
                  <span>Authentication Failed</span>
                </div>
                <p>{t("invalidCredentialsAlert")}</p>
              </div>
            )}

            {errorType === "UNVERIFIED" && (
              <div className="p-4 bg-amber-50 border border-amber-200 text-amber-900 text-xs rounded-2xl space-y-2 animate-in fade-in">
                <div className="flex items-center gap-1.5 font-bold">
                  <AlertCircle className="w-4 h-4 text-amber-600 flex-shrink-0" />
                  <span>{t("emailNotVerifiedAlert")}</span>
                </div>
                <p className="text-slate-600">Please verify your email address to access your account.</p>
                <div className="flex flex-wrap items-center gap-2 pt-1">
                  <button
                    type="button"
                    onClick={() => navigate(`/verify-otp?email=${encodeURIComponent(email)}`)}
                    className="px-3.5 py-1.5 bg-[#0F566B] text-white font-bold rounded-xl text-[11px]"
                  >
                    {t("verifyEmailAction")}
                  </button>
                  <button
                    type="button"
                    disabled={resendLoading}
                    onClick={handleResendOtp}
                    className="px-3 py-1.5 bg-white border border-amber-300 font-bold text-slate-700 rounded-xl text-[11px] hover:bg-amber-100/50"
                  >
                    {resendLoading ? "Sending..." : t("resendVerification")}
                  </button>
                </div>
              </div>
            )}

            {errorType === "OFFLINE" && (
              <div className="p-4 bg-slate-100 border border-slate-300 text-slate-800 text-xs rounded-2xl space-y-2">
                <div className="flex items-center gap-1.5 font-bold text-slate-900">
                  <RefreshCw className="w-4 h-4 text-slate-600" />
                  <span>Connection Issue</span>
                </div>
                <p>{t("backendOfflineAlert")}</p>
                <button
                  type="button"
                  onClick={handleLogin}
                  className="px-3 py-1 bg-slate-800 text-white font-bold rounded-lg text-[11px]"
                >
                  Retry
                </button>
              </div>
            )}

            {errorType === "LOCKED" && (
              <div role="alert" className="p-4 bg-amber-50 border border-amber-200 text-amber-900 text-xs font-semibold rounded-2xl flex items-start gap-2.5">
                <AlertCircle className="w-4 h-4 text-amber-600 flex-shrink-0 mt-0.5" />
                <span>{customError || t("accountLockedAlert")}</span>
              </div>
            )}

            {errorType === "MFA_REQUIRED" && (
              <div role="status" className="p-4 bg-sky-50 border border-sky-200 text-sky-900 text-xs font-semibold rounded-2xl flex items-start gap-2.5">
                <ShieldCheck className="w-4 h-4 text-[#0F566B] flex-shrink-0 mt-0.5" />
                <span>{customError || t("mfaStepRequiredNotice")}</span>
              </div>
            )}

            {!errorType && status === AUTH_STATES.SUSPENDED && statusMessage && (
              <div role="alert" className="p-3.5 bg-rose-50 border border-rose-200 text-rose-800 text-xs font-semibold rounded-2xl flex items-center gap-2">
                <AlertCircle className="w-4 h-4 text-rose-600 flex-shrink-0" />
                <span>{statusMessage}</span>
              </div>
            )}

            {errorType === "GENERIC" && (
              <div className="p-3.5 bg-rose-50 border border-rose-200 text-rose-800 text-xs font-semibold rounded-2xl flex items-center gap-2">
                <AlertCircle className="w-4 h-4 text-rose-600 flex-shrink-0" />
                <span>{customError}</span>
              </div>
            )}

            {status === AUTH_STATES.MFA_REQUIRED && mfaChallenge ? (
              <MfaChallengePanel
                mfaChallenge={mfaChallenge}
                onAuthenticated={async (verifiedRes) => {
                  applyAuthPayload(verifiedRes);
                  if (verifiedRes?.user) {
                    redirectByRole(verifiedRes.user);
                  }
                }}
                onCancel={() => {
                  clearSession(AUTH_STATES.EXPIRED, "", false);
                  setErrorType(null);
                  setCustomError("");
                }}
              />
            ) : (
              <>
            {/* LOGIN FORM */}
            <form onSubmit={handleLogin} className="space-y-4 text-xs">

              {/* EMAIL */}
              <div>
                <label htmlFor="login-email" className="block font-bold text-slate-700 mb-1">
                  {t("emailAddress")}
                </label>
                <div className="relative">
                  <Mail className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                  <input
                    id="login-email"
                    type="email"
                    autoComplete="username"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="name@example.com"
                    required
                    className="w-full pl-10 pr-3.5 py-3 rounded-2xl border border-slate-200 text-xs font-semibold outline-none focus:border-[#0F566B] focus:ring-2 focus:ring-[#0F566B]/15 transition"
                  />
                </div>
              </div>

              {/* PASSWORD */}
              <div>
                <label htmlFor="login-password" className="block font-bold text-slate-700 mb-1">
                  {t("password")}
                </label>
                <div className="relative">
                  <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                  <input
                    id="login-password"
                    type={showPassword ? "text" : "password"}
                    autoComplete="current-password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="••••••••••••"
                    required
                    className="w-full pl-10 pr-10 py-3 rounded-2xl border border-slate-200 text-xs font-semibold outline-none focus:border-[#0F566B] focus:ring-2 focus:ring-[#0F566B]/15 transition"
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

              {/* REMEMBER ME + FORGOT PASSWORD */}
              <div className="flex items-center justify-between pt-1">
                <label className="flex items-center gap-2 cursor-pointer text-slate-600 text-xs font-medium">
                  <input
                    type="checkbox"
                    checked={rememberMe}
                    onChange={(e) => setRememberMe(e.target.checked)}
                    className="w-4 h-4 text-[#0F566B] rounded border-slate-300 focus:ring-[#0F566B]"
                  />
                  <span>{t("rememberMe")}</span>
                </label>
                <Link
                  to="/forgot-password"
                  className="text-xs font-bold text-[#0F566B] hover:underline"
                >
                  {t("forgotPassword")}
                </Link>
              </div>

              {/* SIGN IN BUTTON */}
              <div className="pt-2">
                <button
                  type="submit"
                  disabled={loading}
                  className="w-full flex items-center justify-center gap-2 py-3.5 px-4 bg-[#0F566B] hover:bg-[#0c4454] text-white text-xs font-extrabold rounded-2xl shadow-md shadow-[#0F566B]/20 transition disabled:opacity-50"
                >
                  {loading ? (
                    <>
                      <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
                      <span>{t("signingIn")}</span>
                    </>
                  ) : (
                    <>
                      <span>{t("signIn")}</span>
                      <ArrowRight className="w-4 h-4" />
                    </>
                  )}
                </button>
              </div>
            </form>

            {/* DIVIDER */}
            <div className="relative flex items-center justify-center pt-2">
              <div className="border-t border-slate-200 w-full" />
              <span className="bg-white px-3 text-[11px] text-slate-400 uppercase font-bold tracking-wider absolute">
                {t("orContinueWith")}
              </span>
            </div>

            {/* SOCIAL / MAGIC BUTTONS */}
            <div className="space-y-2.5 pt-2 text-xs">
              <button
                type="button"
                onClick={handleGoogleLogin}
                disabled={googleLoading}
                className="w-full py-3 px-4 border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 font-bold rounded-2xl flex items-center justify-center gap-2.5 transition disabled:opacity-50"
              >
                <svg className="w-4 h-4" viewBox="0 0 24 24">
                  <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" />
                  <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" />
                  <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.06H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.94l2.85-2.22.81-.63z" />
                  <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.06l3.66 2.84c.87-2.6 3.3-4.52 6.16-4.52z" />
                </svg>
                <span>{t("continueWithGoogle")}</span>
              </button>

              <PasskeyLoginButton
                email={email}
                label={t("signInWithPasskey")}
                onSuccess={async (verifiedRes) => {
                  setErrorType(null);
                  setCustomError("");
                  const nextState = applyAuthPayload(verifiedRes);
                  if (nextState === AUTH_STATES.AUTHENTICATED && verifiedRes?.user) {
                    redirectByRole(verifiedRes.user);
                  }
                }}
                onError={(msg) => {
                  setErrorType("GENERIC");
                  setCustomError(msg);
                }}
              />

              <button
                type="button"
                onClick={handleMagicLink}
                disabled={magicLoading}
                className="w-full py-3 px-4 border border-slate-200 bg-slate-50 hover:bg-slate-100 text-slate-700 font-bold rounded-2xl flex items-center justify-center gap-2 transition disabled:opacity-50"
              >
                <Sparkles className="w-4 h-4 text-[#167D95]" />
                <span>{magicLoading ? "Sending..." : t("emailMagicLink")}</span>
              </button>
            </div>
              </>
            )}

            {/* REGISTRATION LINK */}
            <div className="pt-2 text-center text-xs text-slate-600">
              <span>{t("newToPlatform")} </span>
              <Link to="/register" className="font-extrabold text-[#0F566B] hover:underline">
                {t("createAnAccount")}
              </Link>
            </div>

            {/* SECURITY FOOTNOTE */}
            <div className="pt-4 border-t border-slate-100 flex items-center justify-center gap-1.5 text-[11px] text-slate-400">
              <ShieldCheck className="w-3.5 h-3.5 text-emerald-600 flex-shrink-0" />
              <span>{t("securityNotice")}</span>
            </div>

          </div>
        </div>

        {/* RIGHT COLUMN: BRAND STORY VISUAL (56%) */}
        <div className="hidden md:flex flex-1 relative bg-[#0F566B] overflow-hidden items-end p-10 lg:p-14 text-white">
          {/* BACKGROUND IMAGE WITH HIGH QUALITY WORKFORCE VISUAL */}
          <img
            src="https://images.unsplash.com/photo-1621905251189-08b45d6a269e?w=1200&auto=format&fit=crop&q=80"
            alt="IWS.LK Skilled Service Professionals"
            className="absolute inset-0 w-full h-full object-cover object-center"
          />

          {/* DARK TEAL / NAVY GRADIENT OVERLAY */}
          <div className="absolute inset-0 bg-gradient-to-t from-[#082e3a] via-[#0F566B]/80 to-[#0F566B]/40" />

          {/* OVERLAY CONTENT */}
          <div className="relative z-10 space-y-6 max-w-lg">
            <div className="space-y-2">
              <span className="text-[11px] font-extrabold tracking-widest text-sky-300 uppercase px-3 py-1 bg-white/10 rounded-full backdrop-blur border border-white/10 inline-block">
                Sri Lanka Workforce Intelligence
              </span>
              <h2 className="text-2xl sm:text-3xl font-extrabold leading-snug">
                {t("heroTagline")}
              </h2>
              <p className="text-xs sm:text-sm text-slate-200 leading-relaxed font-medium">
                {t("heroSubtext")}
              </p>
            </div>

            {/* TRUST INDICATORS */}
            <div className="flex flex-wrap items-center gap-2 pt-2 text-xs font-bold text-white/90">
              <span className="px-3 py-1.5 bg-white/15 backdrop-blur rounded-xl border border-white/10 flex items-center gap-1.5">
                <Sparkles className="w-3.5 h-3.5 text-sky-300" />
                <span>{t("trustBadgeAi")}</span>
              </span>
              <span className="px-3 py-1.5 bg-white/15 backdrop-blur rounded-xl border border-white/10 flex items-center gap-1.5">
                <ShieldCheck className="w-3.5 h-3.5 text-emerald-300" />
                <span>{t("trustBadgeVerified")}</span>
              </span>
              <span className="px-3 py-1.5 bg-white/15 backdrop-blur rounded-xl border border-white/10 flex items-center gap-1.5">
                <Globe className="w-3.5 h-3.5 text-sky-300" />
                <span>{t("trustBadgeLanguages")}</span>
              </span>
            </div>
          </div>
        </div>

      </main>

    </div>
  );
}