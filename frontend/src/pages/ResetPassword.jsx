import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { AlertCircle, CheckCircle2, Eye, EyeOff, Lock } from "lucide-react";
import { resetPassword } from "../services/api";
import { useLanguage } from "../context/useLanguage";
import { evaluatePasswordPolicy } from "../utils/passwordPolicy";

export default function ResetPassword() {
  const { t } = useLanguage();
  const [params] = useSearchParams();
  const navigate = useNavigate();

  const [resetToken] = useState(() => (params.get("token") || "").trim());
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");
  const [successMessage, setSuccessMessage] = useState("");

  useEffect(() => {
    // Scrub single-use recovery token from address bar & history immediately after capture.
    if (window.location.search.includes("token=")) {
      window.history.replaceState({}, document.title, window.location.pathname);
    }
  }, []);

  const policy = evaluatePasswordPolicy(password);

  const handleReset = async (e) => {
    e.preventDefault();
    setErrorMessage("");
    setSuccessMessage("");

    if (!resetToken) {
      setErrorMessage(
        t("invalidRecoveryToken") || "Missing or invalid password recovery token. Please request a new link."
      );
      return;
    }

    if (!policy.valid) {
      setErrorMessage(
        t("passwordStrengthRequirements") ||
          "Password must include at least 8 characters with uppercase, lowercase, number, and symbol."
      );
      return;
    }

    if (password !== confirmPassword) {
      setErrorMessage(t("passwordMismatchError") || "New password and confirmation do not match.");
      return;
    }

    try {
      setLoading(true);
      const res = await resetPassword(resetToken, password, confirmPassword);
      setSuccessMessage(
        res?.message ||
          t("passwordResetCompletedNotice") ||
          "Password reset successfully. Redirecting to sign in..."
      );
      setTimeout(() => {
        navigate("/login", { replace: true });
      }, 1600);
    } catch (err) {
      setErrorMessage(err?.message || "Password reset failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-[calc(100vh-72px)] items-center justify-center bg-slate-50 px-4 py-10">
      <div className="w-full max-w-md rounded-3xl bg-white p-7 sm:p-8 shadow-xl border border-slate-200/80 space-y-5">
        <div className="space-y-1">
          <h2 className="text-xl font-extrabold text-[#1F6E8C]">
            {t("resetPasswordTitle") || "Reset Password"}
          </h2>
          <p className="text-xs text-slate-500 font-medium">
            {t("resetPasswordSubtitle") ||
              "Choose a strong new password. All existing device sessions will be signed out."}
          </p>
        </div>

        {!resetToken && (
          <div className="flex items-start gap-2 rounded-2xl border border-amber-200 bg-amber-50 p-3 text-xs font-bold text-amber-800">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>
              {t("invalidRecoveryToken") ||
                "Missing or invalid password recovery token. Please request a new link."}
            </span>
          </div>
        )}

        {errorMessage && (
          <div className="flex items-start gap-2 rounded-2xl border border-rose-200 bg-rose-50 p-3 text-xs font-bold text-rose-700">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{errorMessage}</span>
          </div>
        )}

        {successMessage && (
          <div className="flex items-start gap-2 rounded-2xl border border-emerald-200 bg-emerald-50 p-3 text-xs font-bold text-emerald-800">
            <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{successMessage}</span>
          </div>
        )}

        <form onSubmit={handleReset} className="space-y-4">
          <div className="space-y-1.5">
            <label htmlFor="reset-password" className="block text-xs font-bold text-slate-700">
              {t("newPasswordLabel") || "New Password"}
            </label>
            <div className="relative">
              <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                id="reset-password"
                type={showPassword ? "text" : "password"}
                autoComplete="new-password"
                placeholder="Min 8 chars with uppercase, number & symbol"
                className="w-full rounded-2xl border border-slate-200 pl-10 pr-10 py-2.5 text-xs font-semibold outline-none focus:border-[#0F566B]"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
              <button
                type="button"
                aria-label="Toggle password visibility"
                onClick={() => setShowPassword((prev) => !prev)}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
              >
                {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              </button>
            </div>
            {password && (
              <ul className="pt-1 grid grid-cols-1 sm:grid-cols-2 gap-1 text-[10px] font-semibold">
                {policy.rules.map((r) => (
                  <li key={r.key} className={r.passed ? "text-emerald-700" : "text-slate-400"}>
                    {r.passed ? "✓" : "•"} {r.label}
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="space-y-1.5">
            <label htmlFor="reset-confirm-password" className="block text-xs font-bold text-slate-700">
              {t("confirmPasswordLabel") || "Confirm New Password"}
            </label>
            <div className="relative">
              <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                id="reset-confirm-password"
                type={showPassword ? "text" : "password"}
                autoComplete="new-password"
                placeholder={t("confirmPasswordLabel") || "Confirm New Password"}
                className="w-full rounded-2xl border border-slate-200 pl-10 pr-3.5 py-2.5 text-xs font-semibold outline-none focus:border-[#0F566B]"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                required
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={loading || !resetToken}
            className="w-full rounded-2xl bg-[#1F6E8C] hover:bg-[#0F566B] py-3 text-xs font-extrabold text-white transition disabled:opacity-50"
          >
            {loading ? t("resettingPassword") || "Resetting..." : t("resetPasswordTitle") || "Reset Password"}
          </button>
        </form>

        <div className="pt-2 border-t border-slate-100 text-center">
          <Link to="/forgot-password" className="text-xs font-bold text-[#0F566B] hover:underline">
            {t("requestNewResetLink") || "Request a new recovery link"}
          </Link>
        </div>
      </div>
    </div>
  );
}
