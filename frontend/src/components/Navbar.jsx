import { useEffect, useState, useRef, useCallback } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  Globe,
  Bell,
  ChevronDown,
  User,
  LogOut,
  Settings,
  HelpCircle,
  Menu,
  X,
  Sparkles,
  CheckCircle2,
  ShieldCheck,
  Briefcase,
  PlusCircle,
  LayoutDashboard,
} from "lucide-react";
import { useLanguage } from "../context/LanguageContext";
import { getNotifications, markNotificationRead } from "../services/api";

function getStoredUser() {
  try {
    return JSON.parse(localStorage.getItem("user") || "null");
  } catch {
    return null;
  }
}

function getUserRole(user) {
  if (!user || !user.role) return null;
  return String(user.role).trim().toUpperCase();
}

function getDashboardPath(user) {
  const role = getUserRole(user);
  if (role === "ADMIN") return "/admin-dashboard";
  if (role === "CLIENT") return "/client-dashboard";
  if (role === "WORKER") return "/worker-dashboard";
  return "/tasks";
}

function formatSentenceCase(str) {
  if (!str) return "";
  return str.charAt(0).toUpperCase() + str.slice(1).toLowerCase();
}

const LANGUAGE_LABELS = {
  en: "English",
  ta: "தமிழ்",
  si: "සිංහල",
};

export default function Navbar() {
  const navigate = useNavigate();
  const location = useLocation();
  const { t, language, setLanguage } = useLanguage();

  const token = localStorage.getItem("token");
  const [user, setUser] = useState(getStoredUser());
  const role = getUserRole(user);

  useEffect(() => {
    const handleAuthChange = () => {
      setUser(getStoredUser());
    };
    window.addEventListener("auth-changed", handleAuthChange);
    window.addEventListener("storage", handleAuthChange);
    return () => {
      window.removeEventListener("auth-changed", handleAuthChange);
      window.removeEventListener("storage", handleAuthChange);
    };
  }, []);

  // Dropdown States
  const [langMenuOpen, setLangMenuOpen] = useState(false);
  const [notifMenuOpen, setNotifMenuOpen] = useState(false);
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  // Notification State
  const [notifications, setNotifications] = useState([]);
  const [notifLoading, setNotifLoading] = useState(false);

  // Refs for click outside
  const langRef = useRef(null);
  const notifRef = useRef(null);
  const userRef = useRef(null);

  // Fetch Notifications
  const fetchNotifications = useCallback(async () => {
    if (!token) return;
    try {
      setNotifLoading(true);
      const res = await getNotifications();
      const safeList = Array.isArray(res)
        ? res
        : Array.isArray(res?.notifications)
        ? res.notifications
        : Array.isArray(res?.data)
        ? res.data
        : [];
      setNotifications(safeList);
    } catch (err) {
      console.error("Notifications fetch error:", err);
      setNotifications([]);
    } finally {
      setNotifLoading(false);
    }
  }, [token]);

  useEffect(() => {
    const initialTimer = setTimeout(fetchNotifications, 0);
    // Poll notifications every 60 seconds
    const interval = setInterval(fetchNotifications, 60000);
    return () => {
      clearTimeout(initialTimer);
      clearInterval(interval);
    };
  }, [fetchNotifications]);

  // Click Outside & Escape handler
  useEffect(() => {
    function handleClickOutside(event) {
      if (langRef.current && !langRef.current.contains(event.target)) {
        setLangMenuOpen(false);
      }
      if (notifRef.current && !notifRef.current.contains(event.target)) {
        setNotifMenuOpen(false);
      }
      if (userRef.current && !userRef.current.contains(event.target)) {
        setUserMenuOpen(false);
      }
    }

    function handleKeyDown(event) {
      if (event.key === "Escape") {
        setLangMenuOpen(false);
        setNotifMenuOpen(false);
        setUserMenuOpen(false);
        setMobileMenuOpen(false);
      }
    }

    document.addEventListener("mousedown", handleClickOutside);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, []);

  // Close mobile menu on route change
  useEffect(() => {
    const timer = setTimeout(() => {
      setMobileMenuOpen(false);
      setLangMenuOpen(false);
      setNotifMenuOpen(false);
      setUserMenuOpen(false);
    }, 0);
    return () => clearTimeout(timer);
  }, [location.pathname]);

  const handleMarkAllRead = async () => {
    const unread = notifications.filter((n) => !n.read);
    for (const item of unread) {
      try {
        await markNotificationRead(item.id);
      } catch (err) {
        console.error("Mark read error:", err);
      }
    }
    fetchNotifications();
  };

  const handleReadSingle = async (id) => {
    try {
      await markNotificationRead(id);
      fetchNotifications();
    } catch (err) {
      console.error("Mark read error:", err);
    }
  };

  const handleLogout = () => {
    localStorage.removeItem("token");
    localStorage.removeItem("user");
    setLangMenuOpen(false);
    setNotifMenuOpen(false);
    setUserMenuOpen(false);
    setMobileMenuOpen(false);
    navigate("/login", { replace: true });
  };

  // Safe unread count
  const unreadCount = notifications.filter((n) => Boolean(n && !n.read)).length;

  // Formatted User Display
  const userFirstName = user?.first_name || user?.name || "User";
  const userLastName = user?.last_name || "";
  const displayName = formatSentenceCase(`${userFirstName} ${userLastName}`.trim());
  const displayRole = formatSentenceCase(role || "Member");
  const avatarInitial = userFirstName.charAt(0).toUpperCase() || "U";

  // Role-Aware Desktop Navigation Items
  const getNavLinks = () => {
    if (role === "CLIENT") {
      return [
        { to: "/client-dashboard", label: t("dashboard"), icon: <LayoutDashboard className="w-4 h-4" /> },
        { to: "/post-task", label: t("postTask"), icon: <PlusCircle className="w-4 h-4" /> },
        { to: "/my-jobs", label: t("myJobs"), icon: <Briefcase className="w-4 h-4" /> },
        { to: "/profile", label: t("profile"), icon: <User className="w-4 h-4" /> },
      ];
    }
    if (role === "WORKER") {
      return [
        { to: "/worker-dashboard", label: t("dashboard"), icon: <LayoutDashboard className="w-4 h-4" /> },
        { to: "/tasks", label: t("tasks"), icon: <Briefcase className="w-4 h-4" /> },
        { to: "/my-jobs", label: t("myJobs"), icon: <Briefcase className="w-4 h-4" /> },
        { to: "/profile", label: t("profile"), icon: <User className="w-4 h-4" /> },
      ];
    }
    if (role === "ADMIN") {
      return [
        { to: "/admin-dashboard", label: t("adminDashboard"), icon: <LayoutDashboard className="w-4 h-4" /> },
        { to: "/tasks", label: t("tasks"), icon: <Briefcase className="w-4 h-4" /> },
        { to: "/profile", label: t("profile"), icon: <User className="w-4 h-4" /> },
      ];
    }
    return [
      { to: "/tasks", label: t("tasks"), icon: <Briefcase className="w-4 h-4" /> },
    ];
  };

  const navLinks = getNavLinks();

  return (
    <header className="sticky top-0 z-40 h-[70px] bg-[#0F566B] text-white border-b border-white/10 shadow-sm transition-all duration-200">
      <div className="mx-auto max-w-7xl h-full px-4 sm:px-6 lg:px-8 flex items-center justify-between gap-4">

        {/* 1. BRAND AREA */}
        <div className="flex items-center gap-6">
          <Link
            to={token && user ? getDashboardPath(user) : "/login"}
            className="flex items-center gap-2 group focus:outline-none focus-visible:ring-2 focus-visible:ring-white/50 rounded-xl"
            aria-label="IWS.LK Homepage"
          >
            <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-[#167D95] to-sky-400 flex items-center justify-center shadow-sm">
              <Sparkles className="w-5 h-5 text-white" />
            </div>
            <div className="flex flex-col">
              <span className="text-xl font-extrabold tracking-tight text-white group-hover:text-sky-200 transition">
                IWS<span className="text-sky-300">.LK</span>
              </span>
            </div>
          </Link>
        </div>

        {/* 2. CENTERED ROLE NAVIGATION (DESKTOP) */}
        {token && (
          <nav className="hidden md:flex items-center gap-1.5 bg-black/10 p-1.5 rounded-2xl border border-white/10" aria-label="Main Navigation">
            {navLinks.map((link) => {
              const isActive = location.pathname === link.to;
              return (
                <Link
                  key={link.to}
                  to={link.to}
                  className={`px-3.5 py-1.5 text-xs font-bold rounded-xl transition-all duration-150 flex items-center gap-1.5 ${
                    isActive
                      ? "bg-white/20 text-white shadow-sm font-extrabold"
                      : "text-white/75 hover:text-white hover:bg-white/10"
                  }`}
                  aria-current={isActive ? "page" : undefined}
                >
                  {link.label}
                </Link>
              );
            })}
          </nav>
        )}

        {/* 3. RIGHT CONTROLS: LANGUAGE + NOTIFICATIONS + USER MENU */}
        <div className="flex items-center gap-2.5 sm:gap-3">

          {/* LANGUAGE SELECTOR DROPDOWN */}
          <div className="relative" ref={langRef}>
            <button
              onClick={() => {
                setLangMenuOpen(!langMenuOpen);
                setNotifMenuOpen(false);
                setUserMenuOpen(false);
              }}
              className="flex items-center gap-1.5 px-3 py-2 rounded-xl bg-white/10 hover:bg-white/15 border border-white/10 text-xs font-bold transition focus:outline-none focus-visible:ring-2 focus-visible:ring-white/40"
              aria-label="Change Language"
              aria-expanded={langMenuOpen}
            >
              <Globe className="w-3.5 h-3.5 text-sky-300" />
              <span>{LANGUAGE_LABELS[language] || "English"}</span>
              <ChevronDown className={`w-3 h-3 text-white/70 transition-transform duration-200 ${langMenuOpen ? "rotate-180" : ""}`} />
            </button>

            {langMenuOpen && (
              <div className="absolute right-0 mt-2 w-36 rounded-2xl bg-white text-slate-900 shadow-xl border border-slate-100 p-1.5 z-50 animate-in fade-in zoom-in-95">
                {Object.entries(LANGUAGE_LABELS).map(([code, name]) => (
                  <button
                    key={code}
                    onClick={() => {
                      setLanguage(code);
                      setLangMenuOpen(false);
                    }}
                    className={`w-full text-left px-3 py-2 text-xs font-bold rounded-xl transition flex items-center justify-between ${
                      language === code
                        ? "bg-[#0F566B] text-white"
                        : "text-slate-700 hover:bg-slate-100"
                    }`}
                  >
                    <span>{name}</span>
                    {language === code && <CheckCircle2 className="w-3.5 h-3.5 text-sky-300" />}
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* NOTIFICATION ICON BUTTON & PANEL */}
          {token && (
            <div className="relative" ref={notifRef}>
              <button
                onClick={() => {
                  setNotifMenuOpen(!notifMenuOpen);
                  setLangMenuOpen(false);
                  setUserMenuOpen(false);
                }}
                className="relative w-10 h-10 rounded-xl bg-white/10 hover:bg-white/15 border border-white/10 flex items-center justify-center transition focus:outline-none focus-visible:ring-2 focus-visible:ring-white/40"
                aria-label="View notifications"
                aria-expanded={notifMenuOpen}
              >
                <Bell className="w-4 h-4 text-white" />
                {unreadCount > 0 && (
                  <span className="absolute -top-1 -right-1 min-w-[18px] h-[18px] bg-rose-500 text-white font-extrabold text-[10px] rounded-full flex items-center justify-center px-1 shadow-sm ring-2 ring-[#0F566B]">
                    {unreadCount > 9 ? "9+" : unreadCount}
                  </span>
                )}
              </button>

              {notifMenuOpen && (
                <div className="absolute right-0 mt-2 w-80 sm:w-96 rounded-3xl bg-white text-slate-900 shadow-2xl border border-slate-100 p-4 z-50 animate-in fade-in zoom-in-95 space-y-3">
                  <div className="flex items-center justify-between pb-2 border-b border-slate-100">
                    <div className="flex items-center gap-1.5">
                      <span className="font-extrabold text-sm text-slate-900">{t("notifications") || "Notifications"}</span>
                      {unreadCount > 0 && (
                        <span className="text-[10px] bg-rose-50 text-rose-600 font-extrabold px-2 py-0.5 rounded-full">
                          {unreadCount} new
                        </span>
                      )}
                    </div>
                    {unreadCount > 0 && (
                      <button
                        onClick={handleMarkAllRead}
                        className="text-[11px] font-bold text-[#167D95] hover:underline"
                      >
                        {t("markAllAsRead") || "Mark all read"}
                      </button>
                    )}
                  </div>

                  <div className="max-h-72 overflow-y-auto space-y-2 pr-1">
                    {notifications.length === 0 ? (
                      <div className="py-8 text-center space-y-1">
                        <p className="text-xs font-bold text-slate-700">{t("allCaughtUp") || "You're all caught up"}</p>
                        <p className="text-[11px] text-slate-400">{t("noNewNotifications") || "No new notifications."}</p>
                      </div>
                    ) : (
                      notifications.slice(0, 8).map((n) => (
                        <div
                          key={n.id}
                          onClick={() => handleReadSingle(n.id)}
                          className={`p-3 rounded-2xl cursor-pointer transition border text-xs ${
                            n.read
                              ? "bg-slate-50/50 border-slate-100 text-slate-600"
                              : "bg-blue-50/60 border-blue-100 text-slate-900 font-semibold"
                          }`}
                        >
                          <p className="line-clamp-2 leading-relaxed">{n.message}</p>
                          <p className="text-[10px] text-slate-400 mt-1">
                            {n.created_at ? new Date(n.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "Recent"}
                          </p>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>
          )}

          {/* USER PROFILE MENU DROPDOWN */}
          {token && user && (
            <div className="relative" ref={userRef}>
              <button
                onClick={() => {
                  setUserMenuOpen(!userMenuOpen);
                  setLangMenuOpen(false);
                  setNotifMenuOpen(false);
                }}
                className="flex items-center gap-2 p-1.5 pr-3 rounded-2xl bg-white/10 hover:bg-white/15 border border-white/10 transition focus:outline-none focus-visible:ring-2 focus-visible:ring-white/40"
                aria-label="User profile menu"
                aria-expanded={userMenuOpen}
              >
                <div className="w-8 h-8 rounded-xl bg-gradient-to-tr from-sky-400 to-teal-200 text-[#0F566B] font-extrabold text-xs flex items-center justify-center shadow-sm">
                  {avatarInitial}
                </div>
                <div className="hidden sm:flex flex-col text-left">
                  <span className="text-xs font-extrabold text-white leading-tight truncate max-w-[100px]">
                    {userFirstName}
                  </span>
                  <span className="text-[10px] font-semibold text-white/70 leading-none">
                    {displayRole}
                  </span>
                </div>
                <ChevronDown className={`w-3.5 h-3.5 text-white/70 transition-transform duration-200 ${userMenuOpen ? "rotate-180" : ""}`} />
              </button>

              {userMenuOpen && (
                <div className="absolute right-0 mt-2 w-56 rounded-3xl bg-white text-slate-900 shadow-2xl border border-slate-100 p-2 z-50 animate-in fade-in zoom-in-95 space-y-1">
                  {/* USER SUMMARY */}
                  <div className="p-3 bg-slate-50 rounded-2xl border border-slate-100/80 mb-1">
                    <p className="font-extrabold text-xs text-slate-900 truncate">{displayName}</p>
                    <div className="flex items-center gap-1.5 mt-0.5">
                      <span className="text-[10px] bg-blue-50 text-[#0F566B] font-extrabold px-2 py-0.5 rounded-full">
                        {displayRole}
                      </span>
                      <span className="text-[10px] text-emerald-600 font-bold flex items-center gap-0.5">
                        <ShieldCheck className="w-3 h-3" />
                        Verified
                      </span>
                    </div>
                  </div>

                  <Link
                    to="/profile"
                    onClick={() => setUserMenuOpen(false)}
                    className="flex items-center gap-2 px-3 py-2 rounded-xl text-xs font-bold text-slate-700 hover:bg-slate-100 hover:text-slate-900 transition"
                  >
                    <User className="w-4 h-4 text-slate-400" />
                    <span>{t("profile") || "View Profile"}</span>
                  </Link>

                  <Link
                    to="/profile"
                    onClick={() => setUserMenuOpen(false)}
                    className="flex items-center gap-2 px-3 py-2 rounded-xl text-xs font-bold text-slate-700 hover:bg-slate-100 hover:text-slate-900 transition"
                  >
                    <Settings className="w-4 h-4 text-slate-400" />
                    <span>{t("accountSecurityTab") || "Account Settings"}</span>
                  </Link>

                  <Link
                    to="/emergency-help"
                    onClick={() => setUserMenuOpen(false)}
                    className="flex items-center gap-2 px-3 py-2 rounded-xl text-xs font-bold text-slate-700 hover:bg-slate-100 hover:text-slate-900 transition"
                  >
                    <HelpCircle className="w-4 h-4 text-slate-400" />
                    <span>Help &amp; Emergency SOS</span>
                  </Link>

                  <div className="pt-1 border-t border-slate-100">
                    <button
                      onClick={handleLogout}
                      className="w-full flex items-center gap-2 px-3 py-2 rounded-xl text-xs font-bold text-rose-600 hover:bg-rose-50 transition"
                    >
                      <LogOut className="w-4 h-4 text-rose-500" />
                      <span>{t("logout") || "Sign Out"}</span>
                    </button>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* MOBILE MENU TOGGLE BUTTON */}
          <button
            onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
            className="md:hidden p-2 rounded-xl bg-white/10 hover:bg-white/15 border border-white/10 text-white focus:outline-none"
            aria-label={mobileMenuOpen ? "Close menu" : "Open menu"}
          >
            {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>

        </div>

      </div>

      {/* 4. MOBILE SLIDE-OVER DRAWER */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 flex md:hidden">
          {/* Backdrop */}
          <div
            className="fixed inset-0 bg-black/60 backdrop-blur-sm transition-opacity"
            onClick={() => setMobileMenuOpen(false)}
          />

          {/* Drawer */}
          <div className="relative ml-auto w-4/5 max-w-xs h-full bg-[#0F566B] text-white p-6 shadow-2xl flex flex-col justify-between overflow-y-auto animate-in slide-in-from-right duration-200">
            <div className="space-y-6">

              {/* Drawer Header */}
              <div className="flex items-center justify-between pb-4 border-b border-white/10">
                <div className="flex items-center gap-2">
                  <div className="w-8 h-8 rounded-lg bg-sky-400 flex items-center justify-center text-[#0F566B] font-extrabold text-sm">
                    {avatarInitial}
                  </div>
                  <div>
                    <p className="font-bold text-xs text-white truncate">{displayName}</p>
                    <span className="text-[10px] text-sky-200 font-semibold">{displayRole}</span>
                  </div>
                </div>
                <button
                  onClick={() => setMobileMenuOpen(false)}
                  className="p-1 rounded-lg text-white/70 hover:text-white"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>

              {/* Navigation Links */}
              <nav className="space-y-1.5">
                {navLinks.map((link) => {
                  const isActive = location.pathname === link.to;
                  return (
                    <Link
                      key={link.to}
                      to={link.to}
                      onClick={() => setMobileMenuOpen(false)}
                      className={`flex items-center gap-3 px-4 py-3 rounded-2xl text-xs font-bold transition ${
                        isActive
                          ? "bg-white/20 text-white font-extrabold shadow-sm"
                          : "text-white/75 hover:text-white hover:bg-white/10"
                      }`}
                    >
                      {link.icon}
                      <span>{link.label}</span>
                    </Link>
                  );
                })}
              </nav>

              {/* Language Switcher in Drawer */}
              <div className="pt-4 border-t border-white/10 space-y-2">
                <span className="text-[10px] font-bold text-white/50 uppercase tracking-wider block px-1">
                  {t("selectLanguage") || "Language"}
                </span>
                <div className="grid grid-cols-3 gap-1.5">
                  {Object.entries(LANGUAGE_LABELS).map(([code, name]) => (
                    <button
                      key={code}
                      onClick={() => {
                        setLanguage(code);
                        setMobileMenuOpen(false);
                      }}
                      className={`py-2 text-xs font-bold rounded-xl text-center transition ${
                        language === code
                          ? "bg-white text-[#0F566B] shadow-sm"
                          : "bg-white/10 text-white hover:bg-white/15"
                      }`}
                    >
                      {name}
                    </button>
                  ))}
                </div>
              </div>
            </div>

            {/* Drawer Footer / Sign Out */}
            {token && (
              <div className="pt-6 border-t border-white/10">
                <button
                  onClick={handleLogout}
                  className="w-full flex items-center justify-center gap-2 py-3 bg-rose-600/80 hover:bg-rose-600 text-white text-xs font-bold rounded-2xl transition shadow-sm"
                >
                  <LogOut className="w-4 h-4" />
                  <span>{t("logout") || "Sign Out"}</span>
                </button>
              </div>
            )}
          </div>
        </div>
      )}
    </header>
  );
}