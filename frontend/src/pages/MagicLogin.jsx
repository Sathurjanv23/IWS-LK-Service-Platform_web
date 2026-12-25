import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { verifyMagicLink } from "../services/api";
import { useAuth } from "../context/useAuth";
import { useLanguage } from "../context/useLanguage";
import { AUTH_STATES, getDashboardPath } from "../context/authStateHelpers";

export default function MagicLogin() {
  const navigate = useNavigate();
  const { applyAuthPayload } = useAuth();
  const { t } = useLanguage();
  const initialTokenRef = useRef(
    new URLSearchParams(window.location.search).get("token") || ""
  );

  const [status, setStatus] = useState("loading"); // loading | success | error
  const [message, setMessage] = useState(
    t("magicLoggingIn") || "Verifying your single-use sign-in link..."
  );

  useEffect(() => {
    if (window.location.search.includes("token=")) {
      window.history.replaceState({}, document.title, window.location.pathname);
    }

    const token = initialTokenRef.current.trim();
    let active = true;
    let redirectTimer = null;

    const timer = setTimeout(async () => {
      try {
        if (!token) {
          throw new Error(t("magicLinkMissing") || "Invalid or missing sign-in token.");
        }

        const res = await verifyMagicLink(token);
        if (!active) return;

        const nextState = applyAuthPayload(res);
        if (nextState === AUTH_STATES.MFA_REQUIRED) {
          setStatus("success");
          setMessage(t("mfaStepRequiredNotice") || "Multi-factor verification required. Redirecting...");
          redirectTimer = setTimeout(() => {
            navigate("/login", { replace: true });
          }, 800);
          return;
        }

        setStatus("success");
        setMessage(t("magicLoginSuccess") || "Sign-in verified! Redirecting...");
        const redirectPath = getDashboardPath(res.user);
        redirectTimer = setTimeout(() => {
          navigate(redirectPath, { replace: true });
        }, 900);
      } catch (error) {
        if (!active) return;
        setStatus("error");
        setMessage(error?.message || "Magic sign-in failed. Please try again.");
      }
    }, 0);

    return () => {
      active = false;
      clearTimeout(timer);
      if (redirectTimer) clearTimeout(redirectTimer);
    };
  }, [applyAuthPayload, navigate, t]);

  return (
    <div className="flex min-h-[calc(100vh-72px)] items-center justify-center bg-slate-50 px-4">
      <div className="w-full max-w-md rounded-3xl bg-white px-8 py-7 shadow-xl border border-slate-200/80 text-center space-y-4">
        {status === "loading" && (
          <div className="text-sm font-semibold text-slate-600">{message}</div>
        )}
        {status === "success" && (
          <div className="text-sm font-bold text-emerald-700">{message}</div>
        )}
        {status === "error" && (
          <div className="space-y-3">
            <div className="text-sm font-bold text-rose-700">{message}</div>
            <Link
              to="/login"
              className="inline-block text-xs font-extrabold text-[#0F566B] hover:underline"
            >
              {t("backToLogin") || "Return to Sign In"}
            </Link>
          </div>
        )}
      </div>
    </div>
  );
}
