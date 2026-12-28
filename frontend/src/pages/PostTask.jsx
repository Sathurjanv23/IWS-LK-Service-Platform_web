import { useState, useRef } from "react";
import { useNavigate } from "react-router-dom";
import {
  Sparkles,
  MapPin,
  AlertCircle,
  CheckCircle2,
  ShieldCheck,
  HelpCircle,
  ArrowRight,
  Info,
  Clock,
  Layers,
  DollarSign,
  Briefcase,
  Building2,
} from "lucide-react";
import { createTask, aiUnderstandTask, aiPredictPrice } from "../services/api";
import { useAuth } from "../context/useAuth";
import { useLanguage } from "../context/useLanguage";
import { SRI_LANKA_DISTRICTS } from "../data/sriLankaLocations";

const CATEGORIES = [
  "IT",
  "Plumbing",
  "Electrical",
  "AC Repair",
  "Carpentry",
  "Painting",
  "Cleaning",
  "Education & Tutoring",
  "Appliance Repair",
  "Gardening",
  "Moving & Delivery",
  "Vehicle Assistance",
  "General Labour",
  "Other",
];

export default function PostTask() {
  const navigate = useNavigate();
  const { workspace } = useAuth();
  const { t } = useLanguage();
  const activeOrg = workspace?.mode === "organization" ? workspace?.activeOrganization : null;

  const [formData, setFormData] = useState({
    title: "",
    description: "",
    category: "",
    budget: "",
    urgency: "MEDIUM",
    district: "Colombo",
    town: "",
    address: "",
    contact_number: "",
    visibility: "marketplace_public",
  });

  const [aiInputText, setAiInputText] = useState("");
  const [aiAnalyzing, setAiAnalyzing] = useState(false);
  const [aiPriceInfo, setAiPriceInfo] = useState(null);
  const [aiSkills, setAiSkills] = useState([]);
  const [aiClarification, setAiClarification] = useState(null);
  const [loading, setLoading] = useState(false);
  const [errorBanner, setErrorBanner] = useState("");
  const [successBanner, setSuccessBanner] = useState("");

  // Request race-condition sequence guard
  const requestSeqRef = useRef(0);

  const handleChange = (e) => {
    setFormData((prev) => ({
      ...prev,
      [e.target.name]: e.target.value,
    }));
    setErrorBanner("");
  };

  // ── AI Task Composer Pipeline ───────────────────────────────────────────────
  const handleAiAnalyze = async () => {
    const textToAnalyze = (aiInputText || formData.description || "").trim();
    if (!textToAnalyze) {
      setErrorBanner("Please describe the service you need in English, Tamil, or Sinhala.");
      return;
    }

    // Advance sequence ID and reset older predictions
    const currentSeq = ++requestSeqRef.current;
    setAiAnalyzing(true);
    setErrorBanner("");
    setSuccessBanner("");
    setAiPriceInfo(null);
    setAiClarification(null);
    setAiSkills([]);

    try {
      // 1. Multilingual Task Understanding (NLP classification & entity extraction)
      const aiResult = await aiUnderstandTask(textToAnalyze);

      // Discard stale responses if a newer request was dispatched
      if (currentSeq !== requestSeqRef.current) return;

      const detectedCat = aiResult.category || "General Labour";
      const detectedSubcat = aiResult.subcategory || "General Assistance";
      const detectedUrg = aiResult.urgency || "MEDIUM";
      const detectedDistrict = aiResult.detected_district || formData.district || "Colombo";
      const detectedSkills = aiResult.required_skills || [];

      setAiSkills(detectedSkills);

      // Check if input requires clarification
      if (aiResult.needs_clarification) {
        setAiClarification({
          category: detectedCat,
          subcategory: detectedSubcat,
          message: aiResult.clarification_message,
          missingInfo: aiResult.missing_information || [],
          confidence: aiResult.confidence || 0.60,
        });

        // Set high-level category & clean suggested title without forcing arbitrary price
        setFormData((prev) => ({
          ...prev,
          category: detectedCat,
          title: prev.title || aiResult.suggested_title || `${detectedCat} Service`,
          description: textToAnalyze,
          urgency: detectedUrg,
          district: detectedDistrict,
        }));

        setSuccessBanner(
          `AI Identified: ${detectedCat} (${detectedSubcat}). Please review missing details below for an accurate price.`
        );
      } else {
        // Detailed input: verified price estimate
        let priceResult = aiResult.price_estimate;
        if (!priceResult) {
          priceResult = await aiPredictPrice({
            category: detectedCat,
            subcategory: detectedSubcat,
            urgency: detectedUrg,
            district: detectedDistrict,
            duration_hours: aiResult.estimated_duration_hours || 2.0,
          });
        }

        if (currentSeq !== requestSeqRef.current) return;

        setAiPriceInfo(priceResult);

        setFormData((prev) => ({
          ...prev,
          category: detectedCat,
          title: prev.title || aiResult.suggested_title || `${detectedCat}: ${detectedSubcat}`,
          description: textToAnalyze,
          urgency: detectedUrg,
          district: detectedDistrict,
          budget: prev.budget || String(priceResult?.recommended_price_lkr || 3500),
        }));

        setSuccessBanner(
          `AI Analyzed: Detected ${detectedCat} (${detectedSubcat}) with ${Math.round(
            (aiResult.confidence || 0.88) * 100
          )}% confidence.`
        );
      }
    } catch (err) {
      if (currentSeq !== requestSeqRef.current) return;
      console.error("AI Analysis error:", err);
      setErrorBanner(
        "We could not analyze this task automatically. You can continue by completing the fields manually."
      );
    } finally {
      if (currentSeq === requestSeqRef.current) {
        setAiAnalyzing(false);
      }
    }
  };

  const handleApplyAiBudget = () => {
    if (aiPriceInfo?.recommended_price_lkr) {
      setFormData((prev) => ({
        ...prev,
        budget: String(aiPriceInfo.recommended_price_lkr),
      }));
    }
  };

  // ── Form Submission ─────────────────────────────────────────────────────────
  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorBanner("");
    setSuccessBanner("");

    const town = String(formData.town || "").trim();
    const district = String(formData.district || "").trim();
    const budgetVal = Number(formData.budget);

    if (!formData.title.trim() || !formData.description.trim() || !formData.category || !formData.district) {
      setErrorBanner("Please fill in all required task details.");
      return;
    }

    if (!budgetVal || budgetVal < 500) {
      setErrorBanner("Please enter a valid budget in LKR (minimum Rs. 500).");
      return;
    }

    const payload = {
      title: formData.title.trim(),
      description: formData.description.trim(),
      category: formData.category.trim(),
      budget: budgetVal,
      urgency: formData.urgency.toUpperCase(),
      district: district || "Colombo",
      town: town || district,
      address: formData.address.trim(),
      contact_number: formData.contact_number.trim(),
      ...(activeOrg ? { visibility: formData.visibility } : {}),
    };

    try {
      setLoading(true);
      const res = await createTask(payload);
      setSuccessBanner(res?.message || "Task posted successfully! Matching verified service providers...");
      setTimeout(() => {
        navigate("/client-dashboard");
      }, 1200);
    } catch (err) {
      console.error("Task post error:", err);
      setErrorBanner(err.message || "Failed to create task.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-[calc(100vh-72px)] bg-slate-50 py-8 px-4 sm:px-6 lg:px-8 font-sans">
      <div className="mx-auto max-w-3xl space-y-6">

        {/* HEADER */}
        <div className="rounded-3xl bg-white p-6 sm:p-8 shadow-sm border border-slate-200/80">
          <div className="flex items-center gap-3.5">
            <div className="p-3 bg-sky-50 text-[#0F566B] rounded-2xl">
              <Sparkles className="w-6 h-6" />
            </div>
            <div>
              <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">
                {t("postNewTask") || "Post a New Task"}
              </h1>
              <p className="text-xs sm:text-sm text-slate-500 font-medium mt-0.5">
                Describe your requirement and connect with verified professionals across Sri Lanka.
              </p>
            </div>
          </div>
        </div>

        {/* NOTIFICATIONS */}
        {errorBanner && (
          <div className="flex items-start gap-2.5 p-4 bg-rose-50 border border-rose-200 text-rose-800 rounded-2xl text-xs font-semibold animate-in fade-in">
            <AlertCircle className="w-4 h-4 text-rose-600 flex-shrink-0 mt-0.5" />
            <span>{errorBanner}</span>
          </div>
        )}
        {successBanner && (
          <div className="flex items-start gap-2.5 p-4 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-2xl text-xs font-semibold animate-in fade-in">
            <CheckCircle2 className="w-4 h-4 text-emerald-600 flex-shrink-0 mt-0.5" />
            <span>{successBanner}</span>
          </div>
        )}

        {/* AI SMART TASK COMPOSER */}
        <div className="rounded-3xl bg-gradient-to-r from-sky-50 via-slate-50 to-blue-50/50 p-6 border border-sky-100 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-xs font-extrabold text-[#0F566B] uppercase tracking-wider">
              <Sparkles className="w-4 h-4 text-[#167D95]" />
              <span>Describe the service you need</span>
            </div>
            <span className="text-[11px] bg-white text-[#0F566B] px-3 py-1 rounded-full font-extrabold border border-sky-100 shadow-sm">
              Trilingual (English • தமிழ் • සිංහල)
            </span>
          </div>

          <p className="text-xs text-slate-600 font-medium leading-relaxed">
            Enter a description of what you need done. Our AI will classify the category, detect required skills, and guide you with fair market pricing.
          </p>

          <div className="flex flex-col sm:flex-row gap-2.5">
            <input
              type="text"
              value={aiInputText}
              onChange={(e) => setAiInputText(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault();
                  handleAiAnalyze();
                }
              }}
              placeholder="Example: I need a React and FastAPI developer to build an inventory system within four weeks."
              className="flex-1 rounded-2xl border border-slate-200 bg-white px-4 py-3 text-xs font-semibold outline-none focus:border-[#0F566B] shadow-sm"
              disabled={aiAnalyzing}
            />
            <button
              type="button"
              onClick={handleAiAnalyze}
              disabled={aiAnalyzing}
              className="flex items-center justify-center gap-2 rounded-2xl bg-[#0F566B] hover:bg-[#0c4454] px-5 py-3 text-xs font-extrabold text-white shadow-md shadow-[#0F566B]/20 transition disabled:opacity-50"
            >
              <Sparkles className="w-4 h-4" />
              <span>{aiAnalyzing ? "Analyzing..." : "Auto-Fill with AI"}</span>
            </button>
          </div>
        </div>

        {/* CLARIFICATION ADVISORY PANEL (For Short / Ambiguous Inputs) */}
        {aiClarification && (
          <div className="rounded-3xl bg-amber-50/90 border border-amber-200 p-5 shadow-sm space-y-3 animate-in fade-in">
            <div className="flex items-center gap-2 text-xs font-extrabold text-amber-900">
              <Info className="w-4 h-4 text-amber-600 flex-shrink-0" />
              <span>More Details Needed for Accurate Price Estimation</span>
            </div>

            <p className="text-xs text-amber-800 font-medium">
              {aiClarification.message}
            </p>

            {aiClarification.missingInfo?.length > 0 && (
              <div className="space-y-1.5 pt-1">
                <span className="text-[11px] font-bold text-amber-900 uppercase">Suggested additions:</span>
                <div className="flex flex-wrap gap-2">
                  {aiClarification.missingInfo.map((item, idx) => (
                    <span
                      key={idx}
                      className="px-2.5 py-1 bg-white/80 border border-amber-200 text-amber-900 text-[11px] font-semibold rounded-xl"
                    >
                      + {item}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {/* AI FAIR-PRICE ADVISOR CARD (For Detailed Inputs) */}
        {aiPriceInfo && (
          <div className="rounded-3xl bg-white p-5 border border-sky-200 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4 animate-in fade-in">
            <div className="space-y-1.5">
              <div className="flex items-center gap-2 text-xs font-extrabold text-[#0F566B] uppercase tracking-wider">
                <ShieldCheck className="w-4 h-4 text-emerald-600" />
                <span>AI Price Advisor</span>
              </div>
              <p className="text-xl font-black text-slate-900">
                Rs. {aiPriceInfo.recommended_price_lkr?.toLocaleString()}{" "}
                <span className="text-xs font-semibold text-slate-500">
                  (Estimated Benchmark: Rs. {aiPriceInfo.min_price_lkr?.toLocaleString()} – Rs. {aiPriceInfo.max_price_lkr?.toLocaleString()})
                </span>
              </p>
              {aiSkills.length > 0 && (
                <p className="text-xs text-slate-500">
                  Detected skills: <span className="font-bold text-slate-700">{aiSkills.join(", ")}</span>
                </p>
              )}
            </div>
            <button
              type="button"
              onClick={handleApplyAiBudget}
              className="px-4 py-2.5 bg-sky-50 hover:bg-sky-100 text-[#0F566B] border border-sky-200 text-xs font-extrabold rounded-2xl transition self-start sm:self-center shadow-sm"
            >
              Apply Recommended Price
            </button>
          </div>
        )}

        {/* MAIN TASK FORM */}
        <form onSubmit={handleSubmit} className="rounded-3xl bg-white p-6 sm:p-8 shadow-sm border border-slate-200/80 space-y-5 text-xs">

          {/* TITLE */}
          <div>
            <label className="block font-bold text-slate-700 mb-1">
              Task Title <span className="text-rose-500">*</span>
            </label>
            <input
              type="text"
              name="title"
              value={formData.title}
              onChange={handleChange}
              placeholder="e.g. Build React and FastAPI Inventory Management System"
              className="w-full rounded-2xl border border-slate-200 px-4 py-3 font-semibold outline-none focus:border-[#0F566B]"
              required
            />
          </div>

          {/* CATEGORY & URGENCY */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block font-bold text-slate-700 mb-1">
                {t("category")} <span className="text-rose-500">*</span>
              </label>
              <select
                name="category"
                value={formData.category}
                onChange={handleChange}
                className="w-full rounded-2xl border border-slate-200 px-4 py-3 font-semibold outline-none focus:border-[#0F566B] bg-white cursor-pointer"
                required
              >
                <option value="">Select Category</option>
                {CATEGORIES.map((cat) => (
                  <option key={cat} value={cat}>
                    {cat}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block font-bold text-slate-700 mb-1">
                {t("urgency")}
              </label>
              <select
                name="urgency"
                value={formData.urgency}
                onChange={handleChange}
                className="w-full rounded-2xl border border-slate-200 px-4 py-3 font-semibold outline-none focus:border-[#0F566B] bg-white cursor-pointer"
              >
                <option value="LOW">Low (Flexible timing)</option>
                <option value="MEDIUM">Medium (Within 1–2 days)</option>
                <option value="HIGH">High (Today / Priority)</option>
                <option value="EMERGENCY">Emergency (Immediate)</option>
              </select>
            </div>
          </div>

          {/* DESCRIPTION */}
          {activeOrg && (
            <div className="p-4 rounded-2xl bg-sky-50/80 border border-sky-200 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="flex items-center gap-2 text-xs text-[#0F566B] font-bold">
                <Building2 className="w-4 h-4 shrink-0" />
                <span>
                  {t("orgScopeLabel") || "Workspace"}: {activeOrg.display_name}
                </span>
              </div>
              <div className="sm:w-64">
                <label htmlFor="post-task-visibility" className="block text-[11px] font-bold text-slate-600 mb-1">
                  Task Visibility
                </label>
                <select
                  id="post-task-visibility"
                  name="visibility"
                  value={formData.visibility}
                  onChange={handleChange}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold bg-white outline-none focus:border-[#0F566B]"
                >
                  <option value="marketplace_public">Public Marketplace</option>
                  <option value="organization_only">Organization Members Only</option>
                </select>
              </div>
            </div>
          )}

          <div>
            <label className="block font-bold text-slate-700 mb-1">
              {t("description")} <span className="text-rose-500">*</span>
            </label>
            <textarea
              name="description"
              rows={4}
              value={formData.description}
              onChange={handleChange}
              placeholder="Provide specific requirements, technology needed, expected deliverables, and timeline..."
              className="w-full rounded-2xl border border-slate-200 px-4 py-3 font-semibold outline-none focus:border-[#0F566B]"
              required
            />
          </div>

          {/* BUDGET */}
          <div>
            <label className="block font-bold text-slate-700 mb-1">
              {t("budget")} (LKR) <span className="text-rose-500">*</span>
            </label>
            <div className="relative">
              <span className="absolute left-4 top-3.5 text-xs font-bold text-slate-400">Rs.</span>
              <input
                type="number"
                name="budget"
                value={formData.budget}
                onChange={handleChange}
                placeholder="25000"
                min="500"
                step="100"
                className="w-full rounded-2xl border border-slate-200 pl-12 pr-4 py-3 font-extrabold text-slate-900 outline-none focus:border-[#0F566B]"
                required
              />
            </div>
          </div>

          {/* DISTRICT & TOWN */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block font-bold text-slate-700 mb-1">
                {t("district")} <span className="text-rose-500">*</span>
              </label>
              <select
                name="district"
                value={formData.district}
                onChange={handleChange}
                className="w-full rounded-2xl border border-slate-200 px-4 py-3 font-semibold outline-none focus:border-[#0F566B] bg-white cursor-pointer"
                required
              >
                {SRI_LANKA_DISTRICTS.map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block font-bold text-slate-700 mb-1">
                Town / City
              </label>
              <input
                type="text"
                name="town"
                value={formData.town}
                onChange={handleChange}
                placeholder="e.g. Colombo 03 or Remote"
                className="w-full rounded-2xl border border-slate-200 px-4 py-3 font-semibold outline-none focus:border-[#0F566B]"
              />
            </div>
          </div>

          {/* SUBMIT BUTTON */}
          <div className="pt-3">
            <button
              type="submit"
              disabled={loading}
              className="w-full py-4 px-6 bg-[#0F566B] hover:bg-[#0c4454] text-white text-xs font-extrabold rounded-2xl shadow-md shadow-[#0F566B]/20 transition disabled:opacity-50 flex items-center justify-center gap-2"
            >
              {loading ? (
                <>
                  <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
                  <span>Publishing Task...</span>
                </>
              ) : (
                <>
                  <span>Publish Task Requirement</span>
                  <ArrowRight className="w-4 h-4" />
                </>
              )}
            </button>
          </div>
        </form>

      </div>
    </div>
  );
}