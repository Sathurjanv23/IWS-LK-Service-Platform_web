import { useEffect, useState } from "react";
import { useNavigate, useSearchParams, Link } from "react-router-dom";
import { verifyOtp, resendOtp } from "../services/api";
import { useLanguage } from "../context/useLanguage";
import { useAuth } from "../context/useAuth";

export default function VerifyOtp() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const { t } = useLanguage();
  const { pendingEmail } = useAuth();

  const rawEmail = params.get("email") || "";
  const initialEmail = (rawEmail ? decodeURIComponent(rawEmail) : pendingEmail || "").trim();

  const [email, setEmail] = useState(initialEmail);
  const [otp, setOtp] = useState("");
  const [loading, setLoading] = useState(false);
  const [resending, setResending] = useState(false);
  const [cooldown, setCooldown] = useState(0);
  const [status, setStatus] = useState({ type: "", message: "" });

  useEffect(() => {
    if (cooldown <= 0) return undefined;
    const timer = window.setInterval(() => setCooldown((value) => Math.max(0, value - 1)), 1000);
    return () => window.clearInterval(timer);
  }, [cooldown]);

  const handleVerify = async (e) => {
    if (e) e.preventDefault();
    setStatus({ type: "", message: "" });

    const cleanEmail = email.trim().toLowerCase();
    const cleanOtp = otp.trim();

    if (!cleanEmail) {
      setStatus({ type: "error", message: "Email address is required." });
      return;
    }

    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(cleanEmail)) {
      setStatus({ type: "error", message: "Please enter a valid email address." });
      return;
    }

    if (!/^[0-9]{6}$/.test(cleanOtp)) {
      setStatus({ type: "error", message: "Please enter the complete 6-digit OTP code." });
      return;
    }

    try {
      setLoading(true);
      const res = await verifyOtp(cleanEmail, cleanOtp);
      setStatus({
        type: "success",
        message: res?.message || "Email verified successfully! Redirecting to login...",
      });
      setTimeout(() => {
        navigate("/login", { replace: true });
      }, 1500);
    } catch (error) {
      setStatus({
        type: "error",
        message: error?.message || "OTP verification failed. Please check the code and try again.",
      });
    } finally {
      setLoading(false);
    }
  };

  const handleResend = async () => {
    setStatus({ type: "", message: "" });
    const cleanEmail = email.trim().toLowerCase();

    if (!cleanEmail) {
      setStatus({ type: "error", message: "Email address is required to resend OTP." });
      return;
    }

    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(cleanEmail)) {
      setStatus({ type: "error", message: "Please enter a valid email address." });
      return;
    }

    try {
      setResending(true);
      const res = await resendOtp(cleanEmail);
      setStatus({
        type: "success",
        message: res?.message || "A new 6-digit OTP has been sent to your email.",
      });
      setCooldown(60);
    } catch (error) {
      const waitSeconds = Number(error?.retryAfter || 0);
      if (waitSeconds > 0) {
        setCooldown(waitSeconds);
      }
      setStatus({
        type: "error",
        message: error?.message || "Failed to resend OTP. Please try again later.",
      });
    } finally {
      setResending(false);
    }
  };

  return (
    <div className="flex min-h-[calc(100vh-72px)] items-center justify-center bg-slate-50 px-4 py-8">
      <div className="w-full max-w-md rounded-3xl bg-white p-8 shadow-xl">
        <div className="mb-6 text-center">
          <div className="mx-auto mb-4 flex h-16 w-16 items-center justify-center rounded-full bg-[#1F6E8C] text-xl font-bold text-white shadow-md">
            OTP
          </div>
          <h1 className="text-3xl font-bold text-[#1F6E8C]">
            {t("verifyOtpTitle")}
          </h1>
          <p className="mt-2 text-sm text-slate-500">
            {t("verifyOtpSubtitle")}
          </p>
        </div>

        <form onSubmit={handleVerify} className="space-y-4">
          {status.message && (
            <div
              role="alert"
              className={`rounded-xl px-4 py-3 text-sm font-medium ${
                status.type === "success"
                  ? "bg-emerald-50 text-emerald-800 border border-emerald-200"
                  : "bg-red-50 text-red-800 border border-red-200"
              }`}
            >
              {status.message}
            </div>
          )}

          <div>
            <label className="block mb-1 text-xs font-semibold text-slate-600">{t("emailAddress")}</label>
            <input
              type="email"
              value={email}
              placeholder="name@example.com"
              onChange={(e) => setEmail(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-4 py-3 outline-none focus:border-[#1F6E8C] transition"
              required
              disabled={loading}
            />
          </div>

          <div>
            <label className="block mb-1 text-xs font-semibold text-slate-600">6-Digit Code</label>
            <input
              type="text"
              inputMode="numeric"
              pattern="[0-9]*"
              value={otp}
              placeholder="• • • • • •"
              maxLength={6}
              onChange={(e) => setOtp(e.target.value.replace(/\D/g, ""))}
              className="w-full rounded-xl border border-slate-300 px-4 py-3 text-center text-2xl font-mono tracking-[0.35em] outline-none focus:border-[#1F6E8C] transition"
              required
              disabled={loading}
              autoComplete="one-time-code"
            />
          </div>

          <button
            type="submit"
            disabled={loading || resending || otp.trim().length !== 6}
            className="w-full rounded-xl bg-[#1F6E8C] py-3 font-bold text-white shadow transition hover:opacity-95 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {loading ? "Verifying..." : t("verifyEmail")}
          </button>

          <button
            type="button"
            onClick={handleResend}
            disabled={resending || loading || cooldown > 0}
            className="w-full rounded-xl border border-[#1F6E8C] py-3 font-semibold text-[#1F6E8C] transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {resending
              ? "Sending New OTP..."
              : cooldown > 0
              ? `${t("resendOtpCooldown")} ${cooldown}s`
              : t("resendVerification")}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-slate-600">
          {t("alreadyAccount")}{" "}
          <Link to="/login" className="font-bold text-[#1F6E8C] hover:underline">
            {t("signIn")}
          </Link>
        </p>
      </div>
    </div>
  );
}
