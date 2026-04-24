import { useState } from "react";
import { useNavigate, useSearchParams, Link } from "react-router-dom";
import { verifyOtp, resendOtp } from "../services/api";

export default function VerifyOtp() {
  const [params] = useSearchParams();
  const navigate = useNavigate();

  const emailFromUrl = params.get("email") || "";

  const [email, setEmail] = useState(emailFromUrl);
  const [otp, setOtp] = useState("");
  const [loading, setLoading] = useState(false);
  const [resending, setResending] = useState(false);

  const handleVerify = async (e) => {
    e.preventDefault();

    if (!email.trim()) {
      alert("Email is required");
      return;
    }

    if (!/^[0-9]{6}$/.test(otp.trim())) {
      alert("OTP must be 6 digits");
      return;
    }

    try {
      setLoading(true);
      const res = await verifyOtp(email.trim().toLowerCase(), otp.trim());
      alert(res.message || "Email verified successfully");
      navigate("/login", { replace: true });
    } catch (error) {
      alert(error.message || "OTP verification failed");
    } finally {
      setLoading(false);
    }
  };

  const handleResend = async () => {
    if (!email.trim()) {
      alert("Email is required");
      return;
    }

    try {
      setResending(true);
      const res = await resendOtp(email.trim().toLowerCase());
      alert(res.message || "New OTP sent successfully");
    } catch (error) {
      alert(error.message || "Resend OTP failed");
    } finally {
      setResending(false);
    }
  };

  return (
    <div className="flex min-h-[calc(100vh-72px)] items-center justify-center bg-slate-50 px-4">
      <div className="w-full max-w-md rounded-3xl bg-white p-8 shadow-xl">
        <div className="mb-6 text-center">
          <div className="mx-auto mb-4 flex h-16 w-16 items-center justify-center rounded-full bg-[#1F6E8C] text-xl font-bold text-white">
            OTP
          </div>
          <h1 className="text-3xl font-bold text-[#1F6E8C]">
            Verify Email
          </h1>
          <p className="mt-2 text-sm text-slate-500">
            Enter the 6-digit OTP sent to your email.
          </p>
        </div>

        <form onSubmit={handleVerify} className="space-y-4">
          <input
            type="email"
            value={email}
            placeholder="Email address"
            onChange={(e) => setEmail(e.target.value)}
            className="w-full rounded-xl border px-4 py-3 outline-none focus:border-[#1F6E8C]"
            required
          />

          <input
            type="text"
            value={otp}
            placeholder="Enter OTP"
            maxLength={6}
            onChange={(e) => setOtp(e.target.value.replace(/\D/g, ""))}
            className="w-full rounded-xl border px-4 py-3 text-center text-xl tracking-[0.4em] outline-none focus:border-[#1F6E8C]"
            required
          />

          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-xl bg-[#1F6E8C] py-3 font-bold text-white disabled:opacity-70"
          >
            {loading ? "Verifying..." : "Verify OTP"}
          </button>

          <button
            type="button"
            onClick={handleResend}
            disabled={resending}
            className="w-full rounded-xl border py-3 font-semibold text-[#1F6E8C] disabled:opacity-70"
          >
            {resending ? "Sending..." : "Resend OTP"}
          </button>
        </form>

        <p className="mt-5 text-center text-sm text-slate-600">
          Already verified?{" "}
          <Link to="/login" className="font-bold text-[#1F6E8C]">
            Login
          </Link>
        </p>
      </div>
    </div>
  );
}