import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Sparkles, Mic, MapPin, AlertCircle, CheckCircle2, ShieldCheck } from "lucide-react";
import { createTask, aiUnderstandTask, aiPredictPrice } from "../services/api";
import { useLanguage } from "../context/LanguageContext";

const SRI_LANKA_DISTRICTS = [
  "Colombo", "Gampaha", "Kalutara", "Kandy", "Matale", "Nuwara Eliya",
  "Galle", "Matara", "Hambantota", "Jaffna", "Kilinochchi", "Mannar",
  "Vavuniya", "Mullaitivu", "Batticaloa", "Ampara", "Trincomalee",
  "Kurunegala", "Puttalam", "Anuradhapura", "Polonnaruwa", "Badulla",
  "Monaragala", "Ratnapura", "Kegalle",
];

const CATEGORIES = [
  "Plumbing", "Electrical", "AC Repair", "Carpentry", "Painting",
  "Cleaning", "IT Support", "Appliance Repair", "Tutoring",
  "Gardening", "Moving", "Vehicle Assistance", "General Labour", "Other",
];

export default function PostTask() {
  const navigate = useNavigate();
  const { t } = useLanguage();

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
  });

  const [aiInputText, setAiInputText] = useState("");
  const [aiAnalyzing, setAiAnalyzing] = useState(false);
  const [aiPriceInfo, setAiPriceInfo] = useState(null);
  const [aiSkills, setAiSkills] = useState([]);
  const [loading, setLoading] = useState(false);
  const [errorBanner, setErrorBanner] = useState("");
  const [successBanner, setSuccessBanner] = useState("");

  const handleChange = (e) => {
    setFormData((prev) => ({
      ...prev,
      [e.target.name]: e.target.value,
    }));
  };

  // ── AI Smart Assistant ──────────────────────────────────────────────────────
  const handleAiAnalyze = async () => {
    const textToAnalyze = aiInputText.trim() || formData.description.trim();
    if (!textToAnalyze) {
      setErrorBanner("Please enter a short description of the problem in English, Tamil, or Sinhala.");
      return;
    }

    try {
      setAiAnalyzing(true);
      setErrorBanner("");

      // 1. Multilingual Task Understanding
      const aiResult = await aiUnderstandTask(textToAnalyze);

      const detectedCat = aiResult.category || "General Labour";
      const detectedUrg = aiResult.urgency || "MEDIUM";
      const detectedDistrict = aiResult.detected_district || formData.district || "Colombo";

      setAiSkills(aiResult.required_skills || []);

      // 2. Dynamic Fair Price Estimate
      const priceResult = await aiPredictPrice({
        category: detectedCat,
        subcategory: aiResult.subcategory,
        urgency: detectedUrg,
        district: detectedDistrict,
        duration_hours: aiResult.estimated_duration_hours || 2.0,
      });

      setAiPriceInfo(priceResult);

      setFormData((prev) => ({
        ...prev,
        title: prev.title || `${detectedCat}: ${aiResult.subcategory || "Service Request"}`,
        description: textToAnalyze,
        category: detectedCat,
        urgency: detectedUrg,
        district: detectedDistrict,
        budget: prev.budget || String(priceResult.recommended_price_lkr || 3500),
      }));

      setSuccessBanner(
        `AI Analyzed: Detected ${detectedCat} (${aiResult.subcategory}) with ${Math.round(
          (aiResult.model_confidence || 0.85) * 100
        )}% confidence.`
      );
    } catch (err) {
      console.error("AI Analysis error:", err);
      setErrorBanner(err.message || "Failed to analyze task with AI.");
    } finally {
      setAiAnalyzing(false);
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
    };

    try {
      setLoading(true);
      const res = await createTask(payload);
      setSuccessBanner(res?.message || "Task posted successfully! Matching verified workers...");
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
    <div className="min-h-[calc(100vh-72px)] bg-slate-50 py-8 px-4 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-3xl space-y-6">

        {/* HEADER */}
        <div className="rounded-3xl bg-white p-6 sm:p-8 shadow-sm border border-slate-100">
          <div className="flex items-center gap-3">
            <div className="p-3 bg-blue-50 text-[#1F6E8C] rounded-2xl">
              <Sparkles className="w-6 h-6" />
            </div>
            <div>
              <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900">
                {t("postNewTask")}
              </h1>
              <p className="text-sm text-slate-500 mt-1">
                Post your requirement and connect with verified local technicians across Sri Lanka.
              </p>
            </div>
          </div>
        </div>

        {/* NOTIFICATIONS */}
        {errorBanner && (
          <div className="flex items-center gap-2 p-4 bg-red-50 border border-red-200 text-red-700 rounded-2xl text-sm font-medium">
            <AlertCircle className="w-5 h-5 flex-shrink-0" />
            <span>{errorBanner}</span>
          </div>
        )}
        {successBanner && (
          <div className="flex items-center gap-2 p-4 bg-emerald-50 border border-emerald-200 text-emerald-700 rounded-2xl text-sm font-medium">
            <CheckCircle2 className="w-5 h-5 flex-shrink-0" />
            <span>{successBanner}</span>
          </div>
        )}

        {/* AI SMART COMPOSER BANNER */}
        <div className="rounded-3xl bg-gradient-to-r from-[#1F6E8C]/10 via-sky-50 to-blue-50 p-6 border border-[#1F6E8C]/20 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-[#1F6E8C] font-bold text-sm">
              <Sparkles className="w-4 h-4" />
              <span>{t("aiTaskComposer")}</span>
            </div>
            <span className="text-xs bg-white text-[#1F6E8C] px-2.5 py-1 rounded-full font-semibold border border-blue-100 shadow-sm">
              Multilingual (EN / தமிழ் / සිංහල)
            </span>
          </div>
          <p className="text-xs sm:text-sm text-slate-600">
            Type or paste your problem in any language. Our AI will automatically classify the category, detect urgency, and estimate a fair price.
          </p>
          <div className="flex flex-col sm:flex-row gap-2">
            <input
              type="text"
              value={aiInputText}
              onChange={(e) => setAiInputText(e.target.value)}
              placeholder="e.g. Bathroom pipe leak in Moratuwa urgent repair"
              className="flex-1 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm outline-none focus:border-[#1F6E8C] focus:ring-1 focus:ring-[#1F6E8C]"
            />
            <button
              type="button"
              onClick={handleAiAnalyze}
              disabled={aiAnalyzing}
              className="flex items-center justify-center gap-2 rounded-xl bg-[#1F6E8C] px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-[#195a73] transition disabled:opacity-50"
            >
              <Sparkles className="w-4 h-4" />
              {aiAnalyzing ? "Analyzing..." : "Auto-Fill with AI"}
            </button>
          </div>
        </div>

        {/* AI PRICE ADVICE CARD */}
        {aiPriceInfo && (
          <div className="rounded-2xl bg-white p-5 border border-sky-200 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="space-y-1">
              <div className="flex items-center gap-2 text-xs font-bold text-sky-700 uppercase tracking-wider">
                <ShieldCheck className="w-4 h-4" />
                <span>{t("aiPriceAdvisor")}</span>
              </div>
              <p className="text-lg font-extrabold text-slate-900">
                Rs. {aiPriceInfo.recommended_price_lkr?.toLocaleString()}{" "}
                <span className="text-xs font-normal text-slate-500">
                  (Estimated Range: Rs. {aiPriceInfo.min_price_lkr?.toLocaleString()} – Rs. {aiPriceInfo.max_price_lkr?.toLocaleString()})
                </span>
              </p>
              {aiSkills.length > 0 && (
                <p className="text-xs text-slate-500">
                  Required skills: <span className="font-semibold text-slate-700">{aiSkills.join(", ")}</span>
                </p>
              )}
            </div>
            <button
              type="button"
              onClick={handleApplyAiBudget}
              className="px-4 py-2 bg-sky-100 hover:bg-sky-200 text-sky-800 text-xs font-bold rounded-xl transition self-start sm:self-center"
            >
              Apply Recommended Price
            </button>
          </div>
        )}

        {/* MAIN TASK FORM */}
        <form onSubmit={handleSubmit} className="rounded-3xl bg-white p-6 sm:p-8 shadow-sm border border-slate-100 space-y-6">

          {/* TITLE */}
          <div>
            <label className="block text-sm font-bold text-slate-700 mb-1">
              Task Title <span className="text-red-500">*</span>
            </label>
            <input
              type="text"
              name="title"
              value={formData.title}
              onChange={handleChange}
              placeholder="e.g. Fix leaking bathroom pipe"
              className="w-full rounded-xl border border-slate-200 px-4 py-3 text-sm outline-none focus:border-[#1F6E8C] focus:ring-1 focus:ring-[#1F6E8C]"
              required
            />
          </div>

          {/* CATEGORY & URGENCY */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-bold text-slate-700 mb-1">
                {t("category")} <span className="text-red-500">*</span>
              </label>
              <select
                name="category"
                value={formData.category}
                onChange={handleChange}
                className="w-full rounded-xl border border-slate-200 px-4 py-3 text-sm outline-none focus:border-[#1F6E8C] focus:ring-1 focus:ring-[#1F6E8C] bg-white"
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
              <label className="block text-sm font-bold text-slate-700 mb-1">
                {t("urgency")}
              </label>
              <select
                name="urgency"
                value={formData.urgency}
                onChange={handleChange}
                className="w-full rounded-xl border border-slate-200 px-4 py-3 text-sm outline-none focus:border-[#1F6E8C] focus:ring-1 focus:ring-[#1F6E8C] bg-white font-semibold text-slate-700"
              >
                <option value="LOW">Low (Flexible timing)</option>
                <option value="MEDIUM">Medium (Within 1–2 days)</option>
                <option value="HIGH">High (Today / Priority)</option>
                <option value="EMERGENCY">Emergency (Immediate)</option>
              </select>
            </div>
          </div>

          {/* BUDGET */}
          <div>
            <label className="block text-sm font-bold text-slate-700 mb-1">
              {t("budget")} <span className="text-red-500">*</span>
            </label>
            <div className="relative">
              <span className="absolute left-4 top-3.5 text-sm font-bold text-slate-400">Rs.</span>
              <input
                type="number"
                name="budget"
                value={formData.budget}
                onChange={handleChange}
                placeholder="3500"
                min="500"
                step="100"
                className="w-full rounded-xl border border-slate-200 pl-12 pr-4 py-3 text-sm outline-none focus:border-[#1F6E8C] focus:ring-1 focus:ring-[#1F6E8C] font-semibold text-slate-800"
                required
              />
            </div>
          </div>

          {/* DISTRICT & TOWN */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-bold text-slate-700 mb-1">
                {t("district")} <span className="text-red-500">*</span>
              </label>
              <select
                name="district"
                value={formData.district}
                onChange={handleChange}
                className="w-full rounded-xl border border-slate-200 px-4 py-3 text-sm outline-none focus:border-[#1F6E8C] focus:ring-1 focus:ring-[#1F6E8C] bg-white"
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
              <label className="block text-sm font-bold text-slate-700 mb-1">
                {t("town")}
              </label>
              <input
                type="text"
                name="town"
                value={formData.town}
                onChange={handleChange}
                placeholder="e.g. Moratuwa / Nugegoda"
                className="w-full rounded-xl border border-slate-200 px-4 py-3 text-sm outline-none focus:border-[#1F6E8C] focus:ring-1 focus:ring-[#1F6E8C]"
              />
            </div>
          </div>

          {/* ADDRESS & CONTACT */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-bold text-slate-700 mb-1">
                Street Address / Landmark
              </label>
              <input
                type="text"
                name="address"
                value={formData.address}
                onChange={handleChange}
                placeholder="e.g. 24/A Galle Road"
                className="w-full rounded-xl border border-slate-200 px-4 py-3 text-sm outline-none focus:border-[#1F6E8C] focus:ring-1 focus:ring-[#1F6E8C]"
              />
            </div>

            <div>
              <label className="block text-sm font-bold text-slate-700 mb-1">
                Contact Phone
              </label>
              <input
                type="tel"
                name="contact_number"
                value={formData.contact_number}
                onChange={handleChange}
                placeholder="07X XXXXXXX"
                className="w-full rounded-xl border border-slate-200 px-4 py-3 text-sm outline-none focus:border-[#1F6E8C] focus:ring-1 focus:ring-[#1F6E8C]"
              />
            </div>
          </div>

          {/* DESCRIPTION */}
          <div>
            <label className="block text-sm font-bold text-slate-700 mb-1">
              {t("description")} <span className="text-red-500">*</span>
            </label>
            <textarea
              name="description"
              rows={4}
              value={formData.description}
              onChange={handleChange}
              placeholder="Describe the task details, required repairs, materials needed, or preferred times..."
              className="w-full rounded-xl border border-slate-200 px-4 py-3 text-sm outline-none focus:border-[#1F6E8C] focus:ring-1 focus:ring-[#1F6E8C]"
              required
            />
          </div>

          {/* SUBMIT BUTTON */}
          <div className="pt-2 flex items-center justify-end gap-3">
            <button
              type="button"
              onClick={() => navigate("/client-dashboard")}
              className="px-5 py-3 text-sm font-semibold text-slate-600 hover:text-slate-800 transition"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={loading}
              className="flex items-center gap-2 rounded-xl bg-[#1F6E8C] px-8 py-3.5 text-sm font-bold text-white shadow-md hover:bg-[#195a73] transition disabled:opacity-50"
            >
              {loading ? "Publishing Task..." : "Publish Task"}
            </button>
          </div>
        </form>

      </div>
    </div>
  );
}