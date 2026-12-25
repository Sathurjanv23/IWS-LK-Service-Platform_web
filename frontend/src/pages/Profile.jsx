import { useEffect, useState, useCallback, useRef } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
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
  Plus,
  Trash2,
  Edit3,
  Save,
  X,
  Phone,
  Mail,
  Zap,
  Camera,
  Upload,
  RefreshCw,
  Building2,
  FileText,
} from "lucide-react";
import {
  getWorkerProfile,
  updateWorkerProfile,
  getProfile,
  updateProfile,
  addWorkerSkill,
  deleteWorkerSkill,
  addWorkerPortfolio,
  deleteWorkerPortfolio,
  addWorkerCertificate,
  updateWorkerAvailability,
  changePassword,
  uploadProfilePhoto,
  removeProfilePhoto,
  fetchAuthenticatedAssetUrl,
} from "../services/api";
import { useLanguage } from "../context/useLanguage";
import { useAuth } from "../context/useAuth";
import AccountSecurityPanel from "../components/auth/AccountSecurityPanel";
import { evaluatePasswordPolicy } from "../utils/passwordPolicy";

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

function formatSentenceCase(str) {
  if (!str) return "";
  return str.charAt(0).toUpperCase() + str.slice(1).toLowerCase();
}

function getInitials(firstName = "", lastName = "") {
  const f = (firstName || "").trim().charAt(0).toUpperCase();
  const l = (lastName || "").trim().charAt(0).toUpperCase();
  return f + l || "U";
}

export default function Profile() {
  const { t } = useLanguage();
  const { user: authUser, updateUser, logout } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const fileInputRef = useRef(null);

  const rawRole = String(authUser?.role || "").trim().toUpperCase();
  const isWorker = rawRole === "WORKER" || rawRole === "ADMIN";
  const oauthLinkStatus = searchParams.get("oauth_link") || "";
  const initialTab =
    searchParams.get("tab") || (oauthLinkStatus ? "security" : "overview");

  const [activeTab, setActiveTab] = useState(initialTab);
  const [profile, setProfile] = useState(null);
  const [avatarSrc, setAvatarSrc] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [photoUploading, setPhotoUploading] = useState(false);
  const [editMode, setEditMode] = useState(false);
  const [toastMessage, setToastMessage] = useState("");
  const [errorMessage, setErrorMessage] = useState("");
  const [permissionDenied, setPermissionDenied] = useState(false);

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

  // Modals
  const [showSkillModal, setShowSkillModal] = useState(false);
  const [newSkill, setNewSkill] = useState({ skill_name: "", category: "Plumbing", level: "Intermediate", years_experience: 2 });
  const [showPortfolioModal, setShowPortfolioModal] = useState(false);
  const [newPortfolio, setNewPortfolio] = useState({ title: "", description: "", category: "Plumbing", images: ["https://images.unsplash.com/photo-1581578731548-c64695cc6952?w=500&auto=format&fit=crop"] });
  const [showCertModal, setShowCertModal] = useState(false);
  const [newCert, setNewCert] = useState({ certificate_name: "", issuing_org: "NVQ / TVEC Sri Lanka", issue_date: "2024", credential_id: "" });
  const [showPasswordModal, setShowPasswordModal] = useState(false);
  const [passData, setPassData] = useState({
    current_password: "",
    new_password: "",
    confirm_password: "",
    keep_current_session: true,
    code: "",
  });

  const showToast = (msg) => {
    setToastMessage(msg);
    setTimeout(() => setToastMessage(""), 4000);
  };

  // Fetch Profile safely based on role
  const loadProfile = useCallback(async () => {
    try {
      setLoading(true);
      setErrorMessage("");
      setPermissionDenied(false);

      let data;
      if (isWorker) {
        data = await getWorkerProfile();
      } else {
        data = await getProfile();
      }

      setProfile(data);
      setFormData({
        first_name: data.first_name || "",
        last_name: data.last_name || "",
        phone: data.phone || "",
        district: data.district || "Colombo",
        town: data.town || "Moratuwa",
        address: data.address || "",
        title: data.title || (isWorker ? "Professional Technician" : "Client Account"),
        bio: data.bio || "",
        experience_years: data.experience_years || 3,
        category: data.category || "Plumbing",
        work_mode: data.work_mode || "ON_SITE",
        hourly_rate_lkr: data.hourly_rate_lkr || 1500,
        min_service_charge_lkr: data.min_service_charge_lkr || 2000,
        service_radius_km: data.service_radius_km || 25,
        spoken_languages: data.spoken_languages || ["English", "Tamil", "Sinhala"],
        emergency_available: data.emergency_available ?? true,
      });

      updateUser(data);
    } catch (err) {
      console.error("Fetch profile error:", err);
      if (err.message && err.message.toLowerCase().includes("access denied")) {
        setPermissionDenied(true);
      } else {
        setErrorMessage(err.message || "Failed to load profile details.");
      }
    } finally {
      setLoading(false);
    }
  }, [isWorker, updateUser]);

  useEffect(() => {
    const timer = setTimeout(loadProfile, 0);
    return () => clearTimeout(timer);
  }, [loadProfile]);

  useEffect(() => {
    let active = true;
    let objectUrl = null;
    const rawUrl = profile?.avatar_url;

    if (!rawUrl) {
      const timer = setTimeout(() => {
        if (active) setAvatarSrc(null);
      }, 0);
      return () => {
        active = false;
        clearTimeout(timer);
      };
    }

    fetchAuthenticatedAssetUrl(rawUrl)
      .then((resolved) => {
        if (!active) {
          if (resolved && resolved.startsWith("blob:")) URL.revokeObjectURL(resolved);
          return;
        }
        if (resolved && resolved.startsWith("blob:")) objectUrl = resolved;
        setAvatarSrc(resolved);
      })
      .catch(() => {
        if (active) setAvatarSrc(null);
      });

    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [profile?.avatar_url]);

  // Handle Save Profile
  const handleSaveProfile = async (e) => {
    e.preventDefault();
    try {
      setSaving(true);
      setErrorMessage("");

      let res;
      if (isWorker) {
        res = await updateWorkerProfile(formData);
      } else {
        res = await updateProfile(formData);
      }

      const updated = res.user || formData;
      setProfile((prev) => ({ ...prev, ...updated }));
      setEditMode(false);
      showToast(res?.message || "Profile updated successfully!");

      updateUser(updated);
    } catch (err) {
      console.error("Save profile error:", err);
      setErrorMessage(err.message || "Failed to save profile.");
    } finally {
      setSaving(false);
    }
  };

  // Profile Photo Upload Handlers
  const handlePhotoSelect = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;

    // Client-side validation
    const allowed = ["image/jpeg", "image/png", "image/webp"];
    if (!allowed.includes(file.type)) {
      setErrorMessage(t("invalidPhotoFormat") || "Choose a JPG, PNG, or WebP image.");
      return;
    }

    if (file.size > 5 * 1024 * 1024) {
      setErrorMessage(t("photoTooLarge") || "The selected image must be smaller than 5 MB.");
      return;
    }

    try {
      setPhotoUploading(true);
      setErrorMessage("");
      const res = await uploadProfilePhoto(file);
      const newAvatarUrl = res.avatar_url;

      setProfile((prev) => ({ ...prev, avatar_url: newAvatarUrl }));
      updateUser({ avatar_url: newAvatarUrl });

      showToast(t("photoUpdated") || "Profile photo updated successfully!");
    } catch (err) {
      console.error("Photo upload error:", err);
      setErrorMessage(err.message || "Failed to upload photo.");
    } finally {
      setPhotoUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const handleRemovePhoto = async () => {
    if (!window.confirm(t("confirmRemovePhoto") || "Are you sure you want to remove your profile photo?")) {
      return;
    }

    try {
      setPhotoUploading(true);
      await removeProfilePhoto();

      setProfile((prev) => ({ ...prev, avatar_url: null }));
      updateUser({ avatar_url: null });

      showToast(t("photoRemoved") || "Profile photo removed.");
    } catch (err) {
      console.error("Photo remove error:", err);
      setErrorMessage(err.message || "Failed to remove photo.");
    } finally {
      setPhotoUploading(false);
    }
  };

  // Skill Add / Delete
  const handleAddSkill = async (e) => {
    e.preventDefault();
    try {
      setSaving(true);
      const res = await addWorkerSkill(newSkill);
      setProfile((prev) => ({
        ...prev,
        skills_structured: [...(prev?.skills_structured || []), res.skill],
      }));
      setShowSkillModal(false);
      setNewSkill({ skill_name: "", category: "Plumbing", level: "Intermediate", years_experience: 2 });
      showToast(res.message || "Skill added!");
    } catch (err) {
      setErrorMessage(err.message || "Failed to add skill.");
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteSkill = async (skillName) => {
    try {
      await deleteWorkerSkill(skillName);
      setProfile((prev) => ({
        ...prev,
        skills_structured: (prev?.skills_structured || []).filter((s) => s.skill_name !== skillName),
      }));
      showToast(`Skill '${skillName}' removed.`);
    } catch (err) {
      setErrorMessage(err.message || "Failed to remove skill.");
    }
  };

  // Portfolio Add / Delete
  const handleAddPortfolio = async (e) => {
    e.preventDefault();
    try {
      setSaving(true);
      const res = await addWorkerPortfolio(newPortfolio);
      setProfile((prev) => ({
        ...prev,
        portfolio: [...(prev?.portfolio || []), res.portfolio_item],
      }));
      setShowPortfolioModal(false);
      setNewPortfolio({ title: "", description: "", category: "Plumbing", images: ["https://images.unsplash.com/photo-1581578731548-c64695cc6952?w=500&auto=format&fit=crop"] });
      showToast("Portfolio item added!");
    } catch (err) {
      setErrorMessage(err.message || "Failed to add portfolio item.");
    } finally {
      setSaving(false);
    }
  };

  const handleDeletePortfolio = async (id) => {
    try {
      await deleteWorkerPortfolio(id);
      setProfile((prev) => ({
        ...prev,
        portfolio: (prev?.portfolio || []).filter((p) => p.id !== id),
      }));
      showToast("Portfolio item removed.");
    } catch (err) {
      setErrorMessage(err.message || "Failed to remove portfolio item.");
    }
  };

  // Certificate Add
  const handleAddCert = async (e) => {
    e.preventDefault();
    try {
      setSaving(true);
      const res = await addWorkerCertificate(newCert);
      setProfile((prev) => ({
        ...prev,
        certificates: [...(prev?.certificates || []), res.certificate],
      }));
      setShowCertModal(false);
      setNewCert({ certificate_name: "", issuing_org: "NVQ / TVEC Sri Lanka", issue_date: "2024", credential_id: "" });
      showToast("Certificate added!");
    } catch (err) {
      setErrorMessage(err.message || "Failed to add certificate.");
    } finally {
      setSaving(false);
    }
  };

  // Availability Toggle
  const handleToggleEmergency = async () => {
    try {
      const current = profile?.availability?.emergency_available ?? true;
      const res = await updateWorkerAvailability({ emergency_available: !current });
      setProfile((prev) => ({
        ...prev,
        availability: { ...(prev?.availability || {}), ...res.availability },
      }));
      showToast("Emergency availability updated!");
    } catch (err) {
      setErrorMessage(err.message || "Failed to update availability.");
    }
  };

  // Change Password
  const handleChangePassword = async (e) => {
    e.preventDefault();
    const strength = evaluatePasswordPolicy(passData.new_password);
    if (!strength.valid) {
      setErrorMessage(
        t("passwordStrengthRequirements") ||
          "Password must include at least 8 characters with uppercase, lowercase, number, and symbol."
      );
      return;
    }
    if (passData.new_password !== passData.confirm_password) {
      setErrorMessage(t("passwordMismatchError") || "New password and confirmation do not match.");
      return;
    }
    try {
      setSaving(true);
      setErrorMessage("");
      await changePassword({
        current_password: passData.current_password,
        new_password: passData.new_password,
        confirm_password: passData.confirm_password,
        keep_current_session: passData.keep_current_session,
        ...(passData.code.trim() ? { code: passData.code.trim() } : {}),
      });
      setShowPasswordModal(false);
      setPassData({
        current_password: "",
        new_password: "",
        confirm_password: "",
        keep_current_session: true,
        code: "",
      });
      if (!passData.keep_current_session) {
        await logout();
        navigate("/login", { replace: true });
        return;
      }
      showToast(t("passwordUpdatedSuccess") || "Password changed successfully!");
    } catch (err) {
      setErrorMessage(err.message || "Failed to change password.");
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="min-h-[80vh] flex items-center justify-center bg-slate-50">
        <div className="flex flex-col items-center gap-3">
          <div className="w-10 h-10 border-4 border-[#167D95] border-t-transparent rounded-full animate-spin" />
          <p className="text-sm font-bold text-slate-600">{t("loading") || "Loading profile..."}</p>
        </div>
      </div>
    );
  }

  // Permission Denied View for Genuine 403
  if (permissionDenied) {
    return (
      <div className="min-h-[80vh] flex items-center justify-center p-6 bg-slate-50">
        <div className="max-w-md w-full bg-white p-8 rounded-3xl border border-slate-200 shadow-sm text-center space-y-4">
          <div className="w-14 h-14 mx-auto rounded-2xl bg-amber-50 border border-amber-200 flex items-center justify-center text-amber-600">
            <ShieldCheck className="w-7 h-7" />
          </div>
          <h2 className="text-xl font-bold text-slate-900">Access Restricted</h2>
          <p className="text-xs text-slate-600 font-medium">
            {t("workerExclusiveSection") || "This section is designed for service providers. You are currently logged in with a different account role."}
          </p>
          <div className="pt-2 flex justify-center gap-3">
            <Link
              to="/dashboard"
              className="px-5 py-2.5 bg-[#0F566B] text-white rounded-xl text-xs font-bold hover:bg-[#0c4454] transition shadow-sm"
            >
              Go to Dashboard
            </Link>
          </div>
        </div>
      </div>
    );
  }

  const trustScore = profile?.trust_score_data?.score || 85;
  const displayName = `${profile?.first_name || ""} ${profile?.last_name || ""}`.trim() || profile?.email || "User";

  return (
    <div className="min-h-screen bg-slate-50/60 pb-16 font-sans">
      {/* Toast */}
      {toastMessage && (
        <div className="fixed bottom-6 right-6 z-50 bg-slate-900 text-white text-xs font-bold px-4 py-3 rounded-2xl shadow-xl flex items-center gap-2 animate-in fade-in slide-in-from-bottom-4">
          <CheckCircle2 className="w-4 h-4 text-emerald-400" />
          <span>{toastMessage}</span>
        </div>
      )}

      {/* Error Alert */}
      {errorMessage && (
        <div className="max-w-7xl mx-auto px-4 sm:px-6 pt-6">
          <div className="p-4 bg-rose-50 border border-rose-200 rounded-2xl text-rose-800 text-xs font-bold flex items-center justify-between">
            <div className="flex items-center gap-2">
              <AlertCircle className="w-4 h-4 text-rose-600 flex-shrink-0" />
              <span>{errorMessage}</span>
            </div>
            <button onClick={() => setErrorMessage("")} className="p-1 hover:bg-rose-100 rounded-lg">
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>
      )}

      {/* HEADER HERO SECTION */}
      <div className="bg-gradient-to-r from-[#0F566B] via-[#167D95] to-[#1F6E8C] text-white pt-8 pb-20 px-4 sm:px-6 lg:px-8 shadow-sm">
        <div className="max-w-7xl mx-auto flex flex-col md:flex-row items-start md:items-center justify-between gap-6">

          {/* AVATAR & USER HEADLINE */}
          <div className="flex items-center gap-5">
            {/* Circular Profile Photo with Camera Upload Trigger */}
            <div className="relative group">
              <div className="w-20 h-20 sm:w-24 sm:h-24 rounded-full bg-white/20 border-2 border-white/40 overflow-hidden flex items-center justify-center shadow-lg relative">
                {avatarSrc ? (
                  <img
                    src={avatarSrc}
                    alt={`${displayName} profile photo`}
                    className="w-full h-full object-cover"
                  />
                ) : (
                  <span className="text-2xl sm:text-3xl font-black text-white">
                    {getInitials(profile?.first_name, profile?.last_name)}
                  </span>
                )}

                {/* Upload spinner overlay */}
                {photoUploading && (
                  <div className="absolute inset-0 bg-slate-900/60 flex items-center justify-center">
                    <RefreshCw className="w-6 h-6 text-white animate-spin" />
                  </div>
                )}
              </div>

              {/* Hidden File Input */}
              <input
                ref={fileInputRef}
                type="file"
                accept="image/jpeg,image/png,image/webp"
                onChange={handlePhotoSelect}
                className="hidden"
                id="profile-photo-upload"
              />

              {/* Camera Icon Overlay */}
              <label
                htmlFor="profile-photo-upload"
                className="absolute bottom-0 right-0 p-2 bg-[#0F566B] text-white rounded-full border-2 border-white shadow-md hover:bg-sky-600 transition cursor-pointer"
                title={t("changePhoto") || "Change Photo"}
                aria-label={t("changePhoto") || "Change Photo"}
              >
                <Camera className="w-3.5 h-3.5" />
              </label>
            </div>

            {/* Name, Role & Location */}
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-xl sm:text-2xl font-extrabold tracking-tight">
                  {displayName}
                </h1>
                <span className="px-2.5 py-0.5 rounded-full bg-white/20 text-[11px] font-extrabold backdrop-blur uppercase tracking-wider">
                  {formatSentenceCase(profile?.role || rawRole || "Client")}
                </span>
                {profile?.verified && (
                  <span className="flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-500/30 text-emerald-200 text-[11px] font-bold border border-emerald-400/30">
                    <CheckCircle2 className="w-3 h-3" /> Verified
                  </span>
                )}
              </div>

              <p className="text-xs sm:text-sm text-sky-100 font-medium">
                {profile?.title || (isWorker ? "Professional Service Provider" : "IWS.LK Platform Member")}
              </p>

              <div className="flex flex-wrap items-center gap-4 text-xs text-sky-100/90 pt-1">
                <span className="flex items-center gap-1">
                  <MapPin className="w-3.5 h-3.5 text-sky-300" />
                  {profile?.town ? `${profile.town}, ` : ""}{profile?.district || "Sri Lanka"}
                </span>
                <span className="flex items-center gap-1">
                  <Mail className="w-3.5 h-3.5 text-sky-300" />
                  {profile?.email}
                </span>
                {profile?.phone && (
                  <span className="flex items-center gap-1">
                    <Phone className="w-3.5 h-3.5 text-sky-300" />
                    +94 {profile.phone}
                  </span>
                )}
              </div>
            </div>
          </div>

          {/* ACTION BUTTONS (PHOTO / EDIT) */}
          <div className="flex items-center gap-2.5 w-full md:w-auto">
            {profile?.avatar_url && (
              <button
                type="button"
                onClick={handleRemovePhoto}
                disabled={photoUploading}
                className="px-3.5 py-2 rounded-xl bg-white/10 hover:bg-rose-500/40 text-rose-200 border border-white/20 text-xs font-bold transition flex items-center gap-1.5"
              >
                <Trash2 className="w-3.5 h-3.5" />
                <span>{t("removePhoto") || "Remove Photo"}</span>
              </button>
            )}

            <button
              type="button"
              onClick={() => setEditMode(!editMode)}
              className="px-4 py-2 rounded-xl bg-white text-[#0F566B] hover:bg-sky-50 text-xs font-extrabold shadow-sm transition flex items-center gap-1.5"
            >
              <Edit3 className="w-3.5 h-3.5" />
              <span>{editMode ? "Cancel Editing" : "Edit Profile"}</span>
            </button>
          </div>

        </div>
      </div>

      {/* MAIN CONTENT AREA */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 -mt-10">
        <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">

          {/* LEFT SIDEBAR: TAB NAVIGATION */}
          <div className="lg:col-span-1 space-y-4">
            <div className="bg-white rounded-3xl p-3 border border-slate-200/80 shadow-sm space-y-1">
              <button
                onClick={() => setActiveTab("overview")}
                className={`w-full flex items-center gap-3 px-4 py-3 rounded-2xl text-xs font-extrabold transition ${
                  activeTab === "overview"
                    ? "bg-[#0F566B] text-white shadow-sm"
                    : "text-slate-600 hover:bg-slate-50"
                }`}
              >
                <User className="w-4 h-4" />
                <span>Overview</span>
              </button>

              <button
                onClick={() => setActiveTab("personal")}
                className={`w-full flex items-center gap-3 px-4 py-3 rounded-2xl text-xs font-extrabold transition ${
                  activeTab === "personal"
                    ? "bg-[#0F566B] text-white shadow-sm"
                    : "text-slate-600 hover:bg-slate-50"
                }`}
              >
                <Briefcase className="w-4 h-4" />
                <span>{isWorker ? "Professional Info" : "Personal Details"}</span>
              </button>

              {isWorker && (
                <>
                  <button
                    onClick={() => setActiveTab("skills")}
                    className={`w-full flex items-center gap-3 px-4 py-3 rounded-2xl text-xs font-extrabold transition ${
                      activeTab === "skills"
                        ? "bg-[#0F566B] text-white shadow-sm"
                        : "text-slate-600 hover:bg-slate-50"
                    }`}
                  >
                    <Wrench className="w-4 h-4" />
                    <span>Skills & Expertise</span>
                  </button>

                  <button
                    onClick={() => setActiveTab("availability")}
                    className={`w-full flex items-center gap-3 px-4 py-3 rounded-2xl text-xs font-extrabold transition ${
                      activeTab === "availability"
                        ? "bg-[#0F566B] text-white shadow-sm"
                        : "text-slate-600 hover:bg-slate-50"
                    }`}
                  >
                    <Clock className="w-4 h-4" />
                    <span>Availability & Hours</span>
                  </button>

                  <button
                    onClick={() => setActiveTab("portfolio")}
                    className={`w-full flex items-center gap-3 px-4 py-3 rounded-2xl text-xs font-extrabold transition ${
                      activeTab === "portfolio"
                        ? "bg-[#0F566B] text-white shadow-sm"
                        : "text-slate-600 hover:bg-slate-50"
                    }`}
                  >
                    <ImageIcon className="w-4 h-4" />
                    <span>Portfolio & Work</span>
                  </button>

                  <button
                    onClick={() => setActiveTab("certificates")}
                    className={`w-full flex items-center gap-3 px-4 py-3 rounded-2xl text-xs font-extrabold transition ${
                      activeTab === "certificates"
                        ? "bg-[#0F566B] text-white shadow-sm"
                        : "text-slate-600 hover:bg-slate-50"
                    }`}
                  >
                    <Award className="w-4 h-4" />
                    <span>Certificates</span>
                  </button>

                  <button
                    onClick={() => setActiveTab("performance")}
                    className={`w-full flex items-center gap-3 px-4 py-3 rounded-2xl text-xs font-extrabold transition ${
                      activeTab === "performance"
                        ? "bg-[#0F566B] text-white shadow-sm"
                        : "text-slate-600 hover:bg-slate-50"
                    }`}
                  >
                    <TrendingUp className="w-4 h-4" />
                    <span>Performance</span>
                  </button>
                </>
              )}

              <button
                onClick={() => setActiveTab("security")}
                className={`w-full flex items-center gap-3 px-4 py-3 rounded-2xl text-xs font-extrabold transition ${
                  activeTab === "security"
                    ? "bg-[#0F566B] text-white shadow-sm"
                    : "text-slate-600 hover:bg-slate-50"
                }`}
              >
                <Lock className="w-4 h-4" />
                <span>Account & Security</span>
              </button>
            </div>

            {/* TRUST & VERIFICATION CARD */}
            {isWorker && (
              <div className="bg-gradient-to-br from-slate-900 to-slate-800 text-white rounded-3xl p-5 shadow-sm space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-extrabold text-sky-400 uppercase tracking-wider">AI Trust Score</span>
                  <Sparkles className="w-4 h-4 text-amber-400" />
                </div>
                <div className="flex items-baseline gap-2">
                  <span className="text-3xl font-black">{trustScore}</span>
                  <span className="text-xs text-slate-400 font-bold">/ 100</span>
                </div>
                <div className="w-full bg-slate-700 h-2 rounded-full overflow-hidden">
                  <div className="bg-gradient-to-r from-sky-400 to-emerald-400 h-full rounded-full" style={{ width: `${trustScore}%` }} />
                </div>
                <p className="text-[11px] text-slate-300 font-medium">
                  High trust score increases profile ranking and job match rate across Sri Lanka.
                </p>
              </div>
            )}
          </div>

          {/* RIGHT MAIN CARD: ACTIVE TAB VIEW */}
          <div className="lg:col-span-3 space-y-6">

            {/* ── 1. OVERVIEW TAB ────────────────────────────────────────── */}
            {activeTab === "overview" && (
              <div className="bg-white rounded-3xl p-6 sm:p-8 border border-slate-200/80 shadow-sm space-y-6">
                <div>
                  <h2 className="text-lg sm:text-xl font-extrabold text-slate-900">Profile Overview</h2>
                  <p className="text-xs text-slate-500 font-medium mt-0.5">
                    {isWorker ? "Summary of your workforce profile and service capabilities" : "Your personal account profile on IWS.LK"}
                  </p>
                </div>

                {/* BIO */}
                <div className="p-5 bg-slate-50 rounded-2xl border border-slate-200/70 space-y-2">
                  <h3 className="text-xs font-extrabold text-slate-700 uppercase tracking-wider">About</h3>
                  <p className="text-xs text-slate-600 leading-relaxed">
                    {profile?.bio || (isWorker ? "No professional bio provided yet. Click 'Edit Profile' to add your bio and experience." : "Welcome to your IWS.LK account profile.")}
                  </p>
                </div>

                {/* SUMMARY DETAILS GRID */}
                <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4">
                  <div className="p-4 bg-white rounded-2xl border border-slate-200/80 space-y-1">
                    <span className="text-[11px] font-bold text-slate-400 uppercase">District</span>
                    <p className="text-xs font-extrabold text-slate-800">{profile?.district || "Colombo"}</p>
                  </div>

                  <div className="p-4 bg-white rounded-2xl border border-slate-200/80 space-y-1">
                    <span className="text-[11px] font-bold text-slate-400 uppercase">Town / City</span>
                    <p className="text-xs font-extrabold text-slate-800">{profile?.town || "Moratuwa"}</p>
                  </div>

                  <div className="p-4 bg-white rounded-2xl border border-slate-200/80 space-y-1">
                    <span className="text-[11px] font-bold text-slate-400 uppercase">Role</span>
                    <p className="text-xs font-extrabold text-slate-800">{formatSentenceCase(profile?.role || rawRole)}</p>
                  </div>

                  {isWorker && (
                    <>
                      <div className="p-4 bg-white rounded-2xl border border-slate-200/80 space-y-1">
                        <span className="text-[11px] font-bold text-slate-400 uppercase">Primary Category</span>
                        <p className="text-xs font-extrabold text-slate-800">{profile?.category || "Plumbing"}</p>
                      </div>

                      <div className="p-4 bg-white rounded-2xl border border-slate-200/80 space-y-1">
                        <span className="text-[11px] font-bold text-slate-400 uppercase">Experience</span>
                        <p className="text-xs font-extrabold text-slate-800">{profile?.experience_years || 3} Years</p>
                      </div>

                      <div className="p-4 bg-white rounded-2xl border border-slate-200/80 space-y-1">
                        <span className="text-[11px] font-bold text-slate-400 uppercase">Hourly Rate</span>
                        <p className="text-xs font-extrabold text-[#0F566B]">Rs. {profile?.hourly_rate_lkr || 1500} / hr</p>
                      </div>
                    </>
                  )}
                </div>

                {/* WORKER SKILLS BADGES PREVIEW */}
                {isWorker && (
                  <div className="space-y-2 pt-2">
                    <div className="flex items-center justify-between">
                      <h3 className="text-xs font-extrabold text-slate-800">Skills</h3>
                      <button onClick={() => setActiveTab("skills")} className="text-[11px] font-bold text-[#0F566B] hover:underline">
                        Manage Skills
                      </button>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      {(profile?.skills_structured?.length ? profile.skills_structured : [{ skill_name: "General Maintenance", level: "Expert" }]).map((sk, idx) => (
                        <span key={idx} className="px-3 py-1.5 bg-sky-50 text-[#0F566B] border border-sky-200 text-xs font-bold rounded-xl flex items-center gap-1.5">
                          <span>{sk.skill_name}</span>
                          <span className="text-[10px] text-sky-600/80">({sk.level || "Intermediate"})</span>
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* ── 2. PERSONAL / PROFESSIONAL DETAILS FORM ────────────────── */}
            {(activeTab === "personal" || editMode) && (
              <div className="bg-white rounded-3xl p-6 sm:p-8 border border-slate-200/80 shadow-sm space-y-6">
                <div>
                  <h2 className="text-lg sm:text-xl font-extrabold text-slate-900">
                    {isWorker ? "Professional & Personal Details" : "Edit Personal Details"}
                  </h2>
                  <p className="text-xs text-slate-500 font-medium mt-0.5">
                    Update your contact information, location, and service preferences.
                  </p>
                </div>

                <form onSubmit={handleSaveProfile} className="space-y-4 text-xs">
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label className="block font-bold text-slate-700 mb-1">First Name</label>
                      <input
                        type="text"
                        value={formData.first_name}
                        onChange={(e) => setFormData({ ...formData, first_name: e.target.value })}
                        className="w-full px-3.5 py-3 rounded-2xl border border-slate-200 font-semibold outline-none focus:border-[#0F566B]"
                        required
                      />
                    </div>

                    <div>
                      <label className="block font-bold text-slate-700 mb-1">Last Name</label>
                      <input
                        type="text"
                        value={formData.last_name}
                        onChange={(e) => setFormData({ ...formData, last_name: e.target.value })}
                        className="w-full px-3.5 py-3 rounded-2xl border border-slate-200 font-semibold outline-none focus:border-[#0F566B]"
                        required
                      />
                    </div>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label className="block font-bold text-slate-700 mb-1">Phone Number</label>
                      <input
                        type="text"
                        value={formData.phone}
                        onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
                        className="w-full px-3.5 py-3 rounded-2xl border border-slate-200 font-semibold outline-none focus:border-[#0F566B]"
                        placeholder="0771234567"
                      />
                    </div>

                    <div>
                      <label className="block font-bold text-slate-700 mb-1">District</label>
                      <select
                        value={formData.district}
                        onChange={(e) => setFormData({ ...formData, district: e.target.value })}
                        className="w-full px-3.5 py-3 rounded-2xl border border-slate-200 font-semibold outline-none focus:border-[#0F566B] bg-white cursor-pointer"
                      >
                        {SRI_LANKA_DISTRICTS.map((d) => (
                          <option key={d} value={d}>{d}</option>
                        ))}
                      </select>
                    </div>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label className="block font-bold text-slate-700 mb-1">Town / City</label>
                      <input
                        type="text"
                        value={formData.town}
                        onChange={(e) => setFormData({ ...formData, town: e.target.value })}
                        className="w-full px-3.5 py-3 rounded-2xl border border-slate-200 font-semibold outline-none focus:border-[#0F566B]"
                        placeholder="e.g. Moratuwa"
                      />
                    </div>

                    <div>
                      <label className="block font-bold text-slate-700 mb-1">Street Address</label>
                      <input
                        type="text"
                        value={formData.address}
                        onChange={(e) => setFormData({ ...formData, address: e.target.value })}
                        className="w-full px-3.5 py-3 rounded-2xl border border-slate-200 font-semibold outline-none focus:border-[#0F566B]"
                        placeholder="Optional"
                      />
                    </div>
                  </div>

                  {isWorker && (
                    <>
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                        <div>
                          <label className="block font-bold text-slate-700 mb-1">Professional Title</label>
                          <input
                            type="text"
                            value={formData.title}
                            onChange={(e) => setFormData({ ...formData, title: e.target.value })}
                            className="w-full px-3.5 py-3 rounded-2xl border border-slate-200 font-semibold outline-none focus:border-[#0F566B]"
                            placeholder="e.g. Senior Electrician"
                          />
                        </div>

                        <div>
                          <label className="block font-bold text-slate-700 mb-1">Primary Category</label>
                          <select
                            value={formData.category}
                            onChange={(e) => setFormData({ ...formData, category: e.target.value })}
                            className="w-full px-3.5 py-3 rounded-2xl border border-slate-200 font-semibold outline-none focus:border-[#0F566B] bg-white cursor-pointer"
                          >
                            {CATEGORIES.map((c) => (
                              <option key={c} value={c}>{c}</option>
                            ))}
                          </select>
                        </div>
                      </div>

                      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                        <div>
                          <label className="block font-bold text-slate-700 mb-1">Hourly Rate (LKR)</label>
                          <input
                            type="number"
                            value={formData.hourly_rate_lkr}
                            onChange={(e) => setFormData({ ...formData, hourly_rate_lkr: Number(e.target.value) })}
                            className="w-full px-3.5 py-3 rounded-2xl border border-slate-200 font-semibold outline-none focus:border-[#0F566B]"
                          />
                        </div>

                        <div>
                          <label className="block font-bold text-slate-700 mb-1">Min Charge (LKR)</label>
                          <input
                            type="number"
                            value={formData.min_service_charge_lkr}
                            onChange={(e) => setFormData({ ...formData, min_service_charge_lkr: Number(e.target.value) })}
                            className="w-full px-3.5 py-3 rounded-2xl border border-slate-200 font-semibold outline-none focus:border-[#0F566B]"
                          />
                        </div>

                        <div>
                          <label className="block font-bold text-slate-700 mb-1">Service Radius (KM)</label>
                          <input
                            type="number"
                            value={formData.service_radius_km}
                            onChange={(e) => setFormData({ ...formData, service_radius_km: Number(e.target.value) })}
                            className="w-full px-3.5 py-3 rounded-2xl border border-slate-200 font-semibold outline-none focus:border-[#0F566B]"
                          />
                        </div>
                      </div>
                    </>
                  )}

                  <div>
                    <label className="block font-bold text-slate-700 mb-1">About / Bio</label>
                    <textarea
                      rows={3}
                      value={formData.bio}
                      onChange={(e) => setFormData({ ...formData, bio: e.target.value })}
                      className="w-full px-3.5 py-3 rounded-2xl border border-slate-200 font-semibold outline-none focus:border-[#0F566B]"
                      placeholder="Write a brief description..."
                    />
                  </div>

                  <div className="pt-2 flex items-center justify-end gap-3">
                    <button
                      type="button"
                      onClick={() => setEditMode(false)}
                      className="px-5 py-2.5 rounded-2xl border border-slate-200 text-slate-700 font-bold hover:bg-slate-50 transition"
                    >
                      Cancel
                    </button>

                    <button
                      type="submit"
                      disabled={saving}
                      className="px-6 py-2.5 rounded-2xl bg-[#0F566B] hover:bg-[#0c4454] text-white font-extrabold shadow-md shadow-[#0F566B]/20 transition flex items-center gap-2"
                    >
                      {saving ? (
                        <>
                          <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
                          <span>Saving...</span>
                        </>
                      ) : (
                        <>
                          <Save className="w-4 h-4" />
                          <span>Save Changes</span>
                        </>
                      )}
                    </button>
                  </div>
                </form>
              </div>
            )}

            {/* ── 3. SKILLS & EXPERTISE (WORKER ONLY) ──────────────────────── */}
            {isWorker && activeTab === "skills" && (
              <div className="bg-white rounded-3xl p-6 sm:p-8 border border-slate-200/80 shadow-sm space-y-6">
                <div className="flex items-center justify-between">
                  <div>
                    <h2 className="text-lg sm:text-xl font-extrabold text-slate-900">Skills & Expertise</h2>
                    <p className="text-xs text-slate-500 font-medium mt-0.5">
                      Add verified competencies to improve your match score on available tasks.
                    </p>
                  </div>

                  <button
                    onClick={() => setShowSkillModal(true)}
                    className="px-4 py-2 bg-[#0F566B] hover:bg-[#0c4454] text-white text-xs font-bold rounded-2xl shadow-sm transition flex items-center gap-1.5"
                  >
                    <Plus className="w-4 h-4" />
                    <span>Add Skill</span>
                  </button>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  {(profile?.skills_structured || []).map((sk, idx) => (
                    <div key={idx} className="p-4 rounded-2xl border border-slate-200/80 bg-slate-50/50 flex items-center justify-between">
                      <div className="space-y-1">
                        <div className="flex items-center gap-2">
                          <h3 className="text-xs font-extrabold text-slate-900">{sk.skill_name}</h3>
                          <span className="px-2 py-0.5 bg-sky-100 text-sky-800 text-[10px] font-bold rounded">
                            {sk.level}
                          </span>
                        </div>
                        <p className="text-[11px] text-slate-400">
                          {sk.category || "General"} • {sk.years_experience || 2} yrs exp
                        </p>
                      </div>

                      <button
                        onClick={() => handleDeleteSkill(sk.skill_name)}
                        className="p-2 text-slate-400 hover:text-rose-600 hover:bg-rose-50 rounded-xl transition"
                        title="Remove Skill"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* ── 4. AVAILABILITY & HOURS (WORKER ONLY) ───────────────────── */}
            {isWorker && activeTab === "availability" && (
              <div className="bg-white rounded-3xl p-6 sm:p-8 border border-slate-200/80 shadow-sm space-y-6">
                <div>
                  <h2 className="text-lg sm:text-xl font-extrabold text-slate-900">Availability & Working Hours</h2>
                  <p className="text-xs text-slate-500 font-medium mt-0.5">
                    Manage your daily working hours and emergency response mode.
                  </p>
                </div>

                {/* EMERGENCY CALLOUT TOGGLE */}
                <div className="p-5 bg-sky-50 border border-sky-200/80 rounded-2xl flex items-center justify-between">
                  <div className="space-y-1">
                    <span className="text-xs font-extrabold text-sky-900 flex items-center gap-1.5">
                      <Zap className="w-4 h-4 text-amber-500" />
                      Emergency Callout Availability
                    </span>
                    <p className="text-[11px] text-sky-700 font-medium">
                      Accept urgent 24/7 service requests with priority surge pricing.
                    </p>
                  </div>

                  <button
                    onClick={handleToggleEmergency}
                    className={`px-4 py-2 rounded-xl text-xs font-extrabold transition shadow-sm ${
                      profile?.availability?.emergency_available
                        ? "bg-emerald-600 text-white"
                        : "bg-slate-200 text-slate-600"
                    }`}
                  >
                    {profile?.availability?.emergency_available ? "Active" : "Disabled"}
                  </button>
                </div>

                {/* WEEKLY SCHEDULE */}
                <div className="space-y-2">
                  <h3 className="text-xs font-extrabold text-slate-800">Weekly Schedule</h3>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    {["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"].map((day) => (
                      <div key={day} className="p-3 bg-slate-50 rounded-xl border border-slate-200/70 flex items-center justify-between text-xs font-semibold">
                        <span className="text-slate-700">{day}</span>
                        <span className="text-slate-500 text-[11px] font-bold">
                          {profile?.availability?.schedule?.[day] || (day === "Sunday" ? "Unavailable" : "08:00 - 18:00")}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}

            {/* ── 5. PORTFOLIO & WORK SAMPLES (WORKER ONLY) ────────────────── */}
            {isWorker && activeTab === "portfolio" && (
              <div className="bg-white rounded-3xl p-6 sm:p-8 border border-slate-200/80 shadow-sm space-y-6">
                <div className="flex items-center justify-between">
                  <div>
                    <h2 className="text-lg sm:text-xl font-extrabold text-slate-900">Portfolio & Past Projects</h2>
                    <p className="text-xs text-slate-500 font-medium mt-0.5">
                      Showcase before/after photos of completed client tasks.
                    </p>
                  </div>

                  <button
                    onClick={() => setShowPortfolioModal(true)}
                    className="px-4 py-2 bg-[#0F566B] hover:bg-[#0c4454] text-white text-xs font-bold rounded-2xl shadow-sm transition flex items-center gap-1.5"
                  >
                    <Plus className="w-4 h-4" />
                    <span>Add Project</span>
                  </button>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  {(profile?.portfolio || []).map((p, idx) => (
                    <div key={idx} className="rounded-2xl border border-slate-200 overflow-hidden bg-slate-50 flex flex-col">
                      <div className="h-40 bg-slate-200 relative overflow-hidden">
                        <img src={p.images?.[0] || "https://images.unsplash.com/photo-1581578731548-c64695cc6952?w=500&auto=format&fit=crop"} alt={p.title} className="w-full h-full object-cover" />
                        <span className="absolute top-2 left-2 px-2.5 py-0.5 bg-black/60 text-white backdrop-blur text-[10px] font-bold rounded-lg">
                          {p.category || "General"}
                        </span>
                      </div>
                      <div className="p-4 flex-1 flex flex-col justify-between space-y-2">
                        <div>
                          <h3 className="text-xs font-extrabold text-slate-900">{p.title}</h3>
                          <p className="text-[11px] text-slate-500 line-clamp-2 mt-1">{p.description}</p>
                        </div>
                        <div className="flex items-center justify-between pt-2 border-t border-slate-200/60 text-[11px] text-slate-400">
                          <span>{p.completion_date || "Completed"}</span>
                          <button onClick={() => handleDeletePortfolio(p.id)} className="text-rose-600 hover:underline font-bold">
                            Delete
                          </button>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* ── 6. CERTIFICATES & LICENSES (WORKER ONLY) ────────────────── */}
            {isWorker && activeTab === "certificates" && (
              <div className="bg-white rounded-3xl p-6 sm:p-8 border border-slate-200/80 shadow-sm space-y-6">
                <div className="flex items-center justify-between">
                  <div>
                    <h2 className="text-lg sm:text-xl font-extrabold text-slate-900">Certifications & Licenses</h2>
                    <p className="text-xs text-slate-500 font-medium mt-0.5">
                      Accredited technical credentials (NVQ, TVEC, City & Guilds).
                    </p>
                  </div>

                  <button
                    onClick={() => setShowCertModal(true)}
                    className="px-4 py-2 bg-[#0F566B] hover:bg-[#0c4454] text-white text-xs font-bold rounded-2xl shadow-sm transition flex items-center gap-1.5"
                  >
                    <Plus className="w-4 h-4" />
                    <span>Add Certificate</span>
                  </button>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  {(profile?.certificates || []).map((c, idx) => (
                    <div key={idx} className="p-4 rounded-2xl border border-slate-200 bg-slate-50 flex items-start gap-3.5">
                      <div className="p-2.5 rounded-xl bg-amber-100 text-amber-800">
                        <Award className="w-5 h-5" />
                      </div>
                      <div className="space-y-0.5 flex-1">
                        <h3 className="text-xs font-extrabold text-slate-900">{c.certificate_name}</h3>
                        <p className="text-[11px] text-slate-500 font-medium">{c.issuing_org}</p>
                        <p className="text-[10px] text-slate-400">Issued: {c.issue_date || "2024"}</p>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* ── 7. PERFORMANCE & METRICS (WORKER ONLY) ─────────────────── */}
            {isWorker && activeTab === "performance" && (
              <div className="bg-white rounded-3xl p-6 sm:p-8 border border-slate-200/80 shadow-sm space-y-6">
                <div>
                  <h2 className="text-lg sm:text-xl font-extrabold text-slate-900">Performance Metrics</h2>
                  <p className="text-xs text-slate-500 font-medium mt-0.5">
                    Platform reliability statistics, customer ratings, and completion records.
                  </p>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-4">
                  <div className="p-4 rounded-2xl bg-emerald-50 border border-emerald-100 space-y-1">
                    <span className="text-[10px] font-bold text-emerald-800 uppercase">Completed Jobs</span>
                    <p className="text-2xl font-black text-emerald-950">{profile?.performance?.completed_jobs || 0}</p>
                  </div>

                  <div className="p-4 rounded-2xl bg-sky-50 border border-sky-100 space-y-1">
                    <span className="text-[10px] font-bold text-sky-800 uppercase">Average Rating</span>
                    <p className="text-2xl font-black text-sky-950 flex items-center gap-1">
                      <span>{profile?.performance?.average_rating || "5.0"}</span>
                      <Star className="w-4 h-4 text-amber-500 fill-amber-500" />
                    </p>
                  </div>

                  <div className="p-4 rounded-2xl bg-purple-50 border border-purple-100 space-y-1">
                    <span className="text-[10px] font-bold text-purple-800 uppercase">On-Time Rate</span>
                    <p className="text-2xl font-black text-purple-950">{profile?.performance?.on_time_rate || "98%"}</p>
                  </div>

                  <div className="p-4 rounded-2xl bg-amber-50 border border-amber-100 space-y-1">
                    <span className="text-[10px] font-bold text-amber-800 uppercase">Completion Rate</span>
                    <p className="text-2xl font-black text-amber-950">{profile?.performance?.completion_rate || "99%"}</p>
                  </div>
                </div>
              </div>
            )}

            {/* ── 8. ACCOUNT & SECURITY (ALL ROLES) ───────────────────────── */}
            {activeTab === "security" && (
              <AccountSecurityPanel
                profile={profile}
                oauthLinkStatus={oauthLinkStatus}
                onOpenPasswordModal={() => setShowPasswordModal(true)}
                onToast={showToast}
                onError={setErrorMessage}
                onSignedOutAll={async () => {
                  await logout();
                  navigate("/login", { replace: true });
                }}
              />
            )}

          </div>

        </div>
      </div>

      {/* ── MODALS ────────────────────────────────────────────────────────── */}

      {/* SKILL MODAL */}
      {showSkillModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-3xl max-w-md w-full p-6 space-y-4 shadow-2xl animate-in zoom-in-95">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-extrabold text-slate-900">Add New Skill</h3>
              <button onClick={() => setShowSkillModal(false)} className="p-1 hover:bg-slate-100 rounded-lg">
                <X className="w-5 h-5 text-slate-400" />
              </button>
            </div>

            <form onSubmit={handleAddSkill} className="space-y-3 text-xs">
              <div>
                <label className="block font-bold text-slate-700 mb-1">Skill Name</label>
                <input
                  type="text"
                  value={newSkill.skill_name}
                  onChange={(e) => setNewSkill({ ...newSkill, skill_name: e.target.value })}
                  placeholder="e.g. Inverter AC Installation"
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 font-semibold outline-none focus:border-[#0F566B]"
                  required
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-bold text-slate-700 mb-1">Category</label>
                  <select
                    value={newSkill.category}
                    onChange={(e) => setNewSkill({ ...newSkill, category: e.target.value })}
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 font-semibold outline-none focus:border-[#0F566B] bg-white"
                  >
                    {CATEGORIES.map((c) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block font-bold text-slate-700 mb-1">Proficiency Level</label>
                  <select
                    value={newSkill.level}
                    onChange={(e) => setNewSkill({ ...newSkill, level: e.target.value })}
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 font-semibold outline-none focus:border-[#0F566B] bg-white"
                  >
                    <option value="Beginner">Beginner</option>
                    <option value="Intermediate">Intermediate</option>
                    <option value="Advanced">Advanced</option>
                    <option value="Expert">Expert</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="block font-bold text-slate-700 mb-1">Years of Experience</label>
                <input
                  type="number"
                  min="1"
                  max="40"
                  value={newSkill.years_experience}
                  onChange={(e) => setNewSkill({ ...newSkill, years_experience: Number(e.target.value) })}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 font-semibold outline-none focus:border-[#0F566B]"
                />
              </div>

              <div className="pt-3 flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setShowSkillModal(false)}
                  className="px-4 py-2 border rounded-xl font-bold text-slate-600 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="px-5 py-2 bg-[#0F566B] text-white rounded-xl font-extrabold shadow-sm hover:bg-[#0c4454]"
                >
                  {saving ? "Adding..." : "Add Skill"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* CHANGE PASSWORD MODAL */}
      {showPasswordModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-3xl max-w-md w-full p-6 space-y-4 shadow-2xl animate-in zoom-in-95">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-extrabold text-slate-900">Change Password</h3>
              <button onClick={() => setShowPasswordModal(false)} className="p-1 hover:bg-slate-100 rounded-lg">
                <X className="w-5 h-5 text-slate-400" />
              </button>
            </div>

            <form onSubmit={handleChangePassword} className="space-y-3 text-xs">
              <div>
                <label className="block font-bold text-slate-700 mb-1">
                  {t("currentPasswordLabel") || "Current Password"}
                </label>
                <input
                  type="password"
                  value={passData.current_password}
                  onChange={(e) => setPassData({ ...passData, current_password: e.target.value })}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 font-semibold outline-none focus:border-[#0F566B]"
                />
              </div>

              <div>
                <label className="block font-bold text-slate-700 mb-1">
                  {t("newPasswordLabel") || "New Password"}
                </label>
                <input
                  type="password"
                  value={passData.new_password}
                  onChange={(e) => setPassData({ ...passData, new_password: e.target.value })}
                  placeholder="Min 8 chars with uppercase, number & symbol"
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 font-semibold outline-none focus:border-[#0F566B]"
                  required
                />
                {passData.new_password && (
                  <ul className="mt-2 grid grid-cols-1 sm:grid-cols-2 gap-1 text-[10px] font-semibold">
                    {evaluatePasswordPolicy(passData.new_password).rules.map((r) => (
                      <li key={r.key} className={r.passed ? "text-emerald-700" : "text-slate-400"}>
                        {r.passed ? "✓" : "•"} {r.label}
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div>
                <label className="block font-bold text-slate-700 mb-1">
                  {t("confirmPasswordLabel") || "Confirm New Password"}
                </label>
                <input
                  type="password"
                  value={passData.confirm_password}
                  onChange={(e) => setPassData({ ...passData, confirm_password: e.target.value })}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 font-semibold outline-none focus:border-[#0F566B]"
                  required
                />
              </div>

              {profile?.mfa_enabled && (
                <div>
                  <label className="block font-bold text-slate-700 mb-1">
                    {t("mfaStepUpCodeOptional") || "Authenticator Code (if required for step-up)"}
                  </label>
                  <input
                    type="text"
                    inputMode="numeric"
                    maxLength={8}
                    value={passData.code}
                    onChange={(e) => setPassData({ ...passData, code: e.target.value })}
                    placeholder="123456"
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 font-semibold outline-none focus:border-[#0F566B]"
                  />
                </div>
              )}

              <label className="flex items-center gap-2 pt-1 cursor-pointer text-[11px] font-bold text-slate-600">
                <input
                  type="checkbox"
                  checked={passData.keep_current_session}
                  onChange={(e) => setPassData({ ...passData, keep_current_session: e.target.checked })}
                  className="rounded border-slate-300 text-[#0F566B] focus:ring-[#0F566B]"
                />
                <span>{t("keepCurrentSession") || "Keep this browser session signed in after changing password"}</span>
              </label>

              <div className="pt-3 flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setShowPasswordModal(false)}
                  className="px-4 py-2 border rounded-xl font-bold text-slate-600 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="px-5 py-2 bg-[#0F566B] text-white rounded-xl font-extrabold shadow-sm hover:bg-[#0c4454]"
                >
                  {saving ? "Updating..." : "Update Password"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* PORTFOLIO MODAL */}
      {showPortfolioModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-3xl max-w-md w-full p-6 space-y-4 shadow-2xl animate-in zoom-in-95">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-extrabold text-slate-900">Add Portfolio Project</h3>
              <button onClick={() => setShowPortfolioModal(false)} className="p-1 hover:bg-slate-100 rounded-lg">
                <X className="w-5 h-5 text-slate-400" />
              </button>
            </div>

            <form onSubmit={handleAddPortfolio} className="space-y-3 text-xs">
              <div>
                <label className="block font-bold text-slate-700 mb-1">Project Title</label>
                <input
                  type="text"
                  value={newPortfolio.title}
                  onChange={(e) => setNewPortfolio({ ...newPortfolio, title: e.target.value })}
                  placeholder="e.g. Commercial 3-Phase Wiring"
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 font-semibold outline-none focus:border-[#0F566B]"
                  required
                />
              </div>

              <div>
                <label className="block font-bold text-slate-700 mb-1">Category</label>
                <select
                  value={newPortfolio.category}
                  onChange={(e) => setNewPortfolio({ ...newPortfolio, category: e.target.value })}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 font-semibold outline-none focus:border-[#0F566B] bg-white"
                >
                  {CATEGORIES.map((c) => (
                    <option key={c} value={c}>{c}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block font-bold text-slate-700 mb-1">Description</label>
                <textarea
                  rows={2}
                  value={newPortfolio.description}
                  onChange={(e) => setNewPortfolio({ ...newPortfolio, description: e.target.value })}
                  placeholder="Describe the problem, tools used, and solution delivered..."
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 font-semibold outline-none focus:border-[#0F566B]"
                />
              </div>

              <div>
                <label className="block font-bold text-slate-700 mb-1">Image URL</label>
                <input
                  type="url"
                  value={newPortfolio.images[0]}
                  onChange={(e) => setNewPortfolio({ ...newPortfolio, images: [e.target.value] })}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 font-semibold outline-none focus:border-[#0F566B]"
                />
              </div>

              <div className="pt-3 flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setShowPortfolioModal(false)}
                  className="px-4 py-2 border rounded-xl font-bold text-slate-600 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="px-5 py-2 bg-[#0F566B] text-white rounded-xl font-extrabold shadow-sm hover:bg-[#0c4454]"
                >
                  {saving ? "Saving..." : "Save Project"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* CERTIFICATE MODAL */}
      {showCertModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-3xl max-w-md w-full p-6 space-y-4 shadow-2xl animate-in zoom-in-95">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-extrabold text-slate-900">Add Certificate</h3>
              <button onClick={() => setShowCertModal(false)} className="p-1 hover:bg-slate-100 rounded-lg">
                <X className="w-5 h-5 text-slate-400" />
              </button>
            </div>

            <form onSubmit={handleAddCert} className="space-y-3 text-xs">
              <div>
                <label className="block font-bold text-slate-700 mb-1">Certificate Name</label>
                <input
                  type="text"
                  value={newCert.certificate_name}
                  onChange={(e) => setNewCert({ ...newCert, certificate_name: e.target.value })}
                  placeholder="e.g. NVQ Level 4 Electrician"
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 font-semibold outline-none focus:border-[#0F566B]"
                  required
                />
              </div>

              <div>
                <label className="block font-bold text-slate-700 mb-1">Issuing Organization</label>
                <input
                  type="text"
                  value={newCert.issuing_org}
                  onChange={(e) => setNewCert({ ...newCert, issuing_org: e.target.value })}
                  placeholder="e.g. TVEC Sri Lanka"
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 font-semibold outline-none focus:border-[#0F566B]"
                  required
                />
              </div>

              <div>
                <label className="block font-bold text-slate-700 mb-1">Issue Year</label>
                <input
                  type="text"
                  value={newCert.issue_date}
                  onChange={(e) => setNewCert({ ...newCert, issue_date: e.target.value })}
                  placeholder="2024"
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 font-semibold outline-none focus:border-[#0F566B]"
                />
              </div>

              <div className="pt-3 flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setShowCertModal(false)}
                  className="px-4 py-2 border rounded-xl font-bold text-slate-600 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="px-5 py-2 bg-[#0F566B] text-white rounded-xl font-extrabold shadow-sm hover:bg-[#0c4454]"
                >
                  {saving ? "Saving..." : "Save Certificate"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

    </div>
  );
}