import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Sparkles,
  PlusCircle,
  Clock,
  CheckCircle2,
  AlertTriangle,
  UserCheck,
  Star,
  Building2,
  MapPin,
  ShieldCheck,
  ArrowRight,
} from "lucide-react";
import { useLanguage } from "../context/useLanguage";
import { useAuth } from "../context/useAuth";
import {
  buildOrganizationLookupMap,
  resolveTenantBadge,
} from "../utils/organizationHelpers";
import {
  getClientDashboard,
  getClientTasks,
  getTopWorkers,
} from "../services/api";

export default function ClientDashboard() {
  const navigate = useNavigate();
  const { t } = useLanguage();
  const { user, workspace } = useAuth();
  const activeOrg = workspace?.mode === "organization" ? workspace?.activeOrganization : null;
  const orgLookupMap = buildOrganizationLookupMap(workspace?.organizations);

  const [loading, setLoading] = useState(true);
  const [stats, setStats] = useState({
    tasksPosted: 0,
    openTasks: 0,
    assignedTasks: 0,
    pendingApplications: 0,
    completedTasks: 0,
  });
  const [tasks, setTasks] = useState([]);
  const [workers, setWorkers] = useState([]);

  useEffect(() => {
    let isMounted = true;

    async function fetchData() {
      try {
        setLoading(true);

        const [dashboardRes, tasksRes, workersRes] = await Promise.allSettled([
          getClientDashboard(),
          getClientTasks(),
          getTopWorkers(),
        ]);

        if (!isMounted) return;

        if (dashboardRes.status === "fulfilled" && dashboardRes.value) {
          setStats(dashboardRes.value.stats || {});
        }

        if (tasksRes.status === "fulfilled" && tasksRes.value) {
          const raw = tasksRes.value;
          setTasks(Array.isArray(raw) ? raw : Array.isArray(raw?.tasks) ? raw.tasks : []);
        } else {
          setTasks([]);
        }

        if (workersRes.status === "fulfilled" && workersRes.value) {
          const raw = workersRes.value;
          setWorkers(Array.isArray(raw) ? raw : Array.isArray(raw?.workers) ? raw.workers : []);
        } else {
          setWorkers([]);
        }
      } catch (error) {
        console.error("Client dashboard error:", error);
      } finally {
        if (isMounted) setLoading(false);
      }
    }

    fetchData();

    return () => {
      isMounted = false;
    };
  }, []);

  if (loading) {
    return (
      <div className="flex h-[calc(100vh-72px)] items-center justify-center bg-slate-50">
        <div className="flex flex-col items-center gap-3">
          <div className="w-10 h-10 border-4 border-[#1F6E8C] border-t-transparent rounded-full animate-spin" />
          <p className="text-sm font-semibold text-slate-600">{t("loading")}</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-[calc(100vh-72px)] bg-slate-50 p-4 sm:p-6 lg:p-8">
      <div className="mx-auto max-w-7xl space-y-6 sm:space-y-8">

        {/* WELCOME HEADER & EMERGENCY BUTTON */}
        <div className="rounded-3xl bg-white p-6 sm:p-8 shadow-sm border border-slate-100 flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <span className="text-xs bg-blue-50 text-[#1F6E8C] font-bold px-3 py-1 rounded-full border border-blue-100">
                {t("client")}
              </span>
              {activeOrg && (
                <span className="inline-flex items-center gap-1 text-xs bg-sky-50 text-[#0F566B] font-bold px-3 py-1 rounded-full border border-sky-200">
                  <Building2 className="w-3.5 h-3.5" />
                  <span>{activeOrg.display_name}</span>
                </span>
              )}
              <span className="text-xs text-slate-400">• Sri Lanka Local Services</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 mt-2">
              {t("welcomeBack")} {user?.name || user?.first_name || "Client"} 👋
            </h1>
            <p className="text-sm text-slate-500 mt-1">
              Manage your tasks, track verified technicians, and get AI price recommendations.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <button
              onClick={() => navigate("/emergency-help")}
              className="flex items-center gap-2 rounded-2xl bg-rose-50 border border-rose-200 px-5 py-3 text-xs sm:text-sm font-extrabold text-rose-700 hover:bg-rose-100 transition shadow-sm"
            >
              <AlertTriangle className="w-4 h-4 text-rose-600" />
              <span>{t("emergencyHelp")}</span>
            </button>
            <button
              onClick={() => navigate("/post-task")}
              className="flex items-center gap-2 rounded-2xl bg-[#1F6E8C] px-5 py-3 text-xs sm:text-sm font-bold text-white shadow-md hover:bg-[#195a73] transition"
            >
              <PlusCircle className="w-4 h-4" />
              <span>{t("postNewTask")}</span>
            </button>
          </div>
        </div>

        {/* STATS CARDS */}
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard
            title={t("tasksPosted")}
            value={stats.tasksPosted}
            icon={<PlusCircle className="w-5 h-5 text-blue-600" />}
            color="border-blue-500 bg-blue-50/50"
          />
          <StatCard
            title={t("openTasks")}
            value={stats.openTasks}
            icon={<Clock className="w-5 h-5 text-emerald-600" />}
            color="border-emerald-500 bg-emerald-50/50"
          />
          <StatCard
            title={t("pendingApplications")}
            value={stats.pendingApplications}
            icon={<UserCheck className="w-5 h-5 text-amber-600" />}
            color="border-amber-500 bg-amber-50/50"
          />
          <StatCard
            title={t("completedTasks")}
            value={stats.completedTasks}
            icon={<CheckCircle2 className="w-5 h-5 text-purple-600" />}
            color="border-purple-500 bg-purple-50/50"
          />
        </div>

        {/* MAIN SECTION: TASKS + TOP VERIFIED WORKERS */}
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">

          {/* RECENT TASKS (7 Cols) */}
          <div className="lg:col-span-7 rounded-3xl bg-white p-6 shadow-sm border border-slate-100 space-y-4">
            <div className="flex items-center justify-between pb-2 border-b border-slate-100">
              <h2 className="text-lg sm:text-xl font-bold text-slate-900">
                {t("myRecentTasks")}
              </h2>
              <button
                onClick={() => navigate("/my-jobs")}
                className="text-xs font-bold text-[#1F6E8C] hover:underline flex items-center gap-1"
              >
                <span>{t("viewAll")}</span>
                <ArrowRight className="w-3 h-3" />
              </button>
            </div>

            {tasks.length === 0 ? (
              <div className="text-center py-12 space-y-3">
                <p className="text-sm text-slate-500">{t("noTasksFound")}</p>
                <button
                  onClick={() => navigate("/post-task")}
                  className="inline-flex items-center gap-2 rounded-xl bg-[#1F6E8C] px-4 py-2 text-xs font-bold text-white hover:bg-[#195a73] transition"
                >
                  <PlusCircle className="w-3.5 h-3.5" />
                  <span>{t("postNewTask")}</span>
                </button>
              </div>
            ) : (
              <div className="space-y-3">
                {tasks.slice(0, 5).map((task) => {
                  const tenantBadge = resolveTenantBadge(task, orgLookupMap);
                  return (
                  <div
                    key={task.id}
                    onClick={() => navigate("/my-jobs")}
                    className="group cursor-pointer rounded-2xl border border-slate-100 bg-slate-50/60 p-4 transition hover:border-[#1F6E8C]/40 hover:bg-white hover:shadow-sm"
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <h3 className="font-bold text-slate-900 group-hover:text-[#1F6E8C] transition">
                          {task.title}
                        </h3>
                        <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500 mt-1">
                          <span className="bg-white px-2 py-0.5 rounded border border-slate-200 font-medium">
                            {task.category}
                          </span>
                          {tenantBadge.isOrganization && (
                            <span className="inline-flex items-center gap-1 bg-sky-50 text-[#0F566B] px-2 py-0.5 rounded border border-sky-200 font-bold text-[10px]">
                              <Building2 className="w-3 h-3" />
                              <span>{tenantBadge.label}</span>
                            </span>
                          )}
                          <span className="flex items-center gap-1">
                            <MapPin className="w-3 h-3" />
                            {task.location || task.district || "Sri Lanka"}
                          </span>
                        </div>
                      </div>
                      <div className="text-right">
                        <span className="text-sm font-extrabold text-[#1F6E8C]">
                          Rs. {Number(task.budget || 0).toLocaleString()}
                        </span>
                        <div>
                          <StatusBadge status={task.status} />
                        </div>
                      </div>
                    </div>
                  </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* TOP VERIFIED WORKERS (5 Cols) */}
          <div className="lg:col-span-5 rounded-3xl bg-white p-6 shadow-sm border border-slate-100 space-y-4">
            <div className="flex items-center justify-between pb-2 border-b border-slate-100">
              <div className="flex items-center gap-2">
                <ShieldCheck className="w-5 h-5 text-[#1F6E8C]" />
                <h2 className="text-lg sm:text-xl font-bold text-slate-900">
                  {t("topWorkers")}
                </h2>
              </div>
              <button
                onClick={() => navigate("/tasks")}
                className="text-xs font-bold text-[#1F6E8C] hover:underline"
              >
                {t("browseMore")}
              </button>
            </div>

            {workers.length === 0 ? (
              <p className="text-sm text-slate-500 text-center py-8">
                {t("noWorkersFound")}
              </p>
            ) : (
              <div className="space-y-3">
                {workers.slice(0, 5).map((w) => (
                  <div
                    key={w.id}
                    className="flex items-center justify-between p-3.5 rounded-2xl border border-slate-100 bg-slate-50/50 hover:bg-white transition"
                  >
                    <div className="space-y-0.5">
                      <div className="flex items-center gap-2">
                        <h3 className="font-bold text-sm text-slate-900">{w.name}</h3>
                        <span className="text-[10px] bg-emerald-50 text-emerald-700 px-1.5 py-0.5 rounded font-bold">
                          Verified
                        </span>
                      </div>
                      <p className="text-xs text-slate-500">
                        {w.skill || (w.skills && w.skills[0]) || "Specialist"} • {w.district || "Sri Lanka"}
                      </p>
                    </div>
                    <div className="flex items-center gap-1 text-xs font-bold text-amber-600 bg-amber-50 px-2 py-1 rounded-xl">
                      <Star className="w-3.5 h-3.5 fill-amber-500 text-amber-500" />
                      <span>{w.rating || 5.0}</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

        </div>

      </div>
    </div>
  );
}

// ---------------- SUB-COMPONENTS ----------------
function StatCard({ title, value, icon, color }) {
  return (
    <div className="rounded-3xl bg-white p-5 shadow-sm border border-slate-100 flex items-center justify-between">
      <div>
        <p className="text-xs font-bold text-slate-400 uppercase tracking-wider">{title}</p>
        <h2 className="mt-1 text-2xl sm:text-3xl font-extrabold text-slate-900">
          {Number(value || 0).toLocaleString()}
        </h2>
      </div>
      <div className={`p-3 rounded-2xl border ${color}`}>{icon}</div>
    </div>
  );
}

function StatusBadge({ status }) {
  const st = String(status || "OPEN").toUpperCase();
  const config = {
    OPEN: "bg-emerald-50 text-emerald-700 border-emerald-200",
    ASSIGNED: "bg-blue-50 text-blue-700 border-blue-200",
    IN_PROGRESS: "bg-sky-50 text-sky-700 border-sky-200",
    WORKER_COMPLETED: "bg-amber-50 text-amber-700 border-amber-200",
    COMPLETED: "bg-purple-50 text-purple-700 border-purple-200",
    CANCELLED: "bg-rose-50 text-rose-700 border-rose-200",
  }[st] || "bg-slate-50 text-slate-700 border-slate-200";

  return (
    <span className={`inline-block text-[10px] font-bold px-2 py-0.5 rounded-full border mt-1 ${config}`}>
      {st.replace("_", " ")}
    </span>
  );
}