import { useEffect, useState, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import {
  Briefcase,
  CheckCircle2,
  Clock,
  KeyRound,
  FileText,
  UserCheck,
  UserX,
  MapPin,
  ShieldCheck,
  AlertCircle,
  AlertTriangle,
  Star,
  Eye,
  Send,
  Download,
  X,
  MessageSquare,
  TrendingUp,
} from "lucide-react";
import {
  getClientTasks,
  getApplicationsForTask,
  acceptApplication,
  rejectApplication,
  getWorkerApplications,
  getWorkerJobs,
  generateJobOtp,
  verifyJobOtp,
  getTaskInvoice,
  addJobProgress,
  requestJobCompletion,
  fileJobDispute,
} from "../services/api";
import { useLanguage } from "../context/useLanguage";
import { useAuth } from "../context/useAuth";

export default function MyJobs() {
  const navigate = useNavigate();
  const { t } = useLanguage();
  const { user } = useAuth();
  const role = user?.role?.toUpperCase() || "WORKER";

  const [activeTab, setActiveTab] = useState(role === "CLIENT" ? "my_tasks" : "assigned");
  const [loading, setLoading] = useState(true);
  const [toastMessage, setToastMessage] = useState("");
  const [errorMessage, setErrorMessage] = useState("");

  // Data
  const [workerApps, setWorkerApps] = useState([]);
  const [workerJobs, setWorkerJobs] = useState([]);
  const [clientTasks, setClientTasks] = useState([]);
  const [applicationsMap, setApplicationsMap] = useState({});

  // Modals
  const [detailsTask, setDetailsTask] = useState(null);
  const [showOtpDisplay, setShowOtpDisplay] = useState(null); // { task, otp, type, instructions }
  const [showOtpInput, setShowOtpInput] = useState(null); // { task, type }
  const [enteredOtp, setEnteredOtp] = useState("");
  const [otpSubmitting, setOtpSubmitting] = useState(false);
  const [otpError, setOtpError] = useState("");

  const [progressTask, setProgressTask] = useState(null);
  const [progressData, setProgressData] = useState({ message: "", completion_percentage: 50, material_notes: "" });

  const [invoiceData, setInvoiceData] = useState(null);
  const [disputeTask, setDisputeTask] = useState(null);
  const [disputeData, setDisputeData] = useState({ reason: "", details: "" });

  // Fetch Data
  const loadData = useCallback(async () => {
    try {
      setLoading(true);
      setErrorMessage("");

      if (role === "CLIENT" || role === "ADMIN") {
        const tasksRes = await getClientTasks();
        const safeTasks = Array.isArray(tasksRes) ? tasksRes : Array.isArray(tasksRes?.tasks) ? tasksRes.tasks : [];
        setClientTasks(safeTasks);

        const appsMap = {};
        for (const task of safeTasks) {
          try {
            const apps = await getApplicationsForTask(task.id);
            appsMap[task.id] = Array.isArray(apps) ? apps : [];
          } catch {
            appsMap[task.id] = [];
          }
        }
        setApplicationsMap(appsMap);
      }

      if (role === "WORKER" || role === "ADMIN") {
        const [appsRes, jobsRes] = await Promise.allSettled([
          getWorkerApplications(),
          getWorkerJobs(),
        ]);

        if (appsRes.status === "fulfilled" && appsRes.value) {
          setWorkerApps(Array.isArray(appsRes.value) ? appsRes.value : []);
        }

        if (jobsRes.status === "fulfilled" && jobsRes.value) {
          setWorkerJobs(Array.isArray(jobsRes.value) ? jobsRes.value : []);
        }
      }
    } catch (err) {
      console.error("Fetch MyJobs error:", err);
      setErrorMessage(err.message || "Failed to load jobs.");
    } finally {
      setLoading(false);
    }
  }, [role]);

  useEffect(() => {
    const timer = setTimeout(loadData, 0);
    return () => clearTimeout(timer);
  }, [loadData]);

  const showToast = (msg) => {
    setToastMessage(msg);
    setTimeout(() => setToastMessage(""), 4000);
  };

  // ── Format Helper ───────────────────────────────────────────────────────────
  const formatLocation = (task) => {
    const town = task.town ? task.town.charAt(0).toUpperCase() + task.town.slice(1) : "";
    const district = task.district ? task.district.charAt(0).toUpperCase() + task.district.slice(1) : "Colombo";
    return town ? `${town}, ${district}` : district;
  };

  // ── Client Application Decision Actions ─────────────────────────────────────
  const handleAcceptApp = async (appId) => {
    if (!window.confirm("Accept this worker for your task?")) return;
    try {
      await acceptApplication(appId);
      showToast("Application accepted! Task is now Assigned.");
      loadData();
    } catch (err) {
      alert(err.message || "Failed to accept application");
    }
  };

  const handleRejectApp = async (appId) => {
    if (!window.confirm("Decline this application?")) return;
    try {
      await rejectApplication(appId);
      showToast("Application declined.");
      loadData();
    } catch (err) {
      alert(err.message || "Failed to decline application");
    }
  };

  // ── OTP Generation (Client) ─────────────────────────────────────────────────
  const handleGenerateOtp = async (task, type = "START") => {
    try {
      const res = await generateJobOtp(task.id, type);
      setShowOtpDisplay({
        task,
        otp: res.otp,
        type,
        instructions: res.instructions,
      });
    } catch (err) {
      alert(err.message || "Failed to generate OTP");
    }
  };

  // ── OTP Verification (Worker) ───────────────────────────────────────────────
  const handleVerifyOtp = async (e) => {
    e.preventDefault();
    if (!enteredOtp || enteredOtp.length !== 6) {
      setOtpError("Please enter a 6-digit numeric OTP code.");
      return;
    }

    try {
      setOtpSubmitting(true);
      setOtpError("");
      const res = await verifyJobOtp(showOtpInput.task.id, enteredOtp, showOtpInput.type);
      showToast(res?.message || "OTP verified successfully!");
      setShowOtpInput(null);
      setEnteredOtp("");
      loadData();
    } catch (err) {
      setOtpError(err.message || "Invalid OTP code.");
    } finally {
      setOtpSubmitting(false);
    }
  };

  // ── Add Progress Update ─────────────────────────────────────────────────────
  const handleSaveProgress = async (e) => {
    e.preventDefault();
    if (!progressTask) return;
    try {
      const res = await addJobProgress(progressTask.id, progressData);
      showToast(res?.message || "Progress update posted!");
      setProgressTask(null);
      setProgressData({ message: "", completion_percentage: 50, material_notes: "" });
      loadData();
    } catch (err) {
      alert(err.message || "Failed to post progress");
    }
  };

  // ── Request Completion ──────────────────────────────────────────────────────
  const handleRequestCompletion = async (task) => {
    if (!window.confirm("Mark this job as ready for client completion confirmation?")) return;
    try {
      const res = await requestJobCompletion(task.id, { notes: "Work completed per specification." });
      showToast(res?.message || "Completion requested! Client notified.");
      loadData();
    } catch (err) {
      alert(err.message || "Failed to request completion");
    }
  };

  // ── View Invoice ────────────────────────────────────────────────────────────
  const handleViewInvoice = async (taskId) => {
    try {
      const inv = await getTaskInvoice(taskId);
      setInvoiceData(inv);
    } catch (err) {
      alert(err.message || "Failed to fetch invoice");
    }
  };

  // ── File Dispute ────────────────────────────────────────────────────────────
  const handleSubmitDispute = async (e) => {
    e.preventDefault();
    if (!disputeData.reason.trim()) return;
    try {
      const res = await fileJobDispute(disputeTask.id, disputeData);
      showToast(res?.message || "Dispute opened for arbitration.");
      setDisputeTask(null);
      setDisputeData({ reason: "", details: "" });
      loadData();
    } catch (err) {
      alert(err.message || "Failed to open dispute");
    }
  };

  // Worker Job Filters by Tab
  const assignedJobsList = workerJobs.filter((j) => j.status === "ASSIGNED");
  const activeJobsList = workerJobs.filter((j) => j.status === "IN_PROGRESS");
  const awaitingConfList = workerJobs.filter((j) => j.status === "WORKER_COMPLETED");
  const completedJobsList = workerJobs.filter((j) => j.status === "COMPLETED");
  const cancelledJobsList = workerJobs.filter((j) => j.status === "CANCELLED");
  const disputedJobsList = workerJobs.filter((j) => j.status === "DISPUTED");

  const workerTabs = [
    { id: "assigned", label: t("tabAssigned"), count: assignedJobsList.length },
    { id: "active", label: t("tabActive"), count: activeJobsList.length },
    { id: "awaiting", label: t("tabAwaitingConfirmation"), count: awaitingConfList.length },
    { id: "completed", label: t("tabCompleted"), count: completedJobsList.length },
    { id: "applications", label: t("tabApplications"), count: workerApps.length },
    { id: "cancelled", label: t("tabCancelled"), count: cancelledJobsList.length },
    { id: "disputed", label: t("tabDisputed"), count: disputedJobsList.length },
  ];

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
    <div className="min-h-[calc(100vh-72px)] bg-slate-50 py-6 px-4 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-7xl space-y-6">

        {/* HEADER */}
        <div className="rounded-3xl bg-white p-6 sm:p-8 shadow-sm border border-slate-100 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <span className="text-xs bg-blue-50 text-[#1F6E8C] font-bold px-3 py-1 rounded-full border border-blue-100">
              {role === "CLIENT" ? "Client Workspace" : "Worker Workspace"}
            </span>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 mt-2">
              {t("myJobs")}
            </h1>
            <p className="text-sm text-slate-500 mt-1">
              {t("myJobsSubtitle")}
            </p>
          </div>

          {role === "WORKER" && (
            <button
              onClick={() => navigate("/tasks")}
              className="flex items-center gap-1.5 px-5 py-3 bg-[#1F6E8C] hover:bg-[#195a73] text-white text-xs font-bold rounded-2xl shadow-sm transition self-start sm:self-center"
            >
              <Briefcase className="w-4 h-4" />
              <span>Browse Open Tasks</span>
            </button>
          )}
        </div>

        {/* TOAST / ERROR NOTIFICATIONS */}
        {toastMessage && (
          <div className="flex items-center gap-2 p-4 bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-bold rounded-2xl animate-in fade-in">
            <CheckCircle2 className="w-4 h-4 text-emerald-600 flex-shrink-0" />
            <span>{toastMessage}</span>
          </div>
        )}
        {errorMessage && (
          <div className="flex items-center gap-2 p-4 bg-rose-50 border border-rose-200 text-rose-800 text-xs font-bold rounded-2xl">
            <AlertCircle className="w-4 h-4 text-rose-600 flex-shrink-0" />
            <span>{errorMessage}</span>
          </div>
        )}

        {/* WORKER WORKSPACE TABS */}
        {role === "WORKER" && (
          <div className="flex items-center gap-2 overflow-x-auto pb-2 scrollbar-none">
            {workerTabs.map((tab) => {
              const isActive = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id)}
                  className={`flex items-center gap-2 px-4 py-2.5 rounded-2xl text-xs font-bold whitespace-nowrap transition ${
                    isActive
                      ? "bg-[#1F6E8C] text-white shadow-sm"
                      : "bg-white text-slate-600 hover:bg-slate-100 hover:text-slate-900 border border-slate-100"
                  }`}
                >
                  <span>{tab.label}</span>
                  <span className={`text-[10px] px-2 py-0.5 rounded-full ${isActive ? "bg-white/20 text-white" : "bg-slate-100 text-slate-700"}`}>
                    {tab.count}
                  </span>
                </button>
              );
            })}
          </div>
        )}

        {/* WORKER CONTENT BY TAB */}
        {role === "WORKER" && (
          <div>
            {/* 1. ASSIGNED JOBS (NEVER CONTAINS COMPLETED JOBS) */}
            {activeTab === "assigned" && (
              <JobListSection
                jobs={assignedJobsList}
                emptyTitle={t("noJobsInCategory")}
                emptyDesc={t("browseTasksToFindWork")}
                formatLocation={formatLocation}
                onOpenDetails={setDetailsTask}
                renderActions={(job) => (
                  <button
                    onClick={() => {
                      setShowOtpInput({ task: job, type: "START" });
                      setEnteredOtp("");
                      setOtpError("");
                    }}
                    className="flex items-center gap-1.5 px-4 py-2 bg-[#1F6E8C] hover:bg-[#195a73] text-white text-xs font-bold rounded-xl transition shadow-sm"
                  >
                    <KeyRound className="w-3.5 h-3.5" />
                    <span>{t("startJobWithOtp")}</span>
                  </button>
                )}
              />
            )}

            {/* 2. ACTIVE (IN PROGRESS) */}
            {activeTab === "active" && (
              <JobListSection
                jobs={activeJobsList}
                emptyTitle={t("noJobsInCategory")}
                emptyDesc={t("browseTasksToFindWork")}
                formatLocation={formatLocation}
                onOpenDetails={setDetailsTask}
                renderActions={(job) => (
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => {
                        setProgressTask(job);
                        setProgressData({ message: "", completion_percentage: 60, material_notes: "" });
                      }}
                      className="flex items-center gap-1 px-3 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-bold rounded-xl transition"
                    >
                      <TrendingUp className="w-3.5 h-3.5" />
                      <span>{t("addProgressUpdate")}</span>
                    </button>
                    <button
                      onClick={() => handleRequestCompletion(job)}
                      className="flex items-center gap-1 px-3.5 py-2 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold rounded-xl transition shadow-sm"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      <span>{t("requestCompletion")}</span>
                    </button>
                  </div>
                )}
              />
            )}

            {/* 3. AWAITING CONFIRMATION */}
            {activeTab === "awaiting" && (
              <JobListSection
                jobs={awaitingConfList}
                emptyTitle={t("noJobsInCategory")}
                emptyDesc={t("browseTasksToFindWork")}
                formatLocation={formatLocation}
                onOpenDetails={setDetailsTask}
                renderActions={(job) => (
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-bold text-amber-700 bg-amber-50 px-3 py-1.5 rounded-xl border border-amber-200 flex items-center gap-1.5">
                      <Clock className="w-3.5 h-3.5" />
                      <span>{t("waitingClientConfirmation")}</span>
                    </span>
                    <button
                      onClick={() => {
                        setDisputeTask(job);
                        setDisputeData({ reason: "", details: "" });
                      }}
                      className="p-2 text-slate-400 hover:text-rose-600 rounded-lg text-xs"
                      title="Open dispute"
                    >
                      <AlertTriangle className="w-4 h-4" />
                    </button>
                  </div>
                )}
              />
            )}

            {/* 4. COMPLETED */}
            {activeTab === "completed" && (
              <JobListSection
                jobs={completedJobsList}
                emptyTitle={t("noJobsInCategory")}
                emptyDesc={t("browseTasksToFindWork")}
                formatLocation={formatLocation}
                onOpenDetails={setDetailsTask}
                renderActions={(job) => (
                  <button
                    onClick={() => handleViewInvoice(job.id)}
                    className="flex items-center gap-1.5 px-4 py-2 bg-purple-50 text-purple-700 hover:bg-purple-100 text-xs font-bold rounded-xl border border-purple-200 transition"
                  >
                    <FileText className="w-3.5 h-3.5" />
                    <span>{t("viewInvoice")}</span>
                  </button>
                )}
              />
            )}

            {/* 5. APPLICATIONS */}
            {activeTab === "applications" && (
              <div className="space-y-4">
                {workerApps.length === 0 ? (
                  <div className="p-12 text-center rounded-3xl bg-white border border-slate-100 text-slate-400 text-xs">
                    {t("noJobsInCategory")}
                  </div>
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {workerApps.map((app) => (
                      <div key={app.id} className="p-6 rounded-3xl bg-white border border-slate-100 shadow-sm space-y-3">
                        <div className="flex items-start justify-between">
                          <div>
                            <span className="text-[10px] font-bold bg-slate-100 text-slate-700 px-2 py-0.5 rounded">
                              {app.task_category || "General"}
                            </span>
                            <h3 className="font-bold text-base text-slate-900 mt-1">{app.task_title}</h3>
                          </div>
                          <span className="text-sm font-extrabold text-[#1F6E8C]">
                            Rs. {Number(app.proposed_price || 0).toLocaleString()}
                          </span>
                        </div>
                        <p className="text-xs text-slate-600 line-clamp-2">{app.proposal_message || "No cover message."}</p>
                        <div className="flex items-center justify-between pt-2 border-t border-slate-100 text-xs">
                          <span className="text-slate-400">Status: <strong className="text-slate-700">{app.status}</strong></span>
                          <span className="text-slate-400">Applied: {app.applied_at ? String(app.applied_at).slice(0, 10) : "Recent"}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* 6. CANCELLED / DISPUTED */}
            {(activeTab === "cancelled" || activeTab === "disputed") && (
              <JobListSection
                jobs={activeTab === "cancelled" ? cancelledJobsList : disputedJobsList}
                emptyTitle={t("noJobsInCategory")}
                emptyDesc={t("browseTasksToFindWork")}
                formatLocation={formatLocation}
                onOpenDetails={setDetailsTask}
                renderActions={() => null}
              />
            )}
          </div>
        )}

        {/* CLIENT WORKSPACE: POSTED TASKS & APPLICANTS */}
        {role === "CLIENT" && (
          <div className="space-y-6">
            {clientTasks.length === 0 ? (
              <div className="p-12 text-center rounded-3xl bg-white border border-slate-100 text-slate-400 text-xs">
                {t("noTasksFound")}
              </div>
            ) : (
              <div className="space-y-6">
                {clientTasks.map((task) => {
                  const taskApps = applicationsMap[task.id] || [];
                  const isAssigned = task.status === "ASSIGNED";
                  const isInProgress = task.status === "IN_PROGRESS";
                  const isWorkerCompleted = task.status === "WORKER_COMPLETED";
                  const isCompleted = task.status === "COMPLETED";

                  return (
                    <div key={task.id} className="rounded-3xl bg-white p-6 sm:p-8 shadow-sm border border-slate-100 space-y-5">
                      <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4 pb-4 border-b border-slate-100">
                        <div className="space-y-1">
                          <div className="flex items-center gap-2">
                            <span className="text-xs bg-slate-100 text-slate-700 font-bold px-2.5 py-0.5 rounded">
                              {task.category}
                            </span>
                            <StatusBadge status={task.status} />
                          </div>
                          <h3 className="text-lg font-bold text-slate-900">{task.title}</h3>
                          <p className="text-xs text-slate-500 flex items-center gap-1">
                            <MapPin className="w-3.5 h-3.5 text-slate-400" />
                            {formatLocation(task)}
                          </p>
                        </div>

                        <div className="text-left sm:text-right space-y-2">
                          <p className="text-lg font-extrabold text-[#1F6E8C]">
                            Rs. {Number(task.budget || 0).toLocaleString()}
                          </p>

                          {/* OTP GENERATION ACTIONS FOR CLIENT */}
                          {isAssigned && (
                            <button
                              onClick={() => handleGenerateOtp(task, "START")}
                              className="flex items-center gap-1.5 px-4 py-2 bg-[#1F6E8C] text-white text-xs font-bold rounded-xl hover:bg-[#195a73] transition shadow-sm"
                            >
                              <KeyRound className="w-3.5 h-3.5" />
                              <span>Show Start OTP</span>
                            </button>
                          )}

                          {isInProgress && (
                            <button
                              onClick={() => handleGenerateOtp(task, "COMPLETE")}
                              className="flex items-center gap-1.5 px-4 py-2 bg-emerald-600 text-white text-xs font-bold rounded-xl hover:bg-emerald-700 transition shadow-sm"
                            >
                              <CheckCircle2 className="w-3.5 h-3.5" />
                              <span>Generate Completion OTP</span>
                            </button>
                          )}

                          {isWorkerCompleted && (
                            <button
                              onClick={() => handleGenerateOtp(task, "COMPLETE")}
                              className="flex items-center gap-1.5 px-4 py-2 bg-emerald-600 text-white text-xs font-bold rounded-xl hover:bg-emerald-700 transition shadow-sm animate-pulse"
                            >
                              <CheckCircle2 className="w-3.5 h-3.5" />
                              <span>Confirm Completion &amp; Release</span>
                            </button>
                          )}

                          {isCompleted && (
                            <button
                              onClick={() => handleViewInvoice(task.id)}
                              className="flex items-center gap-1.5 px-4 py-2 bg-purple-50 text-purple-700 text-xs font-bold rounded-xl hover:bg-purple-100 transition border border-purple-200"
                            >
                              <FileText className="w-3.5 h-3.5" />
                              <span>{t("viewInvoice")}</span>
                            </button>
                          )}
                        </div>
                      </div>

                      {/* APPLICANTS ACCORDION */}
                      <div className="space-y-3">
                        <h4 className="text-xs font-bold text-slate-400 uppercase tracking-wider">
                          Applicants ({taskApps.length})
                        </h4>

                        {taskApps.length === 0 ? (
                          <p className="text-xs text-slate-400 italic">No applications submitted yet.</p>
                        ) : (
                          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                            {taskApps.map((app) => (
                              <div key={app.id} className="p-4 rounded-2xl border border-slate-100 bg-slate-50/60 space-y-2 text-xs">
                                <div className="flex items-center justify-between">
                                  <span className="font-bold text-sm text-slate-900">{app.workerName}</span>
                                  <span className="font-extrabold text-[#1F6E8C]">Rs. {Number(app.proposedPrice || task.budget).toLocaleString()}</span>
                                </div>
                                <p className="text-slate-600">{app.proposalMessage || "No cover message."}</p>
                                <div className="flex items-center justify-between pt-2 border-t border-slate-200/60">
                                  <span className="font-semibold text-slate-500">Status: <strong className="text-slate-700">{app.status}</strong></span>
                                  {app.status === "APPLIED" && task.status === "OPEN" && (
                                    <div className="flex items-center gap-2">
                                      <button
                                        onClick={() => handleAcceptApp(app.id)}
                                        className="flex items-center gap-1 px-3 py-1 bg-emerald-600 text-white font-bold rounded-lg hover:bg-emerald-700"
                                      >
                                        <UserCheck className="w-3 h-3" />
                                        Accept
                                      </button>
                                      <button
                                        onClick={() => handleRejectApp(app.id)}
                                        className="flex items-center gap-1 px-3 py-1 bg-rose-100 text-rose-700 font-bold rounded-lg hover:bg-rose-200"
                                      >
                                        <UserX className="w-3 h-3" />
                                        Decline
                                      </button>
                                    </div>
                                  )}
                                </div>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        )}

      </div>

      {/* MODAL 1: OTP DISPLAY (CLIENT) */}
      {showOtpDisplay && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="w-full max-w-md rounded-3xl bg-white p-6 sm:p-8 shadow-2xl space-y-5 text-center animate-in fade-in">
            <div className="w-14 h-14 mx-auto rounded-2xl bg-blue-50 text-[#1F6E8C] flex items-center justify-center">
              <KeyRound className="w-7 h-7" />
            </div>
            <div>
              <h3 className="text-xl font-extrabold text-slate-900">Job {showOtpDisplay.type} OTP</h3>
              <p className="text-xs text-slate-500 mt-1">{showOtpDisplay.instructions}</p>
            </div>
            <div className="p-4 bg-slate-50 rounded-2xl border border-slate-200">
              <span className="text-3xl sm:text-4xl font-mono font-extrabold text-[#1F6E8C] tracking-widest">
                {showOtpDisplay.otp}
              </span>
            </div>
            <p className="text-[11px] text-slate-400">Valid for 15 minutes. Single use only.</p>
            <button
              onClick={() => setShowOtpDisplay(null)}
              className="w-full py-3 bg-slate-900 hover:bg-slate-800 text-white font-bold text-xs rounded-xl transition"
            >
              Done / Close
            </button>
          </div>
        </div>
      )}

      {/* MODAL 2: OTP INPUT (WORKER) */}
      {showOtpInput && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="w-full max-w-md rounded-3xl bg-white p-6 sm:p-8 shadow-2xl space-y-5 animate-in fade-in">
            <div className="flex items-center gap-3">
              <div className="p-3 bg-blue-50 text-[#1F6E8C] rounded-2xl">
                <KeyRound className="w-6 h-6" />
              </div>
              <div>
                <h3 className="text-lg font-bold text-slate-900">Enter {showOtpInput.type === "START" ? "Start Job" : "Completion"} OTP</h3>
                <p className="text-xs text-slate-500">{showOtpInput.task.title}</p>
              </div>
            </div>

            <p className="text-xs text-slate-600">
              Please enter the 6-digit numeric OTP provided by the client to verify work {showOtpInput.type === "START" ? "commencement" : "completion"}.
            </p>

            {otpError && (
              <p className="text-xs text-rose-700 bg-rose-50 p-3 rounded-xl border border-rose-200 font-semibold">{otpError}</p>
            )}

            <form onSubmit={handleVerifyOtp} className="space-y-4">
              <input
                type="text"
                maxLength={6}
                value={enteredOtp}
                onChange={(e) => setEnteredOtp(e.target.value.replace(/\D/g, ""))}
                placeholder="6-digit OTP"
                className="w-full text-center text-2xl font-mono font-bold tracking-widest rounded-2xl border border-slate-200 py-3 outline-none focus:border-[#1F6E8C]"
                autoFocus
              />
              <div className="flex justify-end gap-2">
                <button type="button" onClick={() => setShowOtpInput(null)} className="px-4 py-2 text-xs font-semibold text-slate-600">
                  {t("cancel")}
                </button>
                <button
                  type="submit"
                  disabled={otpSubmitting || enteredOtp.length !== 6}
                  className="px-6 py-2.5 bg-[#1F6E8C] text-white text-xs font-bold rounded-xl disabled:opacity-50"
                >
                  {otpSubmitting ? "Verifying..." : "Verify & Start"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL 3: PROGRESS UPDATE */}
      {progressTask && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="w-full max-w-md rounded-3xl bg-white p-6 shadow-2xl space-y-4 text-xs">
            <h3 className="text-base font-bold text-slate-900">{t("addProgressUpdate")}</h3>
            <form onSubmit={handleSaveProgress} className="space-y-3">
              <div>
                <label className="block font-bold text-slate-700 mb-1">{t("progressPercentage")}</label>
                <input
                  type="number"
                  min="10"
                  max="100"
                  step="5"
                  value={progressData.completion_percentage}
                  onChange={(e) => setProgressData({ ...progressData, completion_percentage: Number(e.target.value) })}
                  className="w-full p-2.5 rounded-xl border border-slate-200 font-bold"
                />
              </div>
              <div>
                <label className="block font-bold text-slate-700 mb-1">{t("progressMessage")}</label>
                <textarea
                  rows={3}
                  value={progressData.message}
                  onChange={(e) => setProgressData({ ...progressData, message: e.target.value })}
                  placeholder="e.g. Pipe dismantled, installed new copper fitting, testing pressure..."
                  className="w-full p-2.5 rounded-xl border border-slate-200"
                  required
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setProgressTask(null)} className="px-4 py-2 text-slate-600">
                  {t("cancel")}
                </button>
                <button type="submit" className="px-5 py-2 bg-[#1F6E8C] text-white font-bold rounded-xl">
                  Post Progress
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL 4: DIGITAL INVOICE */}
      {invoiceData && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="w-full max-w-lg rounded-3xl bg-white p-6 sm:p-8 shadow-2xl space-y-6">
            <div className="flex items-center justify-between pb-4 border-b border-slate-100">
              <div>
                <span className="text-[10px] bg-purple-50 text-purple-700 font-bold px-2 py-0.5 rounded">
                  IWS.LK DIGITAL RECEIPT
                </span>
                <h3 className="text-xl font-extrabold text-slate-900 mt-1">
                  Invoice #{invoiceData.invoice_number}
                </h3>
              </div>
              <span className="text-xs bg-emerald-50 text-emerald-700 font-bold px-3 py-1 rounded-full border border-emerald-200">
                {invoiceData.status}
              </span>
            </div>

            <div className="space-y-3 text-xs">
              <div className="flex justify-between py-1 border-b border-slate-100">
                <span className="text-slate-500">Service Task</span>
                <span className="font-bold text-slate-900">{invoiceData.task_title}</span>
              </div>
              <div className="flex justify-between py-1 border-b border-slate-100">
                <span className="text-slate-500">Client</span>
                <span className="font-semibold text-slate-800">{invoiceData.client_name}</span>
              </div>
              <div className="flex justify-between py-1 border-b border-slate-100">
                <span className="text-slate-500">Assigned Professional</span>
                <span className="font-semibold text-slate-800">{invoiceData.worker_name}</span>
              </div>
              <div className="flex justify-between py-1 border-b border-slate-100">
                <span className="text-slate-500">Payment Channel</span>
                <span className="font-semibold text-slate-800">{invoiceData.payment_method || "Sandbox Escrow Release"}</span>
              </div>
              <div className="flex justify-between py-2 text-sm">
                <span className="font-bold text-slate-900">Total Paid (LKR)</span>
                <span className="font-extrabold text-[#1F6E8C] text-base">
                  Rs. {Number(invoiceData.amount_lkr || 0).toLocaleString()}
                </span>
              </div>
            </div>

            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => window.print()}
                className="flex-1 flex items-center justify-center gap-1.5 py-3 bg-slate-100 hover:bg-slate-200 text-slate-700 font-bold text-xs rounded-xl"
              >
                <Download className="w-4 h-4" />
                <span>{t("downloadReceipt")}</span>
              </button>
              <button
                type="button"
                onClick={() => setInvoiceData(null)}
                className="flex-1 py-3 bg-slate-900 hover:bg-slate-800 text-white font-bold text-xs rounded-xl transition"
              >
                {t("close")}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL 5: DISPUTE */}
      {disputeTask && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="w-full max-w-md rounded-3xl bg-white p-6 shadow-2xl space-y-4 text-xs">
            <h3 className="text-base font-bold text-rose-900 flex items-center gap-1.5">
              <AlertTriangle className="w-4 h-4 text-rose-600" />
              <span>{t("openDispute")}</span>
            </h3>
            <form onSubmit={handleSubmitDispute} className="space-y-3">
              <div>
                <label className="block font-bold text-slate-700 mb-1">Reason for Dispute</label>
                <input
                  type="text"
                  value={disputeData.reason}
                  onChange={(e) => setDisputeData({ ...disputeData, reason: e.target.value })}
                  placeholder="e.g. Scope mismatch / Client unavailable"
                  className="w-full p-2.5 rounded-xl border border-slate-200"
                  required
                />
              </div>
              <div>
                <label className="block font-bold text-slate-700 mb-1">Details &amp; Evidence</label>
                <textarea
                  rows={3}
                  value={disputeData.details}
                  onChange={(e) => setDisputeData({ ...disputeData, details: e.target.value })}
                  className="w-full p-2.5 rounded-xl border border-slate-200"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setDisputeTask(null)} className="px-4 py-2 text-slate-600">
                  {t("cancel")}
                </button>
                <button type="submit" className="px-5 py-2 bg-rose-600 text-white font-bold rounded-xl">
                  Submit Dispute
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* JOB DETAILS MODAL */}
      {detailsTask && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="w-full max-w-lg rounded-3xl bg-white p-6 shadow-2xl space-y-4 text-xs">
            <div className="flex items-start justify-between gap-3">
              <div>
                <span className="text-[10px] font-bold uppercase tracking-wider text-[#1F6E8C]">
                  {detailsTask.category || "Service"}
                </span>
                <h3 className="text-lg font-extrabold text-slate-900 mt-0.5">{detailsTask.title}</h3>
              </div>
              <button
                type="button"
                onClick={() => setDetailsTask(null)}
                className="p-1.5 rounded-xl text-slate-400 hover:text-slate-700 hover:bg-slate-100"
                aria-label="Close details"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <p className="text-slate-600 leading-relaxed">{detailsTask.description}</p>
            <div className="flex flex-wrap items-center gap-4 pt-2 text-slate-700">
              <span className="font-extrabold text-[#1F6E8C] text-sm">
                Rs. {Number(detailsTask.budget || 0).toLocaleString()} LKR
              </span>
              <span className="flex items-center gap-1 text-slate-500">
                <MapPin className="w-3.5 h-3.5 text-[#1F6E8C]" />
                {detailsTask.location || detailsTask.district || "Sri Lanka"}
              </span>
              <StatusBadge status={detailsTask.status} />
            </div>
            <div className="flex justify-end pt-2 border-t border-slate-100">
              <button
                type="button"
                onClick={() => setDetailsTask(null)}
                className="px-4 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 font-bold rounded-xl"
              >
                {t("close") || "Close"}
              </button>
            </div>
          </div>
        </div>
      )}

    </div>
  );
}

// ── Sub-component for Job Cards List ─────────────────────────────────────────
function JobListSection({ jobs, emptyTitle, emptyDesc, formatLocation, onOpenDetails, renderActions }) {
  if (jobs.length === 0) {
    return (
      <div className="p-12 text-center rounded-3xl bg-white border border-slate-100 text-slate-400 text-xs">
        <p className="font-bold text-slate-700 text-sm mb-1">{emptyTitle}</p>
        <p>{emptyDesc}</p>
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
      {jobs.map((job) => (
        <div key={job.id} className="p-6 rounded-3xl bg-white border border-slate-100 shadow-sm space-y-4 flex flex-col justify-between">
          <div className="space-y-2">
            <div className="flex items-start justify-between gap-2">
              <div>
                <span className="text-[10px] font-bold bg-slate-100 text-slate-700 px-2 py-0.5 rounded">
                  {job.category}
                </span>
                <h3 className="font-bold text-base text-slate-900 mt-1">{job.title}</h3>
                <p className="text-xs text-slate-500 flex items-center gap-1 mt-0.5">
                  <MapPin className="w-3.5 h-3.5 text-slate-400" />
                  {formatLocation(job)}
                </p>
              </div>
              <span className="text-base font-extrabold text-[#1F6E8C]">
                Rs. {Number(job.budget || 0).toLocaleString()}
              </span>
            </div>

            <div className="flex items-center gap-2 pt-1">
              <StatusBadge status={job.status} />
              <span className="text-[11px] text-slate-400">Owner: {job.owner_name || "Client"}</span>
            </div>
          </div>

          <div className="pt-3 border-t border-slate-100 flex items-center justify-between">
            <button
              onClick={() => onOpenDetails(job)}
              className="text-xs font-bold text-slate-600 hover:text-[#1F6E8C] flex items-center gap-1"
            >
              <Eye className="w-3.5 h-3.5" />
              <span>Details</span>
            </button>
            {renderActions(job)}
          </div>
        </div>
      ))}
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
    DISPUTED: "bg-red-50 text-red-700 border-red-200",
  }[st] || "bg-slate-50 text-slate-700 border-slate-200";

  return (
    <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full border ${config}`}>
      {st.replace("_", " ")}
    </span>
  );
}