import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Briefcase,
  CheckCircle2,
  Clock,
  Star,
  ShieldCheck,
  TrendingUp,
  Sparkles,
  MapPin,
  Award,
  KeyRound,
  ArrowRight,
} from "lucide-react";
import { useLanguage } from "../context/LanguageContext";
import {
  getWorkerDashboard,
  getAssignedJobs,
  getWorkerApplications,
  aiGetTrustScore,
  aiGetSkillRecommendations,
  aiGetDemandForecast,
  verifyJobOtp,
  markJobComplete,
} from "../services/api";

export default function WorkerDashboard() {
  const navigate = useNavigate();
  const { t } = useLanguage();

  const user = JSON.parse(localStorage.getItem("user") || "null");

  const [loading, setLoading] = useState(true);
  const [stats, setStats] = useState({
    availableJobs: 0,
    appliedJobs: 0,
    assignedJobs: 0,
    completedJobs: 0,
    averageRating: 5.0,
    reviewCount: 0,
  });

  const [trustInfo, setTrustInfo] = useState(null);
  const [skillAdvice, setSkillAdvice] = useState(null);
  const [demandForecast, setDemandForecast] = useState(null);
  const [assignedJobs, setAssignedJobs] = useState([]);
  const [applications, setApplications] = useState([]);
  const [otpModalTask, setOtpModalTask] = useState(null);
  const [enteredOtp, setEnteredOtp] = useState("");
  const [otpType, setOtpType] = useState("START");
  const [otpSubmitting, setOtpSubmitting] = useState(false);
  const [otpError, setOtpError] = useState("");

  useEffect(() => {
    let isMounted = true;

    async function fetchData() {
      try {
        setLoading(true);

        const [dashRes, jobsRes, appsRes, skillRes, demandRes] = await Promise.allSettled([
          getWorkerDashboard(),
          getAssignedJobs(),
          getWorkerApplications(),
          aiGetSkillRecommendations(),
          aiGetDemandForecast(user?.district || "Colombo"),
        ]);

        if (!isMounted) return;

        if (dashRes.status === "fulfilled" && dashRes.value) {
          setStats(dashRes.value.stats || {});
        }

        if (jobsRes.status === "fulfilled" && jobsRes.value) {
          const raw = jobsRes.value;
          setAssignedJobs(Array.isArray(raw) ? raw : Array.isArray(raw?.jobs) ? raw.jobs : []);
        } else {
          setAssignedJobs([]);
        }

        if (appsRes.status === "fulfilled" && appsRes.value) {
          const raw = appsRes.value;
          setApplications(Array.isArray(raw) ? raw : Array.isArray(raw?.applications) ? raw.applications : []);
        } else {
          setApplications([]);
        }

        if (skillRes.status === "fulfilled" && skillRes.value) {
          setSkillAdvice(skillRes.value);
        }

        if (demandRes.status === "fulfilled" && demandRes.value) {
          setDemandForecast(demandRes.value);
        }

        // Trust score calculation
        if (user?.id) {
          try {
            const trustRes = await aiGetTrustScore(user.id);
            if (isMounted) setTrustInfo(trustRes);
          } catch (e) {
            console.error("Trust score fetch error:", e);
          }
        }
      } catch (err) {
        console.error("Worker dashboard error:", err);
      } finally {
        if (isMounted) setLoading(false);
      }
    }

    fetchData();

    return () => {
      isMounted = false;
    };
  }, []);

  const handleOpenOtpModal = (task, type = "START") => {
    setOtpModalTask(task);
    setOtpType(type);
    setEnteredOtp("");
    setOtpError("");
  };

  const handleVerifyOtpSubmit = async (e) => {
    e.preventDefault();
    if (!enteredOtp || enteredOtp.length !== 6) {
      setOtpError("Please enter a valid 6-digit numeric OTP provided by the client.");
      return;
    }

    try {
      setOtpSubmitting(true);
      setOtpError("");
      const res = await verifyJobOtp(otpModalTask.id, enteredOtp, otpType);
      alert(res?.message || "OTP verified successfully!");
      setOtpModalTask(null);

      // Refresh jobs list
      const jobs = await getAssignedJobs();
      setAssignedJobs(Array.isArray(jobs) ? jobs : []);
    } catch (err) {
      console.error("OTP verification error:", err);
      setOtpError(err.message || "Invalid OTP code.");
    } finally {
      setOtpSubmitting(false);
    }
  };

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

        {/* HEADER */}
        <div className="rounded-3xl bg-white p-6 sm:p-8 shadow-sm border border-slate-100 flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <span className="text-xs bg-emerald-50 text-emerald-700 font-bold px-3 py-1 rounded-full border border-emerald-100">
                {t("worker")}
              </span>
              <span className="text-xs text-slate-400">• Verified Service Professional</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 mt-2">
              {t("welcomeBack")} {user?.name || user?.first_name || "Worker"} 👋
            </h1>
            <p className="text-sm text-slate-500 mt-1">
              Track your assigned jobs, verify start/complete OTPs, and view career growth insights.
            </p>
          </div>

          <button
            onClick={() => navigate("/tasks")}
            className="flex items-center gap-2 rounded-2xl bg-[#1F6E8C] px-5 py-3 text-xs sm:text-sm font-bold text-white shadow-md hover:bg-[#195a73] transition self-start md:self-center"
          >
            <Briefcase className="w-4 h-4" />
            <span>{t("browseMore")}</span>
          </button>
        </div>

        {/* STATS METRICS */}
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard
            title={t("availableJobs")}
            value={stats.availableJobs}
            icon={<Briefcase className="w-5 h-5 text-blue-600" />}
            color="border-blue-500 bg-blue-50/50"
          />
          <StatCard
            title={t("appliedJobs")}
            value={stats.appliedJobs}
            icon={<Clock className="w-5 h-5 text-amber-600" />}
            color="border-amber-500 bg-amber-50/50"
          />
          <StatCard
            title={t("assignedJobs")}
            value={stats.assignedJobs}
            icon={<CheckCircle2 className="w-5 h-5 text-sky-600" />}
            color="border-sky-500 bg-sky-50/50"
          />
          <StatCard
            title={t("completedJobs")}
            value={stats.completedJobs}
            icon={<Award className="w-5 h-5 text-purple-600" />}
            color="border-purple-500 bg-purple-50/50"
          />
        </div>

        {/* AI INTELLIGENCE ROW: TRUST SCORE + CAREER INSIGHTS */}
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">

          {/* AI TRUST SCORE (6 Cols) */}
          <div className="lg:col-span-6 rounded-3xl bg-white p-6 shadow-sm border border-slate-100 space-y-4">
            <div className="flex items-center justify-between pb-2 border-b border-slate-100">
              <div className="flex items-center gap-2">
                <ShieldCheck className="w-5 h-5 text-[#1F6E8C]" />
                <h2 className="text-lg font-bold text-slate-900">{t("trustScore")}</h2>
              </div>
              <span className="text-xs bg-emerald-50 text-emerald-700 font-extrabold px-3 py-1 rounded-full border border-emerald-100">
                {trustInfo?.rating_tier || "VERIFIED"}
              </span>
            </div>

            <div className="flex items-center gap-4 p-4 rounded-2xl bg-gradient-to-r from-blue-50/60 to-sky-50/40 border border-blue-100">
              <div className="flex flex-col items-center justify-center w-16 h-16 rounded-2xl bg-white shadow-sm border border-blue-100">
                <span className="text-2xl font-extrabold text-[#1F6E8C]">
                  {trustInfo?.trust_score || 92}
                </span>
                <span className="text-[10px] text-slate-400 font-bold">/ 100</span>
              </div>
              <p className="text-xs text-slate-600 leading-relaxed">
                {t("trustScoreDesc")} Higher trust scores rank your profile on top of client search results.
              </p>
            </div>

            {/* Pillar Breakdown */}
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="p-3 bg-slate-50 rounded-xl">
                <p className="text-slate-400 font-semibold">NIC Identity</p>
                <p className="font-bold text-slate-800 mt-0.5">
                  {trustInfo?.breakdown?.identity_verification?.status || "Verified (25/25)"}
                </p>
              </div>
              <div className="p-3 bg-slate-50 rounded-xl">
                <p className="text-slate-400 font-semibold">Completion Rate</p>
                <p className="font-bold text-slate-800 mt-0.5">
                  {trustInfo?.breakdown?.completion_history?.rate || "96% (25/25)"}
                </p>
              </div>
              <div className="p-3 bg-slate-50 rounded-xl">
                <p className="text-slate-400 font-semibold">Punctuality</p>
                <p className="font-bold text-slate-800 mt-0.5">
                  {trustInfo?.breakdown?.punctuality_and_response?.rate || "92% (20/20)"}
                </p>
              </div>
              <div className="p-3 bg-slate-50 rounded-xl">
                <p className="text-slate-400 font-semibold">Client Rating</p>
                <p className="font-bold text-slate-800 mt-0.5">
                  ⭐ {stats.averageRating || 5.0} ({stats.reviewCount || 0} reviews)
                </p>
              </div>
            </div>
          </div>

          {/* AI CAREER GROWTH & DEMAND (6 Cols) */}
          <div className="lg:col-span-6 rounded-3xl bg-white p-6 shadow-sm border border-slate-100 space-y-4">
            <div className="flex items-center gap-2 pb-2 border-b border-slate-100">
              <Sparkles className="w-5 h-5 text-amber-500" />
              <h2 className="text-lg font-bold text-slate-900">{t("skillRecommendations")}</h2>
            </div>

            {skillAdvice && (
              <div className="p-4 bg-amber-50/60 border border-amber-200/80 rounded-2xl space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-amber-800">
                    High-Growth Skill: {skillAdvice.recommended_skill}
                  </span>
                  <span className="text-xs font-extrabold text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded border border-emerald-200">
                    {skillAdvice.potential_income_growth} Earnings Boost
                  </span>
                </div>
                <p className="text-xs text-slate-700 leading-relaxed">
                  {skillAdvice.insight_message}
                </p>
                <p className="text-xs font-medium text-slate-500">
                  Recommended Course: <span className="font-semibold text-slate-700">{skillAdvice.recommended_course}</span>
                </p>
              </div>
            )}

            {/* Demand Heatmap Snippet */}
            {demandForecast && (
              <div className="p-4 bg-slate-50 border border-slate-100 rounded-2xl space-y-2">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-bold text-slate-800 flex items-center gap-1">
                    <TrendingUp className="w-4 h-4 text-emerald-600" />
                    Demand Forecast in {demandForecast.district}
                  </span>
                  <span className="text-[10px] font-bold bg-emerald-100 text-emerald-800 px-2 py-0.5 rounded">
                    {demandForecast.trend} DEMAND
                  </span>
                </div>
                <p className="text-xs text-slate-600">{demandForecast.worker_advice}</p>
              </div>
            )}
          </div>

        </div>

        {/* ASSIGNED ACTIVE JOBS SECTION */}
        <div className="rounded-3xl bg-white p-6 shadow-sm border border-slate-100 space-y-4">
          <div className="flex items-center justify-between pb-2 border-b border-slate-100">
            <h2 className="text-lg sm:text-xl font-bold text-slate-900">
              {t("assignedJobs")} ({assignedJobs.length})
            </h2>
            <button
              onClick={() => navigate("/my-jobs")}
              className="text-xs font-bold text-[#1F6E8C] hover:underline flex items-center gap-1"
            >
              <span>Manage Full Work</span>
              <ArrowRight className="w-3 h-3" />
            </button>
          </div>

          {assignedJobs.length === 0 ? (
            <p className="text-sm text-slate-500 py-8 text-center">
              No assigned jobs right now. Browse open tasks to apply!
            </p>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {assignedJobs.map((job) => {
                const isCompleted = job.status === "COMPLETED";
                const isInProgress = job.status === "IN_PROGRESS";
                const isAssigned = job.status === "ASSIGNED";

                return (
                  <div
                    key={job.id}
                    className="p-5 rounded-2xl border border-slate-100 bg-slate-50/60 space-y-3"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <h3 className="font-bold text-slate-900">{job.title}</h3>
                        <p className="text-xs text-slate-500 mt-0.5 flex items-center gap-1">
                          <MapPin className="w-3 h-3" />
                          {job.location || job.district || "Sri Lanka"}
                        </p>
                      </div>
                      <span className="text-sm font-extrabold text-[#1F6E8C]">
                        Rs. {Number(job.budget || 0).toLocaleString()}
                      </span>
                    </div>

                    <div className="flex items-center justify-between pt-2 border-t border-slate-200/60">
                      <span className="text-xs font-bold text-slate-600">
                        Status: <span className="text-[#1F6E8C]">{job.status}</span>
                      </span>

                      {/* ACTIONS: OTP START or COMPLETE */}
                      {isAssigned && (
                        <button
                          onClick={() => handleOpenOtpModal(job, "START")}
                          className="flex items-center gap-1.5 px-3 py-1.5 bg-[#1F6E8C] hover:bg-[#195a73] text-white text-xs font-bold rounded-xl transition shadow-sm"
                        >
                          <KeyRound className="w-3.5 h-3.5" />
                          <span>Start Job (Enter OTP)</span>
                        </button>
                      )}

                      {isInProgress && (
                        <button
                          onClick={() => handleOpenOtpModal(job, "COMPLETE")}
                          className="flex items-center gap-1.5 px-3 py-1.5 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold rounded-xl transition shadow-sm"
                        >
                          <CheckCircle2 className="w-3.5 h-3.5" />
                          <span>Complete (Client OTP)</span>
                        </button>
                      )}

                      {isCompleted && (
                        <span className="text-xs font-bold text-purple-700 bg-purple-50 px-2.5 py-1 rounded-xl border border-purple-200">
                          ✓ Completed & Paid
                        </span>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

      </div>

      {/* OTP VERIFICATION MODAL */}
      {otpModalTask && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="w-full max-w-md rounded-3xl bg-white p-6 sm:p-8 shadow-2xl space-y-5 animate-in fade-in zoom-in-95">
            <div className="flex items-center gap-3">
              <div className="p-3 bg-blue-50 text-[#1F6E8C] rounded-2xl">
                <KeyRound className="w-6 h-6" />
              </div>
              <div>
                <h3 className="text-lg font-bold text-slate-900">
                  {otpType === "START" ? "Start Job Verification" : "Job Completion Confirmation"}
                </h3>
                <p className="text-xs text-slate-500">
                  Task: {otpModalTask.title}
                </p>
              </div>
            </div>

            <p className="text-xs text-slate-600">
              Please enter the 6-digit numeric OTP provided by the client to verify physical {otpType === "START" ? "commencement of work" : "job completion"}.
            </p>

            {otpError && (
              <p className="text-xs text-red-600 bg-red-50 p-3 rounded-xl border border-red-200 font-semibold">
                {otpError}
              </p>
            )}

            <form onSubmit={handleVerifyOtpSubmit} className="space-y-4">
              <input
                type="text"
                maxLength={6}
                value={enteredOtp}
                onChange={(e) => setEnteredOtp(e.target.value.replace(/\D/g, ""))}
                placeholder="6-digit OTP"
                className="w-full text-center text-2xl font-mono font-bold tracking-widest rounded-2xl border border-slate-200 py-3 outline-none focus:border-[#1F6E8C] focus:ring-2 focus:ring-[#1F6E8C]/20"
                autoFocus
              />

              <div className="flex items-center justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setOtpModalTask(null)}
                  className="px-4 py-2 text-xs font-semibold text-slate-600 hover:text-slate-800"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={otpSubmitting || enteredOtp.length !== 6}
                  className="px-6 py-2.5 bg-[#1F6E8C] hover:bg-[#195a73] text-white text-xs font-bold rounded-xl transition disabled:opacity-50"
                >
                  {otpSubmitting ? "Verifying..." : "Verify & Update Status"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

// ---------------- SUB-COMPONENT ----------------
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