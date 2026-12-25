import { useEffect, useState } from "react";
import { useSearchParams, useNavigate, Link } from "react-router-dom";
import { ShieldCheck, Lock, Eye, EyeOff, AlertCircle, CheckCircle2 } from "lucide-react";
import { acceptAdminInvite } from "../services/api";
import { useLanguage } from "../context/useLanguage";
import { evaluatePasswordPolicy } from "../utils/passwordPolicy";

export default function AdminAcceptInvite() {
  const { t } = useLanguage();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const [token] = useState(() => (searchParams.get("token") || "").trim());

  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");
  const [successMessage, setSuccessMessage] = useState("");

  useEffect(() => {
    if (window.location.search.includes("token=")) {
      window.history.replaceState({}, document.title, window.location.pathname);
    }
  }, []);

  const policy = evaluatePasswordPolicy(password);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMessage("");

    if (!token) {
      setErrorMessage(t("invalidInviteToken") || "Missing or invalid invitation token.");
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
      setErrorMessage(t("passwordMismatchError") || "Passwords do not match.");
      return;
    }

    try {
      setLoading(true);
      const res = await acceptAdminInvite({ token, password });
      setSuccessMessage(res?.message || t("adminInviteActivated") || "Account activated! Redirecting to login...");
      setTimeout(() => {
        navigate("/admin/login", { replace: true });
      }, 2500);
    } catch (err) {
      setErrorMessage(err.message || "Failed to activate admin account.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-900 via-slate-800 to-[#0F566B] flex flex-col justify-center py-12 px-4 sm:px-6 lg:px-8 text-white">
      <div className="sm:mx-auto sm:w-full sm:max-w-md">
        <div className="text-center space-y-2">
          <div className="inline-flex items-center justify-center w-16 h-16 rounded-3xl bg-gradient-to-tr from-[#167D95] to-sky-400 text-white shadow-xl mb-2">
            <ShieldCheck className="w-8 h-8" />
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-white">
            Activate Admin Account
          </h1>
          <p className="text-xs sm:text-sm text-slate-300">
            Set a strong password to complete your administrator registration.
          </p>
        </div>

        <div className="mt-8 bg-white text-slate-900 py-8 px-6 sm:px-10 shadow-2xl rounded-3xl">
          {errorMessage && (
            <div className="mb-5 flex items-start gap-2.5 p-3.5 bg-rose-50 border border-rose-200 text-rose-800 text-xs font-bold rounded-2xl">
              <AlertCircle className="w-4 h-4 text-rose-600 flex-shrink-0 mt-0.5" />
              <span>{errorMessage}</span>
            </div>
          )}

          {successMessage && (
            <div className="mb-5 flex items-start gap-2.5 p-3.5 bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-bold rounded-2xl">
              <CheckCircle2 className="w-4 h-4 text-emerald-600 flex-shrink-0 mt-0.5" />
              <span>{successMessage}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4 text-xs">
            <div>
              <label className="block font-bold text-slate-700 mb-1">New Admin Password</label>
              <div className="relative">
                <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type={showPassword ? "text" : "password"}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="At least 8 chars, 1 uppercase, 1 number, 1 symbol"
                  required
                  className="w-full pl-10 pr-10 py-3 rounded-2xl border border-slate-200 text-xs font-semibold outline-none focus:border-[#0F566B]"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 p-1"
                >
                  {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
              {password && (
                <ul className="mt-2 grid grid-cols-1 sm:grid-cols-2 gap-1 text-[10px] font-semibold">
                  {policy.rules.map((r) => (
                    <li key={r.key} className={r.passed ? "text-emerald-700" : "text-slate-400"}>
                      {r.passed ? "✓" : "•"} {r.label}
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div>
              <label className="block font-bold text-slate-700 mb-1">Confirm Password</label>
              <div className="relative">
                <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type={showPassword ? "text" : "password"}
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  placeholder="Confirm password"
                  required
                  className="w-full pl-10 pr-3.5 py-3 rounded-2xl border border-slate-200 text-xs font-semibold outline-none focus:border-[#0F566B]"
                />
              </div>
            </div>

            <div className="pt-2">
              <button
                type="submit"
                disabled={loading}
                className="w-full py-3.5 px-4 bg-[#0F566B] hover:bg-[#0c4454] text-white text-xs font-extrabold rounded-2xl shadow-lg transition disabled:opacity-50"
              >
                {loading ? "Activating..." : "Activate & Join Admin Portal"}
              </button>
            </div>
          </form>

          <div className="mt-6 pt-4 border-t border-slate-100 text-center">
            <Link to="/admin/login" className="text-xs font-bold text-[#0F566B] hover:underline">
              Return to Admin Login
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
