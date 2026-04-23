import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { verifyMagicLink } from "../services/api";

export default function MagicLogin() {
  const navigate = useNavigate();

  useEffect(() => {
    const token = new URLSearchParams(window.location.search).get("token");

    async function login() {
      const res = await verifyMagicLink(token);

      localStorage.setItem("token", res.token);
      localStorage.setItem("user", JSON.stringify(res.user));

      navigate("/tasks");
    }

    login();
  }, []);

  return <div>Logging you in...</div>;
}