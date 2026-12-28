import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  AlertTriangle,
  Building2,
  Check,
  ChevronDown,
  MailCheck,
  Settings2,
  User,
} from "lucide-react";
import { useAuth } from "../context/useAuth";
import { useLanguage } from "../context/useLanguage";
import { ORG_STATUSES } from "../utils/organizationHelpers";

export default function OrganizationSwitcher({ compact = false, onNavigate = null }) {
  const navigate = useNavigate();
  const { t } = useLanguage();
  const { isAuthenticated, workspace, selectWorkspace } = useAuth();

  const [open, setOpen] = useState(false);
  const [switching, setSwitching] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");
  const containerRef = useRef(null);

  useEffect(() => {
    function handleOutside(event) {
      if (containerRef.current && !containerRef.current.contains(event.target)) {
        setOpen(false);
      }
    }
    function handleEscape(event) {
      if (event.key === "Escape") {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", handleOutside);
    document.addEventListener("keydown", handleEscape);
    return () => {
      document.removeEventListener("mousedown", handleOutside);
      document.removeEventListener("keydown", handleEscape);
    };
  }, []);

  if (!isAuthenticated) {
    return null;
  }

  const activeOrg = workspace?.mode === "organization" ? workspace.organization : null;
  const activeRole = workspace?.membership?.role || null;
  const orgList = Array.isArray(workspace?.organizations) ? workspace.organizations : [];
  const activeTitle = activeOrg
    ? activeOrg.display_name
    : t("workspacePersonalLabel") || "Personal Workspace";

  const handleSelect = async (orgIdOrNull) => {
    setSwitching(true);
    setErrorMessage("");
    try {
      await selectWorkspace(orgIdOrNull);
      setOpen(false);
    } catch (err) {
      setErrorMessage(err?.message || "Unable to switch workspace");
    } finally {
      setSwitching(false);
    }
  };

  const handleGo = (path) => {
    setOpen(false);
    if (typeof onNavigate === "function") {
      onNavigate();
    }
    navigate(path);
  };

  return (
    <div className="relative" ref={containerRef}>
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        disabled={switching}
        aria-label={t("workspaceSwitcherLabel") || "Active Workspace"}
        aria-expanded={open}
        aria-haspopup="menu"
        data-testid="workspace-switcher-trigger"
        className={`flex items-center gap-2 rounded-xl border border-white/15 bg-white/10 hover:bg-white/15 text-white transition focus:outline-none focus-visible:ring-2 focus-visible:ring-white/40 ${
          compact ? "w-full justify-between px-3 py-2 text-xs font-bold" : "px-3 py-2 text-xs font-bold"
        }`}
      >
        <span className="flex items-center gap-1.5 min-w-0">
          {activeOrg ? (
            <Building2 className="w-3.5 h-3.5 text-sky-300 shrink-0" />
          ) : (
            <User className="w-3.5 h-3.5 text-sky-300 shrink-0" />
          )}
          <span className="truncate max-w-[140px]">{activeTitle}</span>
          {activeOrg && activeOrg.status === ORG_STATUSES.SUSPENDED && (
            <AlertTriangle className="w-3.5 h-3.5 text-amber-300 shrink-0" />
          )}
        </span>
        <ChevronDown
          className={`w-3.5 h-3.5 text-white/75 shrink-0 transition-transform ${
            open ? "rotate-180" : ""
          }`}
        />
      </button>

      {open && (
        <div
          role="menu"
          aria-label={t("workspaceSwitcherLabel") || "Active Workspace"}
          className="absolute right-0 mt-2 w-72 rounded-2xl bg-white text-slate-900 shadow-2xl border border-slate-200 p-2 z-50 space-y-1.5"
        >
          <div className="px-2.5 py-1.5 border-b border-slate-100">
            <p className="text-[10px] font-extrabold uppercase tracking-wider text-slate-400">
              {t("workspaceSwitcherLabel") || "Active Workspace"}
            </p>
            {activeOrg && (
              <p className="text-[11px] font-bold text-[#0F566B] mt-0.5 truncate">
                {activeOrg.display_name} {activeRole ? `(${activeRole})` : ""}
              </p>
            )}
          </div>

          {errorMessage && (
            <p className="px-2.5 py-1.5 text-[11px] font-semibold text-rose-600 bg-rose-50 rounded-xl">
              {errorMessage}
            </p>
          )}

          <button
            type="button"
            role="menuitemradio"
            aria-checked={!activeOrg}
            disabled={switching}
            onClick={() => handleSelect(null)}
            data-testid="workspace-switch-personal"
            className={`w-full flex items-center justify-between gap-2 px-3 py-2 rounded-xl text-xs font-bold transition ${
              !activeOrg
                ? "bg-[#0F566B] text-white"
                : "text-slate-700 hover:bg-slate-100"
            }`}
          >
            <span className="flex items-center gap-2 truncate">
              <User className="w-3.5 h-3.5 shrink-0" />
              <span className="truncate">{t("workspacePersonalLabel") || "Personal Workspace"}</span>
            </span>
            {!activeOrg && <Check className="w-3.5 h-3.5 text-sky-300 shrink-0" />}
          </button>

          {orgList.length > 0 && (
            <div className="max-h-52 overflow-y-auto space-y-1 pt-1 border-t border-slate-100">
              {orgList.map((entry) => {
                const org = entry.organization;
                const isSelected = activeOrg?.organization_id === org.organization_id;
                const isArchived = org.status === ORG_STATUSES.ARCHIVED;
                return (
                  <button
                    key={org.organization_id}
                    type="button"
                    role="menuitemradio"
                    aria-checked={isSelected}
                    disabled={switching || isArchived}
                    onClick={() => handleSelect(org.organization_id)}
                    data-testid={`workspace-option-${org.slug || org.organization_id}`}
                    className={`w-full flex items-center justify-between gap-2 px-3 py-2 rounded-xl text-xs font-bold transition text-left ${
                      isSelected
                        ? "bg-[#0F566B] text-white"
                        : isArchived
                        ? "opacity-50 text-slate-400 cursor-not-allowed"
                        : "text-slate-700 hover:bg-slate-100"
                    }`}
                  >
                    <span className="flex flex-col min-w-0">
                      <span className="truncate">{org.display_name}</span>
                      <span
                        className={`text-[10px] font-semibold ${
                          isSelected ? "text-sky-200" : "text-slate-400"
                        }`}
                      >
                        {entry.membership?.role || "member"} • {org.status}
                      </span>
                    </span>
                    {isSelected && <Check className="w-3.5 h-3.5 text-sky-300 shrink-0" />}
                  </button>
                );
              })}
            </div>
          )}

          <div className="pt-1 border-t border-slate-100 space-y-1">
            <button
              type="button"
              role="menuitem"
              onClick={() => handleGo("/organizations")}
              data-testid="workspace-manage-orgs-link"
              className="w-full flex items-center gap-2 px-3 py-2 rounded-xl text-xs font-bold text-[#0F566B] hover:bg-sky-50 transition"
            >
              <Settings2 className="w-3.5 h-3.5 shrink-0" />
              <span>{t("workspaceManageOrgs") || "Manage Organizations"}</span>
            </button>
            <button
              type="button"
              role="menuitem"
              onClick={() => handleGo("/accept-org-invite")}
              data-testid="workspace-my-invites-link"
              className="w-full flex items-center gap-2 px-3 py-2 rounded-xl text-xs font-bold text-slate-700 hover:bg-slate-100 transition"
            >
              <MailCheck className="w-3.5 h-3.5 shrink-0 text-slate-500" />
              <span>{t("orgInvitesTab") || "Invitations"}</span>
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
