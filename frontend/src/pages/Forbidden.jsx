import { Link, useLocation, useNavigate } from "react-router-dom";
import { LayoutDashboard, ShieldAlert, ArrowLeft, Briefcase } from "lucide-react";
import { useAuth } from "../context/useAuth";
import { useLanguage } from "../context/useLanguage";
import {
  PERMISSIONS,
  resolveDashboardPathFromAuth,
} from "../utils/permissionHelpers";
import PermissionGate from "../components/auth/PermissionGate";

export default function Forbidden({ requiredPermission: propPermission = null }) {
  const location = useLocation();
  const navigate = useNavigate();
  const { t } = useLanguage();
  const { user, permissionSnapshot } = useAuth();

  const dashboardPath = resolveDashboardPathFromAuth({
    user,
    permissionSnapshot,
  });
  const requiredPermission =
    propPermission || location.state?.requiredPermission || null;

  return (
    <main
      data-testid="forbidden-page"
      className="min-h-[calc(100vh-70px)] bg-slate-50 flex items-center justify-center px-4 py-12"
    >
      <div className="max-w-lg w-full bg-white rounded-3xl border border-slate-200 shadow-sm p-8 text-center">
        <div className="mx-auto mb-5 w-16 h-16 rounded-2xl bg-rose-50 border border-rose-200 flex items-center justify-center text-rose-600">
          <ShieldAlert className="w-8 h-8" />
        </div>

        <p className="text-xs font-black uppercase tracking-widest text-rose-600 mb-2">
          HTTP 403
        </p>
        <h1 className="text-2xl font-black text-slate-900 mb-3">
          {t("accessDeniedTitle") || "Access Restricted"}
        </h1>
        <p className="text-sm text-slate-600 leading-relaxed mb-6">
          {t("accessDeniedSubtitle") ||
            "Your account does not have the required permission to open this area."}
        </p>

        {requiredPermission && (
          <div className="mb-6 inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-slate-100 border border-slate-200 text-xs font-mono text-slate-700">
            <span className="font-sans font-bold text-slate-500">
              {t("accessDeniedRequiredPermission") || "Required permission"}:
            </span>
            <span>{requiredPermission}</span>
          </div>
        )}

        <div className="flex flex-wrap items-center justify-center gap-3">
          <Link
            to={dashboardPath}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-[#0F566B] text-white text-sm font-bold hover:bg-[#0c4556] transition"
          >
            <LayoutDashboard className="w-4 h-4" />
            <span>
              {t("accessDeniedReturnDashboard") || "Return to Dashboard"}
            </span>
          </Link>

          <PermissionGate permission={PERMISSIONS.TASK_LIST} allowedRoles={["WORKER", "ADMIN"]}>
            <Link
              to="/tasks"
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-slate-100 text-slate-700 text-sm font-bold hover:bg-slate-200 transition"
            >
              <Briefcase className="w-4 h-4" />
              <span>
                {t("accessDeniedReturnTasks") || "Browse Available Tasks"}
              </span>
            </Link>
          </PermissionGate>

          <button
            type="button"
            onClick={() => navigate(-1)}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl border border-slate-200 text-slate-600 text-sm font-semibold hover:bg-slate-50 transition"
          >
            <ArrowLeft className="w-4 h-4" />
            <span>{t("back") || "Back"}</span>
          </button>
        </div>
      </div>
    </main>
  );
}
