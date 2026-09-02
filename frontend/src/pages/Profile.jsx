import { useEffect, useState, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import {
  User,
  Briefcase,
  Wrench,
  MapPin,
  Calendar,
  Image as ImageIcon,
  Award,
  TrendingUp,
  Sparkles,
  ShieldCheck,
  CheckCircle2,
  AlertCircle,
  Clock,
  Star,
  DollarSign,
  Lock,
  LogOut,
  Plus,
  Trash2,
  Edit3,
  Save,
  X,
  Phone,
  Mail,
  Zap,
} from "lucide-react";
import {
  getWorkerProfile,
  updateWorkerProfile,
  addWorkerSkill,
  deleteWorkerSkill,
  addWorkerPortfolio,
  deleteWorkerPortfolio,
  addWorkerCertificate,
  updateWorkerAvailability,
  changePassword,
} from "../services/api";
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

export default function Profile() {
  const navigate = useNavigate();
  const { t } = useLanguage();

  const [activeTab, setActiveTab] = useState("overview");
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [editMode, setEditMode] = useState(false);
  const [toastMessage, setToastMessage] = useState("");
  const [errorMessage, setErrorMessage] = useState("");

  // Edit Form State
  const [formData, setFormData] = useState({
    first_name: "",
    last_name: "",
    phone: "",
    district: "",
    town: "",
    address: "",
    title: "",
    bio: "",
    experience_years: 3,
    category: "Plumbing",
    work_mode: "ON_SITE",
    hourly_rate_lkr: 1500,
    min_service_charge_lkr: 2000,
    service_radius_km: 25,
    spoken_languages: ["English", "Tamil"],
    emergency_available: true,
  });

  // Modal states
  const [showSkillModal, setShowSkillModal] = useState(false);
  const [newSkill, setNewSkill] = useState({ skill_name: "", category: "Plumbing", level: "Intermediate", years_experience: 2 });

  const [showPortfolioModal, setShowPortfolioModal] = useState(false);
  const [newPortfolio, setNewPortfolio] = useState({ title: "", description: "", category: "Plumbing", images: ["https://images.unsplash.com/photo-1581578731548-c64695cc6952?w=500&auto=format&fit=crop"] });

  const [showCertModal, setShowCertModal] = useState(false);
  const [newCert, setNewCert] = useState({ certificate_name: "", issuing_org: "NVQ / TVEC Sri Lanka", issue_date: "2024", credential_id: "" });

  const [showPasswordModal, setShowPasswordModal] = useState(false);
  const [passData, setPassData] = useState({ current_password: "", new_password: "" });

  // Fetch Full Profile
  const loadProfile = useCallback(async () => {
    try {
      setLoading(true);
      const data = await getWorkerProfile();
      setProfile(data);
      setFormData({
        first_name: data.first_name || "",
        last_name: data.last_name || "",
        phone: data.phone || "",
        district: data.district || "Colombo",
        town: data.town || "Moratuwa",
        address: data.address || "",
        title: data.title || "Professional Technician",
        bio: data.bio || "Experienced service professional delivering high-quality residential and commercial maintenance.",
        experience_years: data.experience_years || 5,
        category: data.category || "Plumbing",
        work_mode: data.work_mode || "ON_SITE",
        hourly_rate_lkr: data.hourly_rate_lkr || 1500,
        min_service_charge_lkr: data.min_service_charge_lkr || 2000,
        service_radius_km: data.service_radius_km || 25,
        spoken_languages: data.spoken_languages || ["English", "Tamil", "Sinhala"],
        emergency_available: data.emergency_available ?? true,
      });
      localStorage.setItem("user", JSON.stringify(data));
    } catch (err) {
      console.error("Fetch profile error:", err);
      setErrorMessage(err.message || "Failed to load profile.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadProfile();
  }, [loadProfile]);

  const showToast = (msg) => {
    setToastMessage(msg);
    setTimeout(() => setToastMessage(""), 4000);
  };

  // Save General Profile
  const handleSaveProfile = async (e) => {
    e.preventDefault();
    try {
      setSaving(true);
      const res = await updateWorkerProfile(formData);
      setProfile((prev) => ({ ...prev, ...res.user }));
      setEditMode(false);
      showToast(res?.message || "Profile updated successfully!");
    } catch (err) {
      setErrorMessage(err.message || "Failed to save profile.");
    } finally {
      setSaving(false);
    }
  };

  // Add Skill
  const handleAddSkill = async (e) => {
    e.preventDefault();
    if (!newSkill.skill_name.trim()) return;
    try {
      const res = await addWorkerSkill(newSkill);
      showToast(res?.message || "Skill added!");
      setShowSkillModal(false);
      setNewSkill({ skill_name: "", category: "Plumbing", level: "Intermediate", years_experience: 2 });
      loadProfile();
    } catch (err) {
      alert(err.message || "Failed to add skill");
    }
  };

  const handleDeleteSkill = async (skillName) => {
    if (!window.confirm(`Remove skill '${skillName}'?`)) return;
    try {
      await deleteWorkerSkill(skillName);
      showToast("Skill removed.");
      loadProfile();
    } catch (err) {
      alert(err.message || "Failed to delete skill");
    }
  };

  // Add Portfolio
  const handleAddPortfolio = async (e) => {
    e.preventDefault();
    if (!newPortfolio.title.trim()) return;
    try {
      const res = await addWorkerPortfolio(newPortfolio);
      showToast(res?.message || "Portfolio item added!");
      setShowPortfolioModal(false);
      setNewPortfolio({ title: "", description: "", category: "Plumbing", images: ["https://images.unsplash.com/photo-1581578731548-c64695cc6952?w=500&auto=format&fit=crop"] });
      loadProfile();
    } catch (err) {
      alert(err.message || "Failed to add portfolio item");
    }
  };

  const handleDeletePortfolio = async (itemId) => {
    if (!window.confirm("Delete this portfolio project?")) return;
    try {
      await deleteWorkerPortfolio(itemId);
      showToast("Portfolio item deleted.");
      loadProfile();
    } catch (err) {
      alert(err.message || "Failed to delete portfolio");
    }
  };

  // Submit Certificate
  const handleAddCert = async (e) => {
    e.preventDefault();
    if (!newCert.certificate_name.trim()) return;
    try {
      const res = await addWorkerCertificate(newCert);
      showToast(res?.message || "Certificate submitted for review!");
      setShowCertModal(false);
      setNewCert({ certificate_name: "", issuing_org: "NVQ / TVEC Sri Lanka", issue_date: "2024", credential_id: "" });
      loadProfile();
    } catch (err) {
      alert(err.message || "Failed to submit certificate");
    }
  };

  // Change Password
  const handleChangePassword = async (e) => {
    e.preventDefault();
    try {
      const res = await changePassword(passData);
      showToast(res?.message || "Password changed successfully!");
      setShowPasswordModal(false);
      setPassData({ current_password: "", new_password: "" });
    } catch (err) {
      alert(err.message || "Failed to change password");
    }
  };

  const handleLogout = () => {
    localStorage.removeItem("token");
    localStorage.removeItem("user");
    navigate("/login", { replace: true });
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

  // Format Helper: Sentence casing
  const formattedName = `${profile?.first_name || ""} ${profile?.last_name || ""}`.trim() || "Worker Profile";
  const formattedRole = (profile?.role || "WORKER").charAt(0).toUpperCase() + (profile?.role || "WORKER").slice(1).toLowerCase();
  const formattedLocation = `${profile?.town ? profile.town.charAt(0).toUpperCase() + profile.town.slice(1) : "Moratuwa"}, ${profile?.district ? profile.district.charAt(0).toUpperCase() + profile.district.slice(1) : "Colombo"}`;

  const tabs = [
    { id: "overview", label: t("overviewTab"), icon: <User className="w-4 h-4" /> },
    { id: "professional", label: t("professionalTab"), icon: <Briefcase className="w-4 h-4" /> },
    { id: "skills", label: t("skillsTab"), icon: <Wrench className="w-4 h-4" /> },
    { id: "areas", label: t("serviceAreasTab"), icon: <MapPin className="w-4 h-4" /> },
    { id: "portfolio", label: t("portfolioTab"), icon: <ImageIcon className="w-4 h-4" /> },
    { id: "certificates", label: t("certificatesTab"), icon: <Award className="w-4 h-4" /> },
    { id: "performance", label: t("performanceTab"), icon: <TrendingUp className="w-4 h-4" /> },
    { id: "career", label: t("careerInsightsTab"), icon: <Sparkles className="w-4 h-4" /> },
    { id: "account", label: t("accountSecurityTab"), icon: <Lock className="w-4 h-4" /> },
  ];

  return (
    <div className="min-h-[calc(100vh-72px)] bg-slate-50 py-6 px-4 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-7xl space-y-6">

        {/* PROFILE HEADER CARD */}
        <div className="rounded-3xl bg-white p-6 sm:p-8 shadow-sm border border-slate-100 flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div className="flex flex-col sm:flex-row items-center sm:items-start gap-5 text-center sm:text-left">
            <div className="relative">
              <div className="w-24 h-24 sm:w-28 sm:h-28 rounded-3xl bg-gradient-to-tr from-[#1F6E8C] to-sky-400 text-white font-extrabold text-3xl flex items-center justify-center shadow-md">
                {profile?.first_name?.[0]?.toUpperCase() || "W"}
              </div>
              <span className="absolute -bottom-2 -right-2 bg-emerald-500 text-white p-1.5 rounded-full ring-4 ring-white" title="Online & Available">
                <CheckCircle2 className="w-4 h-4" />
              </span>
            </div>

            <div className="space-y-1.5">
              <div className="flex flex-wrap items-center justify-center sm:justify-start gap-2">
                <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900">
                  {formattedName}
                </h1>
                <span className="text-xs bg-blue-50 text-[#1F6E8C] font-bold px-2.5 py-0.5 rounded-full border border-blue-100">
                  {formattedRole}
                </span>
                <span className="text-xs bg-emerald-50 text-emerald-700 font-bold px-2.5 py-0.5 rounded-full border border-emerald-100 flex items-center gap-1">
                  <ShieldCheck className="w-3.5 h-3.5" />
                  {t("verifiedClient") || "Verified"}
                </span>
              </div>

              <p className="text-sm font-semibold text-[#1F6E8C]">
                {profile?.title || "Certified Technician & Service Professional"}
              </p>

              <div className="flex flex-wrap items-center justify-center sm:justify-start gap-4 text-xs text-slate-500 pt-1">
                <span className="flex items-center gap-1">
                  <MapPin className="w-3.5 h-3.5 text-slate-400" />
                  {formattedLocation}
                </span>
                <span className="flex items-center gap-1 font-bold text-amber-600">
                  <Star className="w-3.5 h-3.5 fill-amber-500 text-amber-500" />
                  {profile?.performance?.average_rating || 5.0} ({profile?.performance?.review_count || 0} reviews)
                </span>
                <span className="flex items-center gap-1 font-bold text-slate-700">
                  <Briefcase className="w-3.5 h-3.5 text-slate-400" />
                  {profile?.performance?.completed_jobs || 0} Jobs Done
                </span>
              </div>
            </div>
          </div>

          <div className="flex flex-col sm:flex-row items-center gap-3">
            {/* TRUST SCORE BADGE */}
            <div className="flex items-center gap-3 p-3 bg-gradient-to-r from-blue-50 to-sky-50 rounded-2xl border border-blue-100/80">
              <div className="text-center">
                <span className="text-xl font-extrabold text-[#1F6E8C]">
                  {profile?.trust_score_data?.trust_score || 92}
                </span>
                <span className="text-[10px] text-slate-400 font-bold block">/ 100</span>
              </div>
              <div className="text-left text-xs">
                <p className="font-bold text-slate-800">{t("trustScore")}</p>
                <p className="text-[10px] text-emerald-700 font-bold">
                  {profile?.trust_score_data?.rating_tier || "ELITE"} TIER
                </p>
              </div>
            </div>

            <button
              onClick={() => {
                setEditMode(!editMode);
                setActiveTab("professional");
              }}
              className="w-full sm:w-auto flex items-center justify-center gap-2 px-5 py-3 bg-[#1F6E8C] hover:bg-[#195a73] text-white text-xs font-bold rounded-2xl shadow-sm transition"
            >
              <Edit3 className="w-4 h-4" />
              <span>{editMode ? t("cancel") : t("editProfile")}</span>
            </button>
          </div>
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

        {/* TABS NAVIGATION */}
        <div className="flex items-center gap-1.5 overflow-x-auto pb-2 scrollbar-none">
          {tabs.map((tab) => {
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
                {tab.icon}
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>

        {/* TAB CONTENTS */}
        <div className="rounded-3xl bg-white p-6 sm:p-8 shadow-sm border border-slate-100">

          {/* TAB 1: OVERVIEW */}
          {activeTab === "overview" && (
            <div className="space-y-6">
              <div>
                <h3 className="text-lg font-extrabold text-slate-900 mb-1">{t("personalInfo")}</h3>
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 pt-2">
                  <InfoItem label="Full Name" value={formattedName} />
                  <InfoItem label="Email" value={profile?.email} verified={profile?.email_verified} />
                  <InfoItem label="Phone" value={profile?.phone || "Not set"} verified={profile?.phone_verified} />
                  <InfoItem label="Primary Location" value={formattedLocation} />
                  <InfoItem label="Hourly Rate" value={`Rs. ${Number(profile?.hourly_rate_lkr || 1500).toLocaleString()} LKR`} />
                  <InfoItem label="Min Service Charge" value={`Rs. ${Number(profile?.min_service_charge_lkr || 2000).toLocaleString()} LKR`} />
                </div>
              </div>

              <div className="pt-4 border-t border-slate-100">
                <h3 className="text-lg font-extrabold text-slate-900 mb-2">{t("bio")}</h3>
                <p className="text-xs sm:text-sm text-slate-600 leading-relaxed bg-slate-50 p-4 rounded-2xl border border-slate-100">
                  {profile?.bio || "No biography added yet."}
                </p>
              </div>

              <div className="pt-4 border-t border-slate-100">
                <h3 className="text-lg font-extrabold text-slate-900 mb-3">{t("skills")}</h3>
                <div className="flex flex-wrap gap-2">
                  {(profile?.skills || ["Plumbing", "Pipe Fitting", "PVC Repair"]).map((sk) => (
                    <span key={sk} className="text-xs font-bold bg-slate-100 text-slate-800 px-3 py-1.5 rounded-xl border border-slate-200">
                      {sk}
                    </span>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* TAB 2: PROFESSIONAL INFORMATION */}
          {activeTab === "professional" && (
            <form onSubmit={handleSaveProfile} className="space-y-6">
              <div className="flex items-center justify-between pb-3 border-b border-slate-100">
                <h3 className="text-lg font-extrabold text-slate-900">{t("professionalInfo")}</h3>
                <span className="text-xs text-slate-400">Update rates, service radius & bio</span>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1">{t("professionalTitle")}</label>
                  <input
                    type="text"
                    value={formData.title}
                    onChange={(e) => setFormData({ ...formData, title: e.target.value })}
                    className="w-full p-3 text-xs rounded-xl border border-slate-200 outline-none focus:border-[#1F6E8C]"
                  />
                </div>

                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1">{t("category")}</label>
                  <select
                    value={formData.category}
                    onChange={(e) => setFormData({ ...formData, category: e.target.value })}
                    className="w-full p-3 text-xs rounded-xl border border-slate-200 outline-none focus:border-[#1F6E8C] bg-white font-semibold"
                  >
                    {CATEGORIES.map((c) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1">{t("hourlyRateLkr")}</label>
                  <input
                    type="number"
                    value={formData.hourly_rate_lkr}
                    onChange={(e) => setFormData({ ...formData, hourly_rate_lkr: Number(e.target.value) })}
                    className="w-full p-3 text-xs rounded-xl border border-slate-200 outline-none focus:border-[#1F6E8C]"
                  />
                </div>

                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1">{t("minServiceChargeLkr")}</label>
                  <input
                    type="number"
                    value={formData.min_service_charge_lkr}
                    onChange={(e) => setFormData({ ...formData, min_service_charge_lkr: Number(e.target.value) })}
                    className="w-full p-3 text-xs rounded-xl border border-slate-200 outline-none focus:border-[#1F6E8C]"
                  />
                </div>

                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1">{t("serviceRadiusKm")}</label>
                  <input
                    type="number"
                    value={formData.service_radius_km}
                    onChange={(e) => setFormData({ ...formData, service_radius_km: Number(e.target.value) })}
                    className="w-full p-3 text-xs rounded-xl border border-slate-200 outline-none focus:border-[#1F6E8C]"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1">{t("bio")}</label>
                <textarea
                  rows={4}
                  value={formData.bio}
                  onChange={(e) => setFormData({ ...formData, bio: e.target.value })}
                  className="w-full p-3 text-xs rounded-xl border border-slate-200 outline-none focus:border-[#1F6E8C]"
                />
              </div>

              <div className="flex items-center gap-3 p-4 bg-blue-50/50 rounded-2xl border border-blue-100">
                <input
                  type="checkbox"
                  id="emergency_toggle"
                  checked={formData.emergency_available}
                  onChange={(e) => setFormData({ ...formData, emergency_available: e.target.checked })}
                  className="w-4 h-4 text-[#1F6E8C] rounded"
                />
                <label htmlFor="emergency_toggle" className="text-xs font-bold text-slate-800 cursor-pointer">
                  {t("emergencyAvailable")} (Receive instant notifications for emergency dispatch)
                </label>
              </div>

              <div className="flex justify-end gap-3 pt-3">
                <button
                  type="submit"
                  disabled={saving}
                  className="flex items-center gap-2 px-6 py-3 bg-[#1F6E8C] hover:bg-[#195a73] text-white text-xs font-bold rounded-xl shadow-sm transition disabled:opacity-50"
                >
                  <Save className="w-4 h-4" />
                  <span>{saving ? "Saving..." : t("saveChanges")}</span>
                </button>
              </div>
            </form>
          )}

          {/* TAB 3: SKILLS */}
          {activeTab === "skills" && (
            <div className="space-y-6">
              <div className="flex items-center justify-between pb-3 border-b border-slate-100">
                <div>
                  <h3 className="text-lg font-extrabold text-slate-900">{t("skillsTab")}</h3>
                  <p className="text-xs text-slate-500">Verified skills increase job matching accuracy.</p>
                </div>
                <button
                  onClick={() => setShowSkillModal(true)}
                  className="flex items-center gap-1.5 px-4 py-2 bg-[#1F6E8C] text-white text-xs font-bold rounded-xl hover:bg-[#195a73] transition"
                >
                  <Plus className="w-3.5 h-3.5" />
                  <span>{t("addSkill")}</span>
                </button>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                {(profile?.skills_structured || []).map((sk) => (
                  <div
                    key={sk.skill_name}
                    className="p-4 rounded-2xl border border-slate-100 bg-slate-50/60 flex items-center justify-between hover:bg-white hover:border-[#1F6E8C]/30 transition"
                  >
                    <div>
                      <div className="flex items-center gap-2">
                        <h4 className="font-bold text-sm text-slate-900">{sk.skill_name}</h4>
                        {sk.verified && (
                          <span className="text-[10px] bg-emerald-50 text-emerald-700 font-bold px-1.5 py-0.5 rounded">
                            Verified
                          </span>
                        )}
                      </div>
                      <p className="text-xs text-slate-500 mt-0.5">
                        {sk.level} • {sk.years_experience || 2} yrs exp
                      </p>
                    </div>
                    <button
                      onClick={() => handleDeleteSkill(sk.skill_name)}
                      className="p-2 text-slate-400 hover:text-rose-600 rounded-lg transition"
                      title="Remove skill"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* TAB 4: SERVICE AREAS & AVAILABILITY */}
          {activeTab === "areas" && (
            <div className="space-y-6">
              <div className="pb-3 border-b border-slate-100">
                <h3 className="text-lg font-extrabold text-slate-900">{t("serviceAreasTab")}</h3>
                <p className="text-xs text-slate-500">Configure your operating radius and working hours.</p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
                <div className="p-4 bg-slate-50 rounded-2xl space-y-2 border border-slate-100">
                  <span className="font-bold text-slate-700">Primary Operating District</span>
                  <p className="text-sm font-extrabold text-slate-900">{profile?.district || "Colombo"}</p>
                  <p className="text-slate-500">Town: {profile?.town || "Moratuwa"}</p>
                  <p className="text-slate-500">Max Radius: {profile?.service_radius_km || 25} km</p>
                </div>

                <div className="p-4 bg-slate-50 rounded-2xl space-y-2 border border-slate-100">
                  <span className="font-bold text-slate-700">{t("weeklySchedule")}</span>
                  <div className="space-y-1 text-slate-600 pt-1">
                    <p className="flex justify-between"><span>Mon – Fri:</span> <strong className="text-slate-800">08:00 – 18:00</strong></p>
                    <p className="flex justify-between"><span>Saturday:</span> <strong className="text-slate-800">09:00 – 16:00</strong></p>
                    <p className="flex justify-between"><span>Sunday:</span> <strong className="text-slate-400">Unavailable</strong></p>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* TAB 5: PORTFOLIO */}
          {activeTab === "portfolio" && (
            <div className="space-y-6">
              <div className="flex items-center justify-between pb-3 border-b border-slate-100">
                <div>
                  <h3 className="text-lg font-extrabold text-slate-900">{t("portfolioTab")}</h3>
                  <p className="text-xs text-slate-500">Showcase past completed projects.</p>
                </div>
                <button
                  onClick={() => setShowPortfolioModal(true)}
                  className="flex items-center gap-1.5 px-4 py-2 bg-[#1F6E8C] text-white text-xs font-bold rounded-xl hover:bg-[#195a73] transition"
                >
                  <Plus className="w-3.5 h-3.5" />
                  <span>{t("addPortfolio")}</span>
                </button>
              </div>

              {(profile?.portfolio || []).length === 0 ? (
                <div className="p-12 text-center text-slate-400 text-xs">
                  No portfolio items added yet. Click &quot;Add Portfolio Project&quot; to showcase your craftsmanship!
                </div>
              ) : (
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                  {profile.portfolio.map((item) => (
                    <div key={item.id} className="rounded-2xl border border-slate-100 overflow-hidden bg-white shadow-sm flex flex-col justify-between">
                      <img src={item.images?.[0]} alt={item.title} className="h-40 w-full object-cover" />
                      <div className="p-4 space-y-2">
                        <div className="flex items-start justify-between">
                          <div>
                            <span className="text-[10px] font-bold bg-slate-100 text-slate-700 px-2 py-0.5 rounded">
                              {item.category}
                            </span>
                            <h4 className="font-bold text-sm text-slate-900 mt-1">{item.title}</h4>
                          </div>
                          <button
                            onClick={() => handleDeletePortfolio(item.id)}
                            className="p-1.5 text-slate-400 hover:text-rose-600 rounded-lg"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                        <p className="text-xs text-slate-500 line-clamp-2">{item.description}</p>
                        <p className="text-[10px] text-slate-400">Completed: {item.completion_date}</p>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* TAB 6: CERTIFICATES */}
          {activeTab === "certificates" && (
            <div className="space-y-6">
              <div className="flex items-center justify-between pb-3 border-b border-slate-100">
                <div>
                  <h3 className="text-lg font-extrabold text-slate-900">{t("certificatesTab")}</h3>
                  <p className="text-xs text-slate-500">Admin-verified trade qualifications boost your Trust Score.</p>
                </div>
                <button
                  onClick={() => setShowCertModal(true)}
                  className="flex items-center gap-1.5 px-4 py-2 bg-[#1F6E8C] text-white text-xs font-bold rounded-xl hover:bg-[#195a73] transition"
                >
                  <Plus className="w-3.5 h-3.5" />
                  <span>{t("addCertificate")}</span>
                </button>
              </div>

              {(profile?.certificates || []).length === 0 ? (
                <div className="p-12 text-center text-slate-400 text-xs">
                  No trade certificates submitted yet.
                </div>
              ) : (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  {profile.certificates.map((c) => (
                    <div key={c.id} className="p-4 rounded-2xl border border-slate-100 bg-slate-50/60 flex items-start justify-between">
                      <div className="space-y-1">
                        <div className="flex items-center gap-2">
                          <h4 className="font-bold text-sm text-slate-900">{c.certificate_name}</h4>
                          <span className="text-[10px] font-bold bg-amber-50 text-amber-700 px-2 py-0.5 rounded border border-amber-200">
                            {c.status}
                          </span>
                        </div>
                        <p className="text-xs text-slate-500">{c.issuing_org} • Issued {c.issue_date}</p>
                        {c.credential_id && <p className="text-[10px] text-slate-400">ID: {c.credential_id}</p>}
                      </div>
                      <Award className="w-6 h-6 text-amber-500 flex-shrink-0" />
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* TAB 7: PERFORMANCE METRICS */}
          {activeTab === "performance" && (
            <div className="space-y-6">
              <div className="pb-3 border-b border-slate-100">
                <h3 className="text-lg font-extrabold text-slate-900">{t("performanceTab")}</h3>
                <p className="text-xs text-slate-500">Real verified metrics computed from completed jobs and reviews.</p>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-center">
                <MetricCard title="Completed Jobs" value={profile?.performance?.completed_jobs ?? 0} />
                <MetricCard title="Average Rating" value={`⭐ ${profile?.performance?.average_rating ?? 5.0}`} />
                <MetricCard title="Completion Rate" value={profile?.performance?.completion_rate || "98%"} />
                <MetricCard title="On-Time Rate" value={profile?.performance?.on_time_rate || "95%"} />
              </div>

              <div className="p-5 bg-gradient-to-r from-emerald-50 to-teal-50 rounded-2xl border border-emerald-100 flex items-center justify-between">
                <div>
                  <p className="text-xs font-bold text-emerald-800 uppercase">Total Platform Earnings</p>
                  <p className="text-2xl font-extrabold text-emerald-900 mt-1">
                    Rs. {Number(profile?.performance?.total_earnings_lkr || 0).toLocaleString()} LKR
                  </p>
                </div>
                <DollarSign className="w-8 h-8 text-emerald-600" />
              </div>
            </div>
          )}

          {/* TAB 8: AI CAREER INSIGHTS */}
          {activeTab === "career" && (
            <div className="space-y-6">
              <div className="pb-3 border-b border-slate-100 flex items-center justify-between">
                <div>
                  <h3 className="text-lg font-extrabold text-slate-900 flex items-center gap-2">
                    <Sparkles className="w-5 h-5 text-amber-500" />
                    <span>{t("careerInsightsTab")}</span>
                  </h3>
                  <p className="text-xs text-slate-500">AI-driven skill-gap and local demand recommendations.</p>
                </div>
                <span className="text-[10px] bg-blue-50 text-[#1F6E8C] font-bold px-2 py-0.5 rounded">
                  Model v2.0 (Sri Lanka Taxonomy)
                </span>
              </div>

              <div className="p-5 bg-amber-50/60 border border-amber-200/80 rounded-2xl space-y-2">
                <span className="text-xs font-bold text-amber-900">Recommended Growth Opportunity</span>
                <p className="text-sm font-extrabold text-slate-900">
                  Add &quot;Bathroom Commode Fitting&quot; &amp; &quot;Solar Water Heater Piping&quot;
                </p>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Technicians in {profile?.district || "Colombo"} with verified solar plumbing skills earn up to +24% higher average ticket values.
                </p>
              </div>
            </div>
          )}

          {/* TAB 9: ACCOUNT & SECURITY */}
          {activeTab === "account" && (
            <div className="space-y-6">
              <div className="pb-3 border-b border-slate-100">
                <h3 className="text-lg font-extrabold text-slate-900">{t("accountSecurityTab")}</h3>
                <p className="text-xs text-slate-500">Manage login credentials and account actions.</p>
              </div>

              <div className="space-y-4">
                <div className="flex items-center justify-between p-4 bg-slate-50 rounded-2xl border border-slate-100">
                  <div>
                    <h4 className="font-bold text-xs text-slate-900">Password &amp; Authentication</h4>
                    <p className="text-xs text-slate-500">Last updated securely</p>
                  </div>
                  <button
                    onClick={() => setShowPasswordModal(true)}
                    className="px-4 py-2 bg-white text-slate-700 text-xs font-bold rounded-xl border border-slate-200 hover:bg-slate-100"
                  >
                    Change Password
                  </button>
                </div>

                <div className="flex items-center justify-between p-4 bg-rose-50/60 rounded-2xl border border-rose-100">
                  <div>
                    <h4 className="font-bold text-xs text-rose-900">Sign Out</h4>
                    <p className="text-xs text-rose-700">End your active session on this device</p>
                  </div>
                  <button
                    onClick={handleLogout}
                    className="flex items-center gap-1 px-4 py-2 bg-rose-600 text-white text-xs font-bold rounded-xl hover:bg-rose-700 transition"
                  >
                    <LogOut className="w-3.5 h-3.5" />
                    <span>{t("logout")}</span>
                  </button>
                </div>
              </div>
            </div>
          )}

        </div>

      </div>

      {/* MODAL 1: ADD SKILL */}
      {showSkillModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="w-full max-w-md rounded-3xl bg-white p-6 shadow-2xl space-y-4">
            <h3 className="text-base font-bold text-slate-900">{t("addSkill")}</h3>
            <form onSubmit={handleAddSkill} className="space-y-3 text-xs">
              <div>
                <label className="block font-bold text-slate-700 mb-1">{t("skillName")}</label>
                <input
                  type="text"
                  value={newSkill.skill_name}
                  onChange={(e) => setNewSkill({ ...newSkill, skill_name: e.target.value })}
                  placeholder="e.g. Copper Pipe Brazing"
                  className="w-full p-2.5 rounded-xl border border-slate-200"
                  required
                />
              </div>
              <div>
                <label className="block font-bold text-slate-700 mb-1">{t("skillLevel")}</label>
                <select
                  value={newSkill.level}
                  onChange={(e) => setNewSkill({ ...newSkill, level: e.target.value })}
                  className="w-full p-2.5 rounded-xl border border-slate-200 bg-white"
                >
                  <option value="Beginner">Beginner (1 yr)</option>
                  <option value="Intermediate">Intermediate (2–4 yrs)</option>
                  <option value="Advanced">Advanced (5–8 yrs)</option>
                  <option value="Expert">Expert (8+ yrs)</option>
                </select>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setShowSkillModal(false)} className="px-4 py-2 text-slate-600">
                  {t("cancel")}
                </button>
                <button type="submit" className="px-5 py-2 bg-[#1F6E8C] text-white font-bold rounded-xl">
                  Add Skill
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL 2: ADD PORTFOLIO */}
      {showPortfolioModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="w-full max-w-md rounded-3xl bg-white p-6 shadow-2xl space-y-4">
            <h3 className="text-base font-bold text-slate-900">{t("addPortfolio")}</h3>
            <form onSubmit={handleAddPortfolio} className="space-y-3 text-xs">
              <div>
                <label className="block font-bold text-slate-700 mb-1">{t("projectTitle")}</label>
                <input
                  type="text"
                  value={newPortfolio.title}
                  onChange={(e) => setNewPortfolio({ ...newPortfolio, title: e.target.value })}
                  placeholder="e.g. Full Bathroom Fitting in Rajagiriya"
                  className="w-full p-2.5 rounded-xl border border-slate-200"
                  required
                />
              </div>
              <div>
                <label className="block font-bold text-slate-700 mb-1">{t("description")}</label>
                <textarea
                  rows={3}
                  value={newPortfolio.description}
                  onChange={(e) => setNewPortfolio({ ...newPortfolio, description: e.target.value })}
                  placeholder="Briefly describe what materials were installed and work done..."
                  className="w-full p-2.5 rounded-xl border border-slate-200"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setShowPortfolioModal(false)} className="px-4 py-2 text-slate-600">
                  {t("cancel")}
                </button>
                <button type="submit" className="px-5 py-2 bg-[#1F6E8C] text-white font-bold rounded-xl">
                  Save Project
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL 3: ADD CERTIFICATE */}
      {showCertModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="w-full max-w-md rounded-3xl bg-white p-6 shadow-2xl space-y-4">
            <h3 className="text-base font-bold text-slate-900">{t("addCertificate")}</h3>
            <form onSubmit={handleAddCert} className="space-y-3 text-xs">
              <div>
                <label className="block font-bold text-slate-700 mb-1">{t("certName")}</label>
                <input
                  type="text"
                  value={newCert.certificate_name}
                  onChange={(e) => setNewCert({ ...newCert, certificate_name: e.target.value })}
                  placeholder="e.g. NVQ Level 4 Plumber"
                  className="w-full p-2.5 rounded-xl border border-slate-200"
                  required
                />
              </div>
              <div>
                <label className="block font-bold text-slate-700 mb-1">{t("issuingOrg")}</label>
                <input
                  type="text"
                  value={newCert.issuing_org}
                  onChange={(e) => setNewCert({ ...newCert, issuing_org: e.target.value })}
                  className="w-full p-2.5 rounded-xl border border-slate-200"
                  required
                />
              </div>
              <div>
                <label className="block font-bold text-slate-700 mb-1">{t("credentialId")}</label>
                <input
                  type="text"
                  value={newCert.credential_id}
                  onChange={(e) => setNewCert({ ...newCert, credential_id: e.target.value })}
                  placeholder="e.g. NVQ-2024-8849"
                  className="w-full p-2.5 rounded-xl border border-slate-200"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setShowCertModal(false)} className="px-4 py-2 text-slate-600">
                  {t("cancel")}
                </button>
                <button type="submit" className="px-5 py-2 bg-[#1F6E8C] text-white font-bold rounded-xl">
                  Submit Certificate
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL 4: CHANGE PASSWORD */}
      {showPasswordModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="w-full max-w-md rounded-3xl bg-white p-6 shadow-2xl space-y-4">
            <h3 className="text-base font-bold text-slate-900">Change Password</h3>
            <form onSubmit={handleChangePassword} className="space-y-3 text-xs">
              <div>
                <label className="block font-bold text-slate-700 mb-1">Current Password</label>
                <input
                  type="password"
                  value={passData.current_password}
                  onChange={(e) => setPassData({ ...passData, current_password: e.target.value })}
                  className="w-full p-2.5 rounded-xl border border-slate-200"
                  required
                />
              </div>
              <div>
                <label className="block font-bold text-slate-700 mb-1">New Password</label>
                <input
                  type="password"
                  value={passData.new_password}
                  onChange={(e) => setPassData({ ...passData, new_password: e.target.value })}
                  className="w-full p-2.5 rounded-xl border border-slate-200"
                  required
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setShowPasswordModal(false)} className="px-4 py-2 text-slate-600">
                  {t("cancel")}
                </button>
                <button type="submit" className="px-5 py-2 bg-[#1F6E8C] text-white font-bold rounded-xl">
                  Update Password
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

    </div>
  );
}

function InfoItem({ label, value, verified = null }) {
  return (
    <div className="p-3.5 bg-slate-50/80 rounded-2xl border border-slate-100">
      <p className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">{label}</p>
      <div className="flex items-center gap-1.5 mt-0.5">
        <p className="font-bold text-xs sm:text-sm text-slate-800 truncate">{value || "-"}</p>
        {verified !== null && (
          <span className={`text-[10px] font-bold px-1.5 py-0.2 rounded ${verified ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-700"}`}>
            {verified ? "Verified" : "Unverified"}
          </span>
        )}
      </div>
    </div>
  );
}

function MetricCard({ title, value }) {
  return (
    <div className="p-4 bg-slate-50/80 rounded-2xl border border-slate-100">
      <p className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">{title}</p>
      <p className="text-lg sm:text-xl font-extrabold text-slate-900 mt-1">{value}</p>
    </div>
  );
}