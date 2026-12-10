import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { verifyMagicLink } from "../services/api";

function getDashboardPath(user) {
  if (!user || !user.role) return "/tasks";

  const role = String(user.role).toUpperCase();

  if (role === "ADMIN") return "/admin-dashboard";
  if (role === "CLIENT") return "/client-dashboard";
  if (role === "WORKER") return "/worker-dashboard";

  return "/tasks";
}

export default function MagicLogin() {
  const navigate = useNavigate();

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

        localStorage.setItem("token", res.token);
        localStorage.setItem("user", JSON.stringify(res.user));
        window.dispatchEvent(new Event("auth-changed"));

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
  }, [navigate]);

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