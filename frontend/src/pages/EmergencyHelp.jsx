import { useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  AlertTriangle,
  Zap,
  Droplet,
  Key,
  Wrench,
  ShieldCheck,
  PhoneCall,
  MapPin,
  CheckCircle2,
  Clock,
} from "lucide-react";
import { aiEmergencyMatch } from "../services/api";
import { useLanguage } from "../context/LanguageContext";

const EMERGENCY_SERVICES = [
  {
    id: "electrical",
    title: "Electrical Hazard & Short Circuit",
    category: "Electrical",
    icon: <Zap className="w-6 h-6 text-amber-500" />,
    desc: "Sparks, burning smell, tripped breaker, or sudden power outage.",
  },
  {
    id: "plumbing",
    title: "Water Burst & Flooding",
    category: "Plumbing",
    icon: <Droplet className="w-6 h-6 text-sky-500" />,
    desc: "Main water line burst, broken valve, severe bathroom flooding.",
  },
  {
    id: "locksmith",
    title: "Lockout & Security Jam",
    category: "Carpentry",
    icon: <Key className="w-6 h-6 text-indigo-500" />,
    desc: "Locked out of house, broken key in lock, jammed security door.",
  },
  {
    id: "vehicle",
    title: "Vehicle Breakdown & Battery",
    category: "Vehicle Assistance",
    icon: <Wrench className="w-6 h-6 text-emerald-500" />,
    desc: "Dead battery jump start, flat tyre, roadside domestic assistance.",
  },
];

const SRI_LANKA_DISTRICTS = [
  "Colombo", "Gampaha", "Kalutara", "Kandy", "Galle", "Matara",
  "Jaffna", "Kurunegala", "Anuradhapura", "Ratnapura", "Batticaloa",
];

export default function EmergencyHelp() {
  const navigate = useNavigate();
  const { t } = useLanguage();

  const [selectedService, setSelectedService] = useState(EMERGENCY_SERVICES[0]);
  const [district, setDistrict] = useState("Colombo");
  const [description, setDescription] = useState("");
  const [contactNumber, setContactNumber] = useState("");
  const [address, setAddress] = useState("");
  const [loading, setLoading] = useState(false);
  const [matchResult, setMatchResult] = useState(null);
  const [errorBanner, setErrorBanner] = useState("");

  const handleFindEmergencyWorker = async (e) => {
    e.preventDefault();
    setErrorBanner("");

    if (!description.trim() || !contactNumber.trim() || !address.trim()) {
      setErrorBanner("Please enter your emergency location, description, and contact number.");
      return;
    }

    try {
      setLoading(true);
      const res = await aiEmergencyMatch({
        category: selectedService.category,
        district,
        description: description.trim(),
      });
      setMatchResult(res);
    } catch (err) {
      console.error("Emergency match error:", err);
      setErrorBanner(err.message || "Failed to find emergency responders.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-[calc(100vh-72px)] bg-slate-50 py-8 px-4 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-4xl space-y-6">

        {/* SAFETY WARNING BANNER */}
        <div className="rounded-3xl bg-rose-50 border border-rose-200 p-5 sm:p-6 text-rose-900 shadow-sm space-y-2">
          <div className="flex items-center gap-3">
            <AlertTriangle className="w-6 h-6 text-rose-600 flex-shrink-0" />
            <h2 className="text-lg font-extrabold text-rose-950">
              Emergency Response Network — Sri Lanka
            </h2>
          </div>
          <p className="text-xs sm:text-sm text-rose-800 leading-relaxed">
            For domestic hazards (electrical, pipe burst, lockout). If there is immediate threat to human life or active fire, please dial official Sri Lankan emergency lines directly: <strong>Police: 119</strong> | <strong>Ambulance: 1990</strong> | <strong>Fire: 110</strong>.
          </p>
        </div>

        {/* ERROR BANNER */}
        {errorBanner && (
          <div className="p-4 bg-red-50 border border-red-200 text-red-700 text-xs font-bold rounded-2xl">
            {errorBanner}
          </div>
        )}

        {/* STEP 1: SELECT EMERGENCY TYPE */}
        {!matchResult ? (
          <form onSubmit={handleFindEmergencyWorker} className="rounded-3xl bg-white p-6 sm:p-8 shadow-sm border border-slate-100 space-y-6">
            <div>
              <h3 className="text-xl font-extrabold text-slate-900">
                1. Select Emergency Service
              </h3>
              <p className="text-xs text-slate-500 mt-1">
                Verified high-trust technicians on standby for rapid priority dispatch.
              </p>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {EMERGENCY_SERVICES.map((srv) => {
                const isSelected = selectedService.id === srv.id;
                return (
                  <div
                    key={srv.id}
                    onClick={() => setSelectedService(srv)}
                    className={`cursor-pointer rounded-2xl p-4 border transition ${
                      isSelected
                        ? "border-[#1F6E8C] bg-blue-50/50 ring-2 ring-[#1F6E8C]/20 shadow-sm"
                        : "border-slate-200 bg-slate-50/40 hover:border-slate-300"
                    }`}
                  >
                    <div className="flex items-center gap-3">
                      <div className="p-2.5 bg-white rounded-xl shadow-sm border border-slate-100">
                        {srv.icon}
                      </div>
                      <div>
                        <h4 className="font-bold text-sm text-slate-900">{srv.title}</h4>
                        <p className="text-xs text-slate-500 mt-0.5">{srv.desc}</p>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>

            {/* STEP 2: LOCATION & DETAILS */}
            <div className="space-y-4 pt-2 border-t border-slate-100">
              <h3 className="text-lg font-bold text-slate-900">
                2. Your Location & Incident Details
              </h3>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1">
                    District <span className="text-red-500">*</span>
                  </label>
                  <select
                    value={district}
                    onChange={(e) => setDistrict(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 px-4 py-3 text-sm outline-none focus:border-[#1F6E8C] bg-white font-semibold"
                  >
                    {SRI_LANKA_DISTRICTS.map((d) => (
                      <option key={d} value={d}>{d}</option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1">
                    Contact Phone <span className="text-red-500">*</span>
                  </label>
                  <input
                    type="tel"
                    value={contactNumber}
                    onChange={(e) => setContactNumber(e.target.value)}
                    placeholder="07X XXXXXXX"
                    className="w-full rounded-xl border border-slate-200 px-4 py-3 text-sm outline-none focus:border-[#1F6E8C]"
                    required
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1">
                  Exact Address / Landmark <span className="text-red-500">*</span>
                </label>
                <input
                  type="text"
                  value={address}
                  onChange={(e) => setAddress(e.target.value)}
                  placeholder="e.g. 15/3 Temple Road, Mount Lavinia"
                  className="w-full rounded-xl border border-slate-200 px-4 py-3 text-sm outline-none focus:border-[#1F6E8C]"
                  required
                />
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1">
                  Briefly describe the urgent situation <span className="text-red-500">*</span>
                </label>
                <textarea
                  rows={3}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="e.g. Main water pipe cracked in front yard and flooding entrance..."
                  className="w-full rounded-xl border border-slate-200 px-4 py-3 text-sm outline-none focus:border-[#1F6E8C]"
                  required
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full flex items-center justify-center gap-2 rounded-2xl bg-rose-600 hover:bg-rose-700 text-white font-extrabold py-4 shadow-lg transition disabled:opacity-50 text-base"
            >
              <PhoneCall className="w-5 h-5" />
              <span>{loading ? "Matching Nearest Verified Responders..." : "Request Immediate Emergency Dispatch"}</span>
            </button>
          </form>
        ) : (
          /* STEP 3: MATCH RESULTS & DISPATCH CONFIRMATION */
          <div className="rounded-3xl bg-white p-6 sm:p-8 shadow-sm border border-slate-100 space-y-6">
            <div className="flex items-center justify-between p-4 bg-emerald-50 rounded-2xl border border-emerald-200">
              <div className="flex items-center gap-3">
                <CheckCircle2 className="w-6 h-6 text-emerald-600 flex-shrink-0" />
                <div>
                  <h3 className="font-extrabold text-slate-900 text-sm">
                    Priority Dispatch Active — {matchResult.emergency_id}
                  </h3>
                  <p className="text-xs text-slate-600 mt-0.5">
                    Price Protected Rate: <strong className="text-emerald-700">Rs. {matchResult.price_protection_lkr?.toLocaleString()} LKR</strong>
                  </p>
                </div>
              </div>
              <span className="text-xs bg-emerald-600 text-white px-3 py-1 rounded-full font-bold">
                HIGH PRIORITY
              </span>
            </div>

            <div className="p-4 bg-amber-50 rounded-2xl border border-amber-200 text-xs text-amber-900 leading-relaxed font-medium">
              💡 {matchResult.safety_instructions}
            </div>

            <div>
              <h4 className="font-extrabold text-slate-900 text-base mb-3">
                Nearest Verified Emergency Technicians ({district})
              </h4>
              <div className="space-y-3">
                {matchResult.nearest_workers?.map((w) => (
                  <div
                    key={w.worker_id}
                    className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-4 rounded-2xl border border-slate-200 bg-slate-50/60"
                  >
                    <div className="space-y-1">
                      <div className="flex items-center gap-2">
                        <span className="font-extrabold text-sm text-slate-900">{w.name}</span>
                        <span className="text-[10px] bg-blue-100 text-blue-800 font-bold px-2 py-0.5 rounded">
                          {w.match_percentage}% Match
                        </span>
                        <span className="text-[10px] bg-emerald-100 text-emerald-800 font-bold px-2 py-0.5 rounded">
                          Trust Score: {w.trust_score}/100
                        </span>
                      </div>
                      <p className="text-xs text-slate-500">{w.explanation}</p>
                    </div>
                    <button
                      type="button"
                      onClick={() => {
                        alert(`Emergency dispatch alert sent to ${w.name}! They will contact you within 5 minutes.`);
                        navigate("/client-dashboard");
                      }}
                      className="px-5 py-2.5 bg-[#1F6E8C] hover:bg-[#195a73] text-white text-xs font-bold rounded-xl shadow-sm transition whitespace-nowrap"
                    >
                      Dispatch This Worker
                    </button>
                  </div>
                ))}
              </div>
            </div>

            <div className="pt-3 flex justify-between">
              <button
                type="button"
                onClick={() => setMatchResult(null)}
                className="text-xs font-semibold text-slate-600 hover:text-slate-800"
              >
                ← Back to Service Form
              </button>
              <button
                type="button"
                onClick={() => navigate("/client-dashboard")}
                className="px-5 py-2 text-xs font-bold bg-slate-900 text-white rounded-xl hover:bg-slate-800 transition"
              >
                Go to Dashboard
              </button>
            </div>
          </div>
        )}

      </div>
    </div>
  );
}
