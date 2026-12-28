import { useEffect, useState, useCallback } from "react";
import {
  Search,
  MapPin,
  Sparkles,
  ShieldCheck,
  Briefcase,
  SlidersHorizontal,
  ChevronLeft,
  ChevronRight,
  RotateCcw,
  CheckCircle2,
  AlertCircle,
  X,
  Users,
  LayoutGrid,
  List,
  Building2,
  Eye,
} from "lucide-react";
import { getAvailableTasks, applyForTask } from "../services/api";
import { useAuth } from "../context/useAuth";
import { useLanguage } from "../context/useLanguage";
import {
  buildOrganizationLookupMap,
  resolveTenantBadge,
} from "../utils/organizationHelpers";

const SRI_LANKA_DISTRICTS = [
  "Colombo", "Gampaha", "Kalutara", "Kandy", "Matale", "Nuwara Eliya",
  "Galle", "Matara", "Hambantota", "Jaffna", "Kilinochchi", "Mannar",
  "Vavuniya", "Mullaitivu", "Batticaloa", "Ampara", "Trincomalee",
  "Kurunegala", "Puttalam", "Anuradhapura", "Polonnaruwa", "Badulla",
  "Monaragala", "Ratnapura", "Kegalle",
];

const CATEGORIES = [
  "IT", "Plumbing", "Electrical", "AC Repair", "Carpentry", "Painting",
  "Cleaning", "Education & Tutoring", "Appliance Repair", "Gardening",
  "Moving & Delivery", "Vehicle Assistance", "General Labour", "Other",
];

export default function TasksPage() {
  const { workspace } = useAuth();
  const { t } = useLanguage();
  const orgLookupMap = buildOrganizationLookupMap(workspace?.organizations);

  // Filter & Search State
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [category, setCategory] = useState("");
  const [district, setDistrict] = useState("");
  const [urgency, setUrgency] = useState("");
  const [minPrice, setMinPrice] = useState("");
  const [maxPrice, setMaxPrice] = useState("");
  const [sort, setSort] = useState("ai_recommended");
  const [page, setPage] = useState(1);
  const pageSize = 12;

  // View & UI State
  const [viewMode, setViewMode] = useState("grid");
  const [mobileFilterOpen, setMobileFilterOpen] = useState(false);

  // Data State
  const [tasks, setTasks] = useState([]);
  const [totalTasks, setTotalTasks] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [apiError, setApiError] = useState(false);

  // Modals
  const [detailsTask, setDetailsTask] = useState(null);
  const [applyTask, setApplyTask] = useState(null);
  const [proposalData, setProposalData] = useState({
    proposed_price: "",
    proposal_message: "",
    available_time: "Immediate / Within 24 Hours",
    estimated_duration: "1–2 Hours",
  });
  const [applying, setApplying] = useState(false);
  const [toastMessage, setToastMessage] = useState("");

  // Debounce search input
  useEffect(() => {
    const handler = setTimeout(() => {
      setDebouncedSearch(search);
      setPage(1);
    }, 300);
    return () => clearTimeout(handler);
  }, [search]);

  // Fetch Available Tasks
  const loadTasks = useCallback(async () => {
    try {
      setLoading(true);
      setApiError(false);

      const params = {
        search: debouncedSearch,
        category: category || undefined,
        district: district || undefined,
        urgency: urgency || undefined,
        min_price: minPrice ? Number(minPrice) : undefined,
        max_price: maxPrice ? Number(maxPrice) : undefined,
        sort: sort || "newest",
        ai_recommended: sort === "ai_recommended" ? "true" : undefined,
        page,
        page_size: pageSize,
      };

      const res = await getAvailableTasks(params);
      const items = res?.items || res?.tasks || (Array.isArray(res) ? res : []);
      setTasks(items);
      setTotalTasks(res?.total ?? items.length);
      setTotalPages(res?.total_pages ?? Math.max(1, Math.ceil((res?.total ?? items.length) / pageSize)));
    } catch (err) {
      console.error("Fetch available tasks error:", err);
      setApiError(true);
      setTasks([]);
    } finally {
      setLoading(false);
    }
  }, [debouncedSearch, category, district, urgency, minPrice, maxPrice, sort, page]);

  useEffect(() => {
    const timer = setTimeout(loadTasks, 0);
    return () => clearTimeout(timer);
  }, [loadTasks]);

  // Reset Filters
  const handleResetFilters = () => {
    setSearch("");
    setDebouncedSearch("");
    setCategory("");
    setDistrict("");
    setUrgency("");
    setMinPrice("");
    setMaxPrice("");
    setSort("ai_recommended");
    setPage(1);
  };

  // Open Application Modal
  const handleOpenApplyModal = (task) => {
    setApplyTask(task);
    setProposalData({
      proposed_price: String(task.budget || 3000),
      proposal_message: `Hi, I am an experienced professional in ${task.category}. I can complete this job efficiently.`,
      available_time: "Available today / within requested timeline",
      estimated_duration: "1–2 Hours",
    });
  };

  // Submit Application
  const handleSubmitApplication = async (e) => {
    e.preventDefault();
    if (!applyTask) return;

    const price = Number(proposalData.proposed_price);
    if (!price || price <= 0) {
      alert("Please enter a valid proposed price in LKR.");
      return;
    }

    try {
      setApplying(true);
      const res = await applyForTask(applyTask.id, {
        proposed_price: price,
        proposal_message: proposalData.proposal_message.trim(),
        available_time: proposalData.available_time,
        estimated_duration: proposalData.estimated_duration,
      });

      // Update state locally to 'alreadyApplied'
      setTasks((prev) =>
        prev.map((t) =>
          t.id === applyTask.id
            ? { ...t, alreadyApplied: true, applicationCount: (t.applicationCount || 0) + 1 }
            : t
        )
      );

      setApplyTask(null);
      setToastMessage(res?.message || t("applicationSubmittedSuccess"));
      setTimeout(() => setToastMessage(""), 4000);
    } catch (err) {
      console.error("Apply error:", err);
      alert(err.message || "Failed to submit application.");
    } finally {
      setApplying(false);
    }
  };

  return (
    <div className="min-h-[calc(100vh-72px)] bg-slate-50 py-6 px-4 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-7xl space-y-6">

        {/* PAGE HEADER */}
        <div className="rounded-3xl bg-white p-6 sm:p-8 shadow-sm border border-slate-100 flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <span className="text-xs bg-emerald-50 text-emerald-700 font-bold px-3 py-1 rounded-full border border-emerald-100">
                {t("worker")}
              </span>
              <span className="text-xs text-slate-400">• Verified Service Opportunities</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 mt-2">
              {t("availableTasks")}
            </h1>
            <p className="text-sm text-slate-500 mt-1">
              {t("availableTasksSubtitle")}
            </p>
          </div>

          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileFilterOpen(true)}
              className="lg:hidden flex items-center gap-2 px-4 py-2.5 bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-bold rounded-xl transition"
            >
              <SlidersHorizontal className="w-4 h-4" />
              <span>Filters</span>
            </button>
            <div className="hidden sm:flex items-center bg-slate-100 p-1 rounded-xl border border-slate-200">
              <button
                onClick={() => setViewMode("grid")}
                className={`p-2 rounded-lg transition ${viewMode === "grid" ? "bg-white text-[#1F6E8C] shadow-sm" : "text-slate-500 hover:text-slate-800"}`}
                title="Grid View"
              >
                <LayoutGrid className="w-4 h-4" />
              </button>
              <button
                onClick={() => setViewMode("list")}
                className={`p-2 rounded-lg transition ${viewMode === "list" ? "bg-white text-[#1F6E8C] shadow-sm" : "text-slate-500 hover:text-slate-800"}`}
                title="List View"
              >
                <List className="w-4 h-4" />
              </button>
            </div>
          </div>
        </div>

        {/* TOAST BANNER */}
        {toastMessage && (
          <div className="flex items-center gap-2 p-4 bg-emerald-50 border border-emerald-200 text-emerald-800 text-sm font-bold rounded-2xl animate-in fade-in slide-in-from-top-2">
            <CheckCircle2 className="w-5 h-5 text-emerald-600 flex-shrink-0" />
            <span>{toastMessage}</span>
          </div>
        )}

        {/* MAIN LAYOUT: SIDEBAR FILTERS + TASK GRID */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">

          {/* DESKTOP FILTERS SIDEBAR (3 Cols) */}
          <aside className="hidden lg:block lg:col-span-3 space-y-6">
            <div className="rounded-3xl bg-white p-6 shadow-sm border border-slate-100 space-y-5 sticky top-24">
              <div className="flex items-center justify-between pb-3 border-b border-slate-100">
                <div className="flex items-center gap-2 text-slate-900 font-bold text-sm">
                  <SlidersHorizontal className="w-4 h-4 text-[#1F6E8C]" />
                  <span>Filters</span>
                </div>
                <button
                  onClick={handleResetFilters}
                  className="text-xs font-semibold text-slate-400 hover:text-[#1F6E8C] flex items-center gap-1"
                >
                  <RotateCcw className="w-3 h-3" />
                  <span>{t("resetFilters")}</span>
                </button>
              </div>

              {/* CATEGORY SELECT */}
              <div className="space-y-2">
                <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider">
                  {t("category")}
                </label>
                <select
                  value={category}
                  onChange={(e) => {
                    setCategory(e.target.value);
                    setPage(1);
                  }}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs outline-none focus:border-[#1F6E8C] bg-white font-medium"
                >
                  <option value="">{t("allCategories")}</option>
                  {CATEGORIES.map((c) => (
                    <option key={c} value={c}>{c}</option>
                  ))}
                </select>
              </div>

              {/* DISTRICT SELECT */}
              <div className="space-y-2">
                <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider">
                  {t("district")}
                </label>
                <select
                  value={district}
                  onChange={(e) => {
                    setDistrict(e.target.value);
                    setPage(1);
                  }}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs outline-none focus:border-[#1F6E8C] bg-white font-medium"
                >
                  <option value="">{t("allDistricts")}</option>
                  {SRI_LANKA_DISTRICTS.map((d) => (
                    <option key={d} value={d}>{d}</option>
                  ))}
                </select>
              </div>

              {/* URGENCY SELECT */}
              <div className="space-y-2">
                <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider">
                  {t("urgency")}
                </label>
                <select
                  value={urgency}
                  onChange={(e) => {
                    setUrgency(e.target.value);
                    setPage(1);
                  }}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs outline-none focus:border-[#1F6E8C] bg-white font-medium"
                >
                  <option value="">All Urgency Levels</option>
                  <option value="LOW">Low</option>
                  <option value="MEDIUM">Medium</option>
                  <option value="HIGH">High (Today)</option>
                  <option value="EMERGENCY">Emergency (Immediate)</option>
                </select>
              </div>

              {/* BUDGET RANGE */}
              <div className="space-y-2">
                <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider">
                  Budget (LKR)
                </label>
                <div className="grid grid-cols-2 gap-2">
                  <input
                    type="number"
                    placeholder="Min"
                    value={minPrice}
                    onChange={(e) => {
                      setMinPrice(e.target.value);
                      setPage(1);
                    }}
                    className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs outline-none focus:border-[#1F6E8C]"
                  />
                  <input
                    type="number"
                    placeholder="Max"
                    value={maxPrice}
                    onChange={(e) => {
                      setMaxPrice(e.target.value);
                      setPage(1);
                    }}
                    className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs outline-none focus:border-[#1F6E8C]"
                  />
                </div>
              </div>

            </div>
          </aside>

          {/* MAIN TASK CONTENT (9 Cols) */}
          <main className="col-span-1 lg:col-span-9 space-y-5">

            {/* TOP BAR: SEARCH + SORT */}
            <div className="rounded-3xl bg-white p-4 shadow-sm border border-slate-100 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="relative flex-1">
                <Search className="absolute left-4 top-3 text-slate-400 w-4 h-4" />
                <input
                  type="text"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder={t("searchJobsPlaceholder")}
                  className="w-full rounded-2xl border border-slate-200 pl-11 pr-4 py-2.5 text-xs sm:text-sm outline-none focus:border-[#1F6E8C]"
                />
                {search && (
                  <button
                    onClick={() => setSearch("")}
                    className="absolute right-3 top-3 text-slate-400 hover:text-slate-600"
                  >
                    <X className="w-4 h-4" />
                  </button>
                )}
              </div>

              <div className="flex items-center gap-2">
                <span className="text-xs font-bold text-slate-400 whitespace-nowrap">Sort by:</span>
                <select
                  value={sort}
                  onChange={(e) => {
                    setSort(e.target.value);
                    setPage(1);
                  }}
                  className="rounded-2xl border border-slate-200 bg-white px-3 py-2.5 text-xs font-bold text-slate-700 outline-none focus:border-[#1F6E8C]"
                >
                  <option value="ai_recommended">{t("aiRecommended")}</option>
                  <option value="newest">{t("newest")}</option>
                  <option value="highest_budget">{t("highestBudget")}</option>
                  <option value="lowest_budget">{t("lowestBudget")}</option>
                  <option value="deadline_soon">{t("deadlineSoon")}</option>
                </select>
              </div>
            </div>

            {/* RESULTS COUNT & ACTIVE FILTER CHIPS */}
            <div className="flex flex-wrap items-center justify-between gap-2 px-1">
              <p className="text-xs font-bold text-slate-500">
                {totalTasks} {t("jobsFound")}
              </p>

              <div className="flex flex-wrap items-center gap-1.5">
                {category && (
                  <span className="inline-flex items-center gap-1 text-[11px] bg-blue-50 text-blue-700 font-semibold px-2.5 py-1 rounded-full border border-blue-200">
                    Category: {category}
                    <X className="w-3 h-3 cursor-pointer" onClick={() => setCategory("")} />
                  </span>
                )}
                {district && (
                  <span className="inline-flex items-center gap-1 text-[11px] bg-emerald-50 text-emerald-700 font-semibold px-2.5 py-1 rounded-full border border-emerald-200">
                    District: {district}
                    <X className="w-3 h-3 cursor-pointer" onClick={() => setDistrict("")} />
                  </span>
                )}
                {urgency && (
                  <span className="inline-flex items-center gap-1 text-[11px] bg-amber-50 text-amber-700 font-semibold px-2.5 py-1 rounded-full border border-amber-200">
                    Urgency: {urgency}
                    <X className="w-3 h-3 cursor-pointer" onClick={() => setUrgency("")} />
                  </span>
                )}
                {(category || district || urgency || search || minPrice || maxPrice) && (
                  <button
                    onClick={handleResetFilters}
                    className="text-[11px] font-bold text-rose-600 hover:underline px-2"
                  >
                    {t("clearFilters")}
                  </button>
                )}
              </div>
            </div>

            {/* LOADING SKELETON */}
            {loading ? (
              <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
                {[1, 2, 3, 4, 5, 6].map((n) => (
                  <div key={n} className="rounded-3xl bg-white p-6 shadow-sm border border-slate-100 space-y-4 animate-pulse">
                    <div className="h-4 bg-slate-200 rounded w-3/4" />
                    <div className="h-3 bg-slate-100 rounded w-1/2" />
                    <div className="h-16 bg-slate-50 rounded-2xl" />
                    <div className="h-8 bg-slate-200 rounded-xl w-full" />
                  </div>
                ))}
              </div>
            ) : apiError ? (
              /* ERROR STATE */
              <div className="rounded-3xl bg-white p-12 text-center shadow-sm border border-slate-100 space-y-4">
                <AlertCircle className="w-10 h-10 text-rose-500 mx-auto" />
                <div>
                  <h3 className="text-base font-bold text-slate-900">{t("errorLoadingTasks")}</h3>
                  <p className="text-xs text-slate-500 mt-1">{t("checkConnectionAndRetry")}</p>
                </div>
                <button
                  onClick={loadTasks}
                  className="px-5 py-2.5 bg-[#1F6E8C] text-white text-xs font-bold rounded-xl hover:bg-[#195a73] transition"
                >
                  {t("retry")}
                </button>
              </div>
            ) : tasks.length === 0 ? (
              /* EMPTY STATE */
              <div className="rounded-3xl bg-white p-12 text-center shadow-sm border border-slate-100 space-y-4">
                <Briefcase className="w-10 h-10 text-slate-300 mx-auto" />
                <div>
                  <h3 className="text-base font-bold text-slate-900">{t("noOpenTasks")}</h3>
                  <p className="text-xs text-slate-500 mt-1 max-w-md mx-auto">
                    {t("noOpenTasksDesc")}
                  </p>
                </div>
                <div className="flex justify-center gap-3">
                  <button
                    onClick={handleResetFilters}
                    className="px-4 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-bold rounded-xl transition"
                  >
                    {t("clearFilters")}
                  </button>
                  <button
                    onClick={loadTasks}
                    className="px-4 py-2 bg-[#1F6E8C] hover:bg-[#195a73] text-white text-xs font-bold rounded-xl transition"
                  >
                    {t("refresh")}
                  </button>
                </div>
              </div>
            ) : (
              /* TASK CARDS GRID */
              <div className={viewMode === "grid" ? "grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4" : "space-y-4"}>
                {tasks.map((task) => {
                  const matchScore = task.aiMatchPercentage || 85;
                  const tenantBadge = resolveTenantBadge(task, orgLookupMap);

                  return (
                    <div
                      key={task.id}
                      className="rounded-3xl bg-white p-5 shadow-sm border border-slate-100 flex flex-col justify-between hover:border-[#1F6E8C]/30 hover:shadow-md transition gap-4"
                    >
                      <div className="space-y-3">
                        {/* CATEGORY & URGENCY PILL */}
                        <div className="flex items-center justify-between gap-2">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span className="text-[11px] font-bold bg-slate-100 text-slate-700 px-2.5 py-0.5 rounded-lg">
                              {task.category}
                            </span>
                            {tenantBadge.isOrganization && (
                              <span className="inline-flex items-center gap-1 text-[10px] font-bold bg-sky-50 text-[#0F566B] px-2 py-0.5 rounded-lg border border-sky-200">
                                <Building2 className="w-3 h-3" />
                                <span>{tenantBadge.label}</span>
                              </span>
                            )}
                          </div>
                          <UrgencyBadge urgency={task.urgency} />
                        </div>

                        {/* TITLE & LOCATION */}
                        <div>
                          <h3 className="font-bold text-slate-900 line-clamp-2 text-sm sm:text-base">
                            {task.title}
                          </h3>
                          <p className="text-xs text-slate-500 flex items-center gap-1 mt-1">
                            <MapPin className="w-3.5 h-3.5 text-slate-400 flex-shrink-0" />
                            <span>{task.location || task.district || "Sri Lanka"}</span>
                          </p>
                        </div>

                        {/* BUDGET & APPLICANTS */}
                        <div className="flex items-center justify-between pt-1">
                          <span className="text-base sm:text-lg font-extrabold text-[#1F6E8C]">
                            Rs. {Number(task.budget || 0).toLocaleString()}
                          </span>
                          <span className="text-xs font-semibold text-slate-400 flex items-center gap-1">
                            <Users className="w-3.5 h-3.5" />
                            {task.applicationCount || 0} {t("applicationsCount")}
                          </span>
                        </div>

                        {/* AI MATCH CARD */}
                        <div className="p-3 rounded-2xl bg-gradient-to-r from-blue-50/60 to-sky-50/40 border border-blue-100/80 space-y-1">
                          <div className="flex items-center justify-between">
                            <span className="text-[11px] font-extrabold text-[#1F6E8C] flex items-center gap-1">
                              <Sparkles className="w-3.5 h-3.5" />
                              {matchScore}% Match
                            </span>
                            <span className="text-[10px] text-slate-400 font-semibold">AI Match</span>
                          </div>
                          <p className="text-[11px] text-slate-600 line-clamp-2 leading-tight">
                            {task.aiMatchExplanation || "Based on your verified skills and location."}
                          </p>
                        </div>
                      </div>

                      {/* ACTION BUTTONS */}
                      <div className="flex items-center gap-2 pt-2 border-t border-slate-100">
                        <button
                          type="button"
                          onClick={() => setDetailsTask(task)}
                          className="flex-1 flex items-center justify-center gap-1 py-2.5 bg-slate-50 hover:bg-slate-100 text-slate-700 text-xs font-bold rounded-xl border border-slate-200 transition"
                        >
                          <Eye className="w-3.5 h-3.5" />
                          <span>{t("viewDetails")}</span>
                        </button>

                        {task.alreadyApplied ? (
                          <button
                            disabled
                            className="flex-1 py-2.5 bg-emerald-50 text-emerald-700 text-xs font-bold rounded-xl border border-emerald-200 flex items-center justify-center gap-1"
                          >
                            <CheckCircle2 className="w-3.5 h-3.5" />
                            <span>{t("alreadyApplied")}</span>
                          </button>
                        ) : (
                          <button
                            type="button"
                            onClick={() => handleOpenApplyModal(task)}
                            className="flex-1 py-2.5 bg-[#1F6E8C] hover:bg-[#195a73] text-white text-xs font-bold rounded-xl transition shadow-sm"
                          >
                            {t("applyNow")}
                          </button>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}

            {/* PAGINATION CONTROLS */}
            {totalPages > 1 && (
              <div className="flex items-center justify-between p-4 bg-white rounded-2xl border border-slate-100 shadow-sm text-xs font-bold text-slate-600">
                <button
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  disabled={page === 1}
                  className="flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-200 hover:bg-slate-50 disabled:opacity-40"
                >
                  <ChevronLeft className="w-4 h-4" />
                  <span>Previous</span>
                </button>

                <span>Page {page} of {totalPages}</span>

                <button
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  disabled={page === totalPages}
                  className="flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-200 hover:bg-slate-50 disabled:opacity-40"
                >
                  <span>Next</span>
                  <ChevronRight className="w-4 h-4" />
                </button>
              </div>
            )}

          </main>
        </div>

      </div>

      {/* MODAL 1: TASK DETAILS MODAL */}
      {detailsTask && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="w-full max-w-xl rounded-3xl bg-white p-6 sm:p-8 shadow-2xl space-y-5 max-h-[90vh] overflow-y-auto">
            <div className="flex items-start justify-between gap-3 pb-3 border-b border-slate-100">
              <div>
                <span className="text-[11px] font-bold bg-slate-100 text-slate-700 px-2.5 py-0.5 rounded">
                  {detailsTask.category}
                </span>
                <h2 className="text-xl font-extrabold text-slate-900 mt-1">
                  {detailsTask.title}
                </h2>
              </div>
              <button
                onClick={() => setDetailsTask(null)}
                className="p-2 text-slate-400 hover:text-slate-600 rounded-lg"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="space-y-3 text-xs text-slate-600">
              <div className="flex items-center justify-between p-3 bg-slate-50 rounded-2xl">
                <div>
                  <p className="text-[10px] text-slate-400 font-bold uppercase">Budget</p>
                  <p className="text-base font-extrabold text-[#1F6E8C]">
                    Rs. {Number(detailsTask.budget || 0).toLocaleString()} LKR
                  </p>
                </div>
                <div>
                  <p className="text-[10px] text-slate-400 font-bold uppercase">Urgency</p>
                  <UrgencyBadge urgency={detailsTask.urgency} />
                </div>
              </div>

              <div>
                <h4 className="font-bold text-slate-900 mb-1">{t("description")}</h4>
                <p className="leading-relaxed whitespace-pre-line bg-slate-50 p-3 rounded-2xl border border-slate-100">
                  {detailsTask.description}
                </p>
              </div>

              <div>
                <h4 className="font-bold text-slate-900 mb-1">Service Location</h4>
                <p className="flex items-center gap-1 font-semibold text-slate-800">
                  <MapPin className="w-3.5 h-3.5 text-[#1F6E8C]" />
                  {detailsTask.location || detailsTask.district || "Sri Lanka"}
                </p>
                <p className="text-[11px] text-slate-400 italic mt-0.5">
                  {t("privacyProtectedLocation")}
                </p>
              </div>

              {/* AI Match Explanation */}
              <div className="p-3.5 bg-blue-50/60 rounded-2xl border border-blue-100 space-y-1">
                <p className="font-bold text-[#1F6E8C] flex items-center gap-1">
                  <Sparkles className="w-3.5 h-3.5" />
                  AI Match Recommendation ({detailsTask.aiMatchPercentage || 85}%)
                </p>
                <p className="text-slate-700">
                  {detailsTask.aiMatchExplanation || "Based on your verified skills and location."}
                </p>
              </div>
            </div>

            <div className="flex items-center justify-end gap-2 pt-3 border-t border-slate-100">
              <button
                type="button"
                onClick={() => setDetailsTask(null)}
                className="px-4 py-2.5 text-xs font-semibold text-slate-600 hover:text-slate-800"
              >
                {t("close")}
              </button>
              {!detailsTask.alreadyApplied && (
                <button
                  type="button"
                  onClick={() => {
                    const tToApply = detailsTask;
                    setDetailsTask(null);
                    handleOpenApplyModal(tToApply);
                  }}
                  className="px-6 py-2.5 bg-[#1F6E8C] hover:bg-[#195a73] text-white text-xs font-bold rounded-xl transition"
                >
                  {t("applyNow")}
                </button>
              )}
            </div>
          </div>
        </div>
      )}

      {/* MODAL 2: APPLICATION SUBMISSION MODAL */}
      {applyTask && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="w-full max-w-lg rounded-3xl bg-white p-6 sm:p-8 shadow-2xl space-y-5 max-h-[90vh] overflow-y-auto">
            <div className="flex items-start justify-between gap-3 pb-3 border-b border-slate-100">
              <div>
                <span className="text-[10px] bg-blue-50 text-[#1F6E8C] font-bold px-2.5 py-0.5 rounded">
                  {applyTask.category}
                </span>
                <h2 className="text-xl font-extrabold text-slate-900 mt-1">
                  {t("submitProposal")}
                </h2>
                <p className="text-xs text-slate-500 mt-0.5">{applyTask.title}</p>
              </div>
              <button
                onClick={() => setApplyTask(null)}
                className="p-2 text-slate-400 hover:text-slate-600 rounded-lg"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleSubmitApplication} className="space-y-4 text-xs">
              <div>
                <label className="block font-bold text-slate-700 mb-1">
                  {t("proposedPriceLkr")} <span className="text-red-500">*</span>
                </label>
                <div className="relative">
                  <span className="absolute left-3 top-2.5 font-bold text-slate-400">Rs.</span>
                  <input
                    type="number"
                    value={proposalData.proposed_price}
                    onChange={(e) => setProposalData({ ...proposalData, proposed_price: e.target.value })}
                    className="w-full pl-10 pr-3 py-2.5 rounded-xl border border-slate-200 outline-none focus:border-[#1F6E8C] font-bold text-slate-800"
                    required
                  />
                </div>
                <p className="text-[10px] text-slate-400 mt-0.5">Client Budget: Rs. {Number(applyTask.budget || 0).toLocaleString()} LKR</p>
              </div>

              <div>
                <label className="block font-bold text-slate-700 mb-1">
                  {t("coverMessage")} <span className="text-red-500">*</span>
                </label>
                <textarea
                  rows={3}
                  value={proposalData.proposal_message}
                  onChange={(e) => setProposalData({ ...proposalData, proposal_message: e.target.value })}
                  placeholder="Introduce your relevant experience or toolsets for this specific job..."
                  className="w-full p-3 rounded-xl border border-slate-200 outline-none focus:border-[#1F6E8C]"
                  required
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block font-bold text-slate-700 mb-1">
                    {t("availableDateTime")}
                  </label>
                  <input
                    type="text"
                    value={proposalData.available_time}
                    onChange={(e) => setProposalData({ ...proposalData, available_time: e.target.value })}
                    className="w-full p-2.5 rounded-xl border border-slate-200 outline-none focus:border-[#1F6E8C]"
                  />
                </div>
                <div>
                  <label className="block font-bold text-slate-700 mb-1">
                    {t("estimatedDuration")}
                  </label>
                  <input
                    type="text"
                    value={proposalData.estimated_duration}
                    onChange={(e) => setProposalData({ ...proposalData, estimated_duration: e.target.value })}
                    className="w-full p-2.5 rounded-xl border border-slate-200 outline-none focus:border-[#1F6E8C]"
                  />
                </div>
              </div>

              <div className="flex items-center justify-end gap-2 pt-3 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setApplyTask(null)}
                  className="px-4 py-2.5 text-xs font-semibold text-slate-600 hover:text-slate-800"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={applying}
                  className="px-6 py-2.5 bg-[#1F6E8C] hover:bg-[#195a73] text-white text-xs font-bold rounded-xl transition shadow-sm disabled:opacity-50"
                >
                  {applying ? t("submittingApplication") : t("submitProposal")}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MOBILE FILTERS DRAWER */}
      {mobileFilterOpen && (
        <div className="fixed inset-0 z-50 flex bg-black/50 lg:hidden">
          <div className="w-4/5 max-w-xs bg-white p-6 h-full overflow-y-auto space-y-5">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <span className="font-bold text-sm text-slate-900">Filters</span>
              <button onClick={() => setMobileFilterOpen(false)} className="p-1">
                <X className="w-5 h-5 text-slate-400" />
              </button>
            </div>

            <div className="space-y-4 text-xs">
              <div>
                <label className="block font-bold text-slate-700 mb-1">{t("category")}</label>
                <select
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="w-full rounded-xl border p-2.5 bg-white"
                >
                  <option value="">{t("allCategories")}</option>
                  {CATEGORIES.map((c) => (
                    <option key={c} value={c}>{c}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block font-bold text-slate-700 mb-1">{t("district")}</label>
                <select
                  value={district}
                  onChange={(e) => setDistrict(e.target.value)}
                  className="w-full rounded-xl border p-2.5 bg-white"
                >
                  <option value="">{t("allDistricts")}</option>
                  {SRI_LANKA_DISTRICTS.map((d) => (
                    <option key={d} value={d}>{d}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block font-bold text-slate-700 mb-1">{t("urgency")}</label>
                <select
                  value={urgency}
                  onChange={(e) => setUrgency(e.target.value)}
                  className="w-full rounded-xl border p-2.5 bg-white"
                >
                  <option value="">All Urgency Levels</option>
                  <option value="LOW">Low</option>
                  <option value="MEDIUM">Medium</option>
                  <option value="HIGH">High</option>
                  <option value="EMERGENCY">Emergency</option>
                </select>
              </div>

              <div className="pt-4 flex gap-2">
                <button
                  type="button"
                  onClick={handleResetFilters}
                  className="flex-1 py-2 bg-slate-100 text-slate-700 font-bold rounded-xl"
                >
                  Reset
                </button>
                <button
                  type="button"
                  onClick={() => setMobileFilterOpen(false)}
                  className="flex-1 py-2 bg-[#1F6E8C] text-white font-bold rounded-xl"
                >
                  Apply
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

    </div>
  );
}

function UrgencyBadge({ urgency }) {
  const u = String(urgency || "MEDIUM").toUpperCase();
  const config = {
    LOW: "bg-slate-100 text-slate-600 border-slate-200",
    MEDIUM: "bg-blue-50 text-blue-700 border-blue-200",
    HIGH: "bg-amber-50 text-amber-800 border-amber-200",
    EMERGENCY: "bg-rose-50 text-rose-700 border-rose-200 animate-pulse",
  }[u] || "bg-slate-100 text-slate-600 border-slate-200";

  return (
    <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full border ${config}`}>
      {u}
    </span>
  );
}