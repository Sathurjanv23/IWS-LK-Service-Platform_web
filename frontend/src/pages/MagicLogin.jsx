import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { verifyMagicLink } from "../services/api";
import { useAuth } from "../context/useAuth";
import { AUTH_STATES, getDashboardPath } from "../context/authStateHelpers";

export default function MagicLogin() {
  const navigate = useNavigate();
  const { applyAuthPayload } = useAuth();

  const [status, setStatus] = useState("loading"); // loading | success | error
  const [message, setMessage] = useState("Logging you in...");

  useEffect(() => {
    const token = new URLSearchParams(window.location.search).get("token");

    async function login() {
      try {
        if (!token) {
          throw new Error("Invalid or missing token");
        }

        const res = await verifyMagicLink(token);
        const nextState = applyAuthPayload(res);

        if (nextState === AUTH_STATES.MFA_REQUIRED) {
          setStatus("success");
          setMessage("Multi-factor verification required. Redirecting...");
          setTimeout(() => {
            navigate("/login", { replace: true });
          }, 800);
          return;
        }

        setStatus("success");
        setMessage("Login successful! Redirecting...");

        const redirectPath = getDashboardPath(res.user);

        setTimeout(() => {
          navigate(redirectPath, { replace: true });
        }, 1200);
      } catch (error) {
        console.error("Magic login error:", error);

        setStatus("error");
        setMessage(error.message || "Login failed. Please try again.");

        setTimeout(() => {
          navigate("/login", { replace: true });
        }, 2000);
      }
    }

    login();
  }, [applyAuthPayload, navigate]);

  return (
    <div className="flex min-h-[calc(100vh-72px)] items-center justify-center bg-slate-50">
      <div className="rounded-2xl bg-white px-8 py-6 shadow-lg text-center">

        {status === "loading" && (
          <div className="text-slate-600">
            ⏳ {message}
          </div>
        )}

        {status === "success" && (
          <div className="text-green-600 font-semibold">
            ✅ {message}
          </div>
        )}

        {status === "error" && (
          <div className="text-red-600 font-semibold">
            ❌ {message}
          </div>
        )}

      </div>
    </div>
  );
}