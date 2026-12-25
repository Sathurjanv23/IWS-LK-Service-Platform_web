import { useState } from "react";
import { Link } from "react-router-dom";
import { AlertCircle, CheckCircle2, Mail } from "lucide-react";
import { sendResetLink } from "../services/api";
import { useLanguage } from "../context/useLanguage";

export default function ForgotPassword() {
  const { t } = useLanguage();
  const [email, setEmail] = useState("");
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");
  const [successMessage, setSuccessMessage] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMessage("");
    setSuccessMessage("");

    const trimmed = email.trim().toLowerCase();
    if (!trimmed) {
      setErrorMessage(t("emailRequiredError") || "Please enter your email address.");
      return;
    }

    try {
      setLoading(true);
      const res = await sendResetLink(trimmed);
      setSuccessMessage(
        res?.message ||
          t("resetLinkSentNotice") ||
          "If an account matches that email address, a password recovery link has been sent."
      );
    } catch (err) {
      setErrorMessage(err?.message || "Failed to send reset link.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-[calc(100vh-72px)] items-center justify-center bg-slate-50 px-4 py-10">
      <div className="w-full max-w-md rounded-3xl bg-white p-7 sm:p-8 shadow-xl border border-slate-200/80 space-y-5">
        <div className="space-y-1">
          <h2 className="text-xl font-extrabold text-[#1F6E8C]">
            {t("forgotPasswordTitle") || "Forgot Password"}
          </h2>
          <p className="text-xs text-slate-500 font-medium">
            {t("forgotPasswordSubtitle") ||
              "Enter the email address associated with your account to receive a single-use recovery link."}
          </p>
        </div>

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

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-1.5">
            <label htmlFor="forgot-email" className="block text-xs font-bold text-slate-700">
              {t("emailAddressLabel") || "Email Address"}
            </label>
            <div className="relative">
              <Mail className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                id="forgot-email"
                type="email"
                autoComplete="email"
                placeholder="name@example.com"
                className="w-full rounded-2xl border border-slate-200 pl-10 pr-3.5 py-2.5 text-xs font-semibold outline-none focus:border-[#0F566B]"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-2xl bg-[#1F6E8C] hover:bg-[#0F566B] py-3 text-xs font-extrabold text-white transition disabled:opacity-50"
          >
            {loading
              ? t("sendingResetLink") || "Sending..."
              : t("sendResetLinkBtn") || "Send Reset Link"}
          </button>
        </form>

        <div className="pt-2 border-t border-slate-100 text-center">
          <Link to="/login" className="text-xs font-bold text-[#0F566B] hover:underline">
            {t("backToLogin") || "Return to Sign In"}
          </Link>
        </div>
      </div>
    </div>
  );
}
