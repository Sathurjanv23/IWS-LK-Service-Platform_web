import { useCallback, useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeft,
  Building2,
  CheckCircle2,
  Mail,
  RefreshCw,
  Save,
  Settings,
  Shield,
  Users,
} from "lucide-react";
import InviteMemberModal from "../components/organizations/InviteMemberModal";
import MemberTable from "../components/organizations/MemberTable";
import OrgAuditLogPanel from "../components/organizations/OrgAuditLogPanel";
import OrgInvitationsPanel from "../components/organizations/OrgInvitationsPanel";
import OrganizationSettingsPanel from "../components/organizations/OrganizationSettingsPanel";
import { useAuth } from "../context/useAuth";
import { useLanguage } from "../context/useLanguage";
import {
  archiveOrganization,
  exportOrganizationSummary,
  getOrganizationEntitlements,
  getOrganizationSettings,
  getOrganizationWorkspace,
  leaveOrganization,
  listOrganizationAuditLogs,
  listOrganizationInvitations,
  listOrganizationMembers,
  reactivateOrganization,
  removeOrganizationMember,
  requestOrganizationDeletion,
  resendOrganizationInvitation,
  revokeOrganizationInvitation,
  suspendOrganization,
  transferOrganizationOwnership,
  updateOrganizationMemberRole,
  updateOrganizationProfile,
  updateOrganizationSettings,
} from "../services/api";
import {
  ORG_STATUSES,
  ORG_TYPES,
  TENANT_ROLES,
  evaluateOrganizationLifecycleActions,
} from "../utils/organizationHelpers";

export default function OrganizationWorkspace() {
  const { orgId } = useParams();
  const navigate = useNavigate();
  const { t } = useLanguage();
  const { workspace, selectWorkspace, refreshOrganizations } = useAuth();

  const [loading, setLoading] = useState(true);
  const [orgData, setOrgData] = useState(null);
  const [actorMember, setActorMember] = useState(null);
  const [members, setMembers] = useState([]);
  const [invitations, setInvitations] = useState([]);
  const [settingsData, setSettingsData] = useState(null);
  const [entitlementsData, setEntitlementsData] = useState(null);
  const [exportSummary, setExportSummary] = useState(null);
  const [auditLogs, setAuditLogs] = useState([]);
  const [auditMeta, setAuditMeta] = useState({ page: 1, total_pages: 1, total: 0 });
  const [auditFilters, setAuditFilters] = useState({ eventType: "", actorUserId: "" });
  const [activeTab, setActiveTab] = useState("members");
  const [busyMemberId, setBusyMemberId] = useState("");
  const [busyInviteId, setBusyInviteId] = useState("");
  const [busySettingsAction, setBusySettingsAction] = useState("");
  const [showInviteModal, setShowInviteModal] = useState(false);
  const [savingProfile, setSavingProfile] = useState(false);
  const [feedback, setFeedback] = useState({ type: "", message: "" });

  const [profileForm, setProfileForm] = useState({
    displayName: "",
    legalName: "",
    orgType: "smb",
    contactEmail: "",
    countryCode: "LK",
  });

  const loadWorkspace = useCallback(async () => {
    if (!orgId) return;
    try {
      const [wsRes, memRes, invRes, settingsRes, entRes] = await Promise.all([
        getOrganizationWorkspace(orgId),
        listOrganizationMembers(orgId, { page: 1, page_size: 100 }),
        listOrganizationInvitations(orgId, { page: 1, page_size: 100 }).catch(() => ({ items: [] })),
        getOrganizationSettings(orgId).catch(() => null),
        getOrganizationEntitlements(orgId).catch(() => null),
      ]);
      const org = wsRes?.organization || null;
      setOrgData(org);
      setActorMember(wsRes?.membership || null);
      setMembers(Array.isArray(memRes?.items) ? memRes.items : []);
      setInvitations(Array.isArray(invRes?.items) ? invRes.items : []);
      setSettingsData(settingsRes || wsRes?.settings || null);
      setEntitlementsData(entRes);
      if (org) {
        setProfileForm({
          displayName: org.display_name || "",
          legalName: org.legal_name || "",
          orgType: org.org_type || "smb",
          contactEmail: org.contact_email || "",
          countryCode: org.country_code || "LK",
        });
      }
    } catch (err) {
      setFeedback({
        type: "error",
        message: err?.message || "Unable to load organization workspace.",
      });
    } finally {
      setLoading(false);
    }
  }, [orgId]);

  useEffect(() => {
    let active = true;
    async function init() {
      if (!active) return;
      await loadWorkspace();
    }
    void init();
    return () => {
      active = false;
    };
  }, [loadWorkspace]);

  const loadAuditLogs = useCallback(
    async ({ page = 1, eventType = auditFilters.eventType, actorUserId = auditFilters.actorUserId } = {}) => {
      if (!orgId) return;
      try {
        const res = await listOrganizationAuditLogs(orgId, {
          page,
          page_size: 20,
          event_type: eventType.trim() || undefined,
          actor_user_id: actorUserId.trim() || undefined,
        });
        setAuditLogs(Array.isArray(res?.items) ? res.items : []);
        setAuditMeta(res?.meta || { page, total_pages: 1, total: 0 });
      } catch (err) {
        setFeedback({ type: "error", message: err?.message || "Failed loading audit logs" });
      }
    },
    [orgId, auditFilters.eventType, auditFilters.actorUserId]
  );

  const isOrgActive = orgData?.status === ORG_STATUSES.ACTIVE;
  const actorRole = String(actorMember?.role || "").toLowerCase();
  const canEditOrgProfile =
    isOrgActive && (actorRole === TENANT_ROLES.OWNER || actorRole === TENANT_ROLES.ADMIN);
  const lifecycleActions = evaluateOrganizationLifecycleActions({
    organizationStatus: orgData?.status || ORG_STATUSES.ACTIVE,
    actorMember,
  });

  const handleSaveSettings = async (payload) => {
    setBusySettingsAction("save-settings");
    setFeedback({ type: "", message: "" });
    try {
      const saved = await updateOrganizationSettings(orgId, payload);
      setSettingsData(saved);
      await loadWorkspace();
      setFeedback({ type: "success", message: "Workspace policy settings saved." });
    } catch (err) {
      setFeedback({ type: "error", message: err?.message || "Failed saving workspace settings" });
    } finally {
      setBusySettingsAction("");
    }
  };

  const handleExportSummary = async () => {
    setBusySettingsAction("export");
    setFeedback({ type: "", message: "" });
    try {
      const summary = await exportOrganizationSummary(orgId);
      setExportSummary(summary);
      setFeedback({ type: "success", message: "Tenant metadata export summary generated." });
    } catch (err) {
      setFeedback({ type: "error", message: err?.message || "Failed generating export summary" });
    } finally {
      setBusySettingsAction("");
    }
  };

  const runLifecycleMutation = async (actionKey, fn, successMessage) => {
    setBusySettingsAction(actionKey);
    setFeedback({ type: "", message: "" });
    try {
      await fn();
      await loadWorkspace();
      await refreshOrganizations();
      setFeedback({ type: "success", message: successMessage });
    } catch (err) {
      setFeedback({ type: "error", message: err?.message || "Lifecycle transition failed" });
    } finally {
      setBusySettingsAction("");
    }
  };

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setSavingProfile(true);
    setFeedback({ type: "", message: "" });
    try {
      await updateOrganizationProfile(orgId, {
        display_name: profileForm.displayName.trim(),
        legal_name: profileForm.legalName.trim() || null,
        org_type: profileForm.orgType,
        contact_email: profileForm.contactEmail.trim() || null,
        country_code: (profileForm.countryCode || "LK").trim().toUpperCase(),
      });
      await loadWorkspace();
      await refreshOrganizations();
      setFeedback({ type: "success", message: "Organization profile saved." });
    } catch (err) {
      setFeedback({ type: "error", message: err?.message || "Failed updating profile" });
    } finally {
      setSavingProfile(false);
    }
  };

  const handleRoleChange = async (memberId, nextRole) => {
    setBusyMemberId(memberId);
    setFeedback({ type: "", message: "" });
    try {
      await updateOrganizationMemberRole(orgId, memberId, nextRole);
      await loadWorkspace();
      setFeedback({ type: "success", message: `Updated role to ${nextRole}.` });
    } catch (err) {
      setFeedback({ type: "error", message: err?.message || "Failed updating member role" });
    } finally {
      setBusyMemberId("");
    }
  };

  const handleRemoveMember = async (member) => {
    if (!window.confirm(`Remove member ${member.user_id} from ${orgData?.display_name}?`)) {
      return;
    }
    setBusyMemberId(member.member_id);
    setFeedback({ type: "", message: "" });
    try {
      await removeOrganizationMember(orgId, member.member_id);
      await loadWorkspace();
      setFeedback({ type: "success", message: `Removed member ${member.user_id}.` });
    } catch (err) {
      setFeedback({ type: "error", message: err?.message || "Failed removing member" });
    } finally {
      setBusyMemberId("");
    }
  };

  const handleTransferOwnership = async (targetMember) => {
    if (
      !window.confirm(
        `Transfer primary ownership of ${orgData?.display_name} to ${targetMember.user_id}? Your role will become admin.`
      )
    ) {
      return;
    }
    setBusyMemberId(targetMember.member_id);
    setFeedback({ type: "", message: "" });
    try {
      await transferOrganizationOwnership(orgId, { target_member_id: targetMember.member_id });
      await loadWorkspace();
      await refreshOrganizations();
      setFeedback({
        type: "success",
        message: `Ownership transferred to ${targetMember.user_id}.`,
      });
    } catch (err) {
      setFeedback({ type: "error", message: err?.message || "Ownership transfer failed" });
    } finally {
      setBusyMemberId("");
    }
  };

  const handleLeave = async () => {
    if (!window.confirm(`Leave ${orgData?.display_name}?`)) return;
    setBusyMemberId("self-leave");
    setFeedback({ type: "", message: "" });
    try {
      await leaveOrganization(orgId);
      await selectWorkspace(null);
      await refreshOrganizations();
      navigate("/organizations", { replace: true });
    } catch (err) {
      setFeedback({ type: "error", message: err?.message || "Cannot leave organization" });
    } finally {
      setBusyMemberId("");
    }
  };

  const handleResendInvite = async (inv) => {
    setBusyInviteId(inv.invite_id);
    setFeedback({ type: "", message: "" });
    try {
      await resendOrganizationInvitation(orgId, inv.invite_id);
      await loadWorkspace();
      setFeedback({ type: "success", message: `Invitation resent to ${inv.invited_email}.` });
    } catch (err) {
      setFeedback({ type: "error", message: err?.message || "Failed to resend invitation" });
    } finally {
      setBusyInviteId("");
    }
  };

  const handleRevokeInvite = async (inv) => {
    if (!window.confirm(`Revoke invitation for ${inv.invited_email}?`)) return;
    setBusyInviteId(inv.invite_id);
    setFeedback({ type: "", message: "" });
    try {
      await revokeOrganizationInvitation(orgId, inv.invite_id);
      await loadWorkspace();
      setFeedback({ type: "success", message: `Revoked invitation for ${inv.invited_email}.` });
    } catch (err) {
      setFeedback({ type: "error", message: err?.message || "Failed to revoke invitation" });
    } finally {
      setBusyInviteId("");
    }
  };

  if (loading) {
    return (
      <div className="flex h-[calc(100vh-72px)] items-center justify-center bg-slate-50">
        <div className="w-10 h-10 border-4 border-[#0F566B] border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  return (
    <div className="min-h-[calc(100vh-72px)] bg-slate-50 p-4 sm:p-6 lg:p-8">
      <div className="mx-auto max-w-6xl space-y-6">
        <div className="bg-white rounded-3xl border border-slate-200 p-6 shadow-sm flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div className="space-y-1">
            <button
              type="button"
              onClick={() => navigate("/organizations")}
              className="inline-flex items-center gap-1.5 text-xs font-bold text-[#0F566B] hover:underline"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              <span>{t("orgDirectoryTitle") || "My Organizations"}</span>
            </button>
            <div className="flex flex-wrap items-center gap-2.5">
              <Building2 className="w-6 h-6 text-[#0F566B]" />
              <h1 className="text-2xl font-extrabold text-slate-900">
                {orgData?.display_name || orgId}
              </h1>
              {orgData?.status && (
                <span className="px-2.5 py-1 rounded-full bg-slate-100 text-slate-700 text-[10px] font-extrabold uppercase">
                  {orgData.status}
                </span>
              )}
              {actorRole && (
                <span className="px-2.5 py-1 rounded-full bg-blue-50 text-[#0F566B] text-[10px] font-extrabold uppercase">
                  Role: {actorRole}
                </span>
              )}
            </div>
            <p className="text-xs text-slate-500">
              /{orgData?.slug} • {orgData?.legal_name}
            </p>
          </div>

          <div className="flex items-center gap-2">
            {workspace?.activeOrganizationId !== orgId && isOrgActive && (
              <button
                type="button"
                onClick={() => selectWorkspace(orgId)}
                className="px-4 py-2 rounded-xl bg-[#0F566B] hover:bg-[#167D95] text-white text-xs font-bold transition"
              >
                Use Active Workspace
              </button>
            )}
            <button
              type="button"
              onClick={loadWorkspace}
              aria-label="Refresh workspace"
              className="p-2.5 rounded-xl border border-slate-200 hover:bg-slate-100 text-slate-600 transition"
            >
              <RefreshCw className="w-4 h-4" />
            </button>
          </div>
        </div>

        {orgData?.status === ORG_STATUSES.SUSPENDED && (
          <div
            role="alert"
            className="flex items-center gap-3 p-4 rounded-2xl bg-amber-50 border border-amber-200 text-amber-900 text-xs font-bold"
          >
            <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0" />
            <span>{t("orgSuspendedBanner")}</span>
          </div>
        )}

        {feedback.message && (
          <div
            role={feedback.type === "error" ? "alert" : "status"}
            className={`flex items-center gap-2 p-4 rounded-2xl border text-xs font-bold ${
              feedback.type === "error"
                ? "bg-rose-50 border-rose-200 text-rose-800"
                : "bg-emerald-50 border-emerald-200 text-emerald-800"
            }`}
          >
            {feedback.type === "error" ? (
              <AlertTriangle className="w-4 h-4 shrink-0" />
            ) : (
              <CheckCircle2 className="w-4 h-4 shrink-0" />
            )}
            <span>{feedback.message}</span>
          </div>
        )}

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => setActiveTab("members")}
            className={`inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-extrabold transition ${
              activeTab === "members"
                ? "bg-[#0F566B] text-white"
                : "bg-white border border-slate-200 text-slate-700 hover:bg-slate-100"
            }`}
          >
            <Users className="w-4 h-4" />
            <span>{t("orgMembersTab") || "Members"}</span>
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("invitations")}
            data-testid="org-tab-invitations"
            className={`inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-extrabold transition ${
              activeTab === "invitations"
                ? "bg-[#0F566B] text-white"
                : "bg-white border border-slate-200 text-slate-700 hover:bg-slate-100"
            }`}
          >
            <Mail className="w-4 h-4" />
            <span>{t("orgInvitesTab") || "Invitations"}</span>
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("profile")}
            className={`inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-extrabold transition ${
              activeTab === "profile"
                ? "bg-[#0F566B] text-white"
                : "bg-white border border-slate-200 text-slate-700 hover:bg-slate-100"
            }`}
          >
            <Building2 className="w-4 h-4" />
            <span>Organization Profile</span>
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("settings")}
            data-testid="org-tab-settings"
            className={`inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-extrabold transition ${
              activeTab === "settings"
                ? "bg-[#0F566B] text-white"
                : "bg-white border border-slate-200 text-slate-700 hover:bg-slate-100"
            }`}
          >
            <Settings className="w-4 h-4" />
            <span>{t("orgSettingsTab") || "Settings & Entitlements"}</span>
          </button>
          {lifecycleActions.canViewAudit && (
            <button
              type="button"
              onClick={() => {
                setActiveTab("audit");
                void loadAuditLogs({ page: 1 });
              }}
              data-testid="org-tab-audit"
              className={`inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-extrabold transition ${
                activeTab === "audit"
                  ? "bg-[#0F566B] text-white"
                  : "bg-white border border-slate-200 text-slate-700 hover:bg-slate-100"
              }`}
            >
              <Shield className="w-4 h-4" />
              <span>Audit Logs</span>
            </button>
          )}
        </div>

        {activeTab === "members" && (
          <MemberTable
            members={members}
            actorMember={actorMember}
            organizationStatus={orgData?.status || "active"}
            busyMemberId={busyMemberId}
            onRoleChange={handleRoleChange}
            onRemoveMember={handleRemoveMember}
            onTransferOwnership={handleTransferOwnership}
            onLeaveOrganization={handleLeave}
          />
        )}

        {activeTab === "invitations" && (
          <OrgInvitationsPanel
            invitations={invitations}
            actorMember={actorMember}
            organizationStatus={orgData?.status || "active"}
            busyInviteId={busyInviteId}
            onOpenInviteModal={() => setShowInviteModal(true)}
            onResendInvite={handleResendInvite}
            onRevokeInvite={handleRevokeInvite}
          />
        )}

        {showInviteModal && (
          <InviteMemberModal
            organizationId={orgId}
            onClose={() => setShowInviteModal(false)}
            onInvited={async () => {
              await loadWorkspace();
              setFeedback({ type: "success", message: "Organization invitation issued." });
            }}
          />
        )}

        {activeTab === "settings" && (
          <OrganizationSettingsPanel
            key={`${orgId}-${settingsData?.version || 0}-${orgData?.status || "active"}`}
            organization={orgData}
            actorMember={actorMember}
            settingsData={settingsData}
            entitlementsData={entitlementsData}
            exportSummary={exportSummary}
            busyAction={busySettingsAction}
            onSaveSettings={handleSaveSettings}
            onExportSummary={handleExportSummary}
            onSuspendOrg={(reason) =>
              runLifecycleMutation(
                "suspend",
                () => suspendOrganization(orgId, reason),
                "Organization suspended."
              )
            }
            onReactivateOrg={() =>
              runLifecycleMutation(
                "reactivate",
                () => reactivateOrganization(orgId),
                "Organization reactivated."
              )
            }
            onArchiveOrg={() =>
              runLifecycleMutation(
                "archive",
                () => archiveOrganization(orgId),
                "Organization archived."
              )
            }
            onRequestDeletion={(days) =>
              runLifecycleMutation(
                "delete",
                () => requestOrganizationDeletion(orgId, days),
                "Organization scheduled for deletion."
              )
            }
          />
        )}

        {activeTab === "audit" && lifecycleActions.canViewAudit && (
          <OrgAuditLogPanel
            logs={auditLogs}
            meta={auditMeta}
            eventFilter={auditFilters.eventType}
            actorFilter={auditFilters.actorUserId}
            onFilterChange={(nextFilters) => {
              setAuditFilters(nextFilters);
              void loadAuditLogs({
                page: 1,
                eventType: nextFilters.eventType,
                actorUserId: nextFilters.actorUserId,
              });
            }}
            onPageChange={(nextPage) => void loadAuditLogs({ page: nextPage })}
            onRefresh={() => void loadAuditLogs({ page: auditMeta.page || 1 })}
          />
        )}

        {activeTab === "profile" && (
          <form
            onSubmit={handleSaveProfile}
            className="bg-white rounded-3xl border border-slate-200 p-6 shadow-sm space-y-4 max-w-2xl"
          >
            <h2 className="text-base font-extrabold text-slate-900">Organization Profile Details</h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1" htmlFor="ws-display-name">
                  {t("orgDisplayNameLabel") || "Organization Name"}
                </label>
                <input
                  id="ws-display-name"
                  type="text"
                  disabled={!canEditOrgProfile}
                  value={profileForm.displayName}
                  onChange={(e) => setProfileForm((p) => ({ ...p, displayName: e.target.value }))}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs disabled:bg-slate-50"
                />
              </div>
              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1" htmlFor="ws-legal-name">
                  {t("orgLegalNameLabel") || "Legal Entity Name"}
                </label>
                <input
                  id="ws-legal-name"
                  type="text"
                  disabled={!canEditOrgProfile}
                  value={profileForm.legalName}
                  onChange={(e) => setProfileForm((p) => ({ ...p, legalName: e.target.value }))}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs disabled:bg-slate-50"
                />
              </div>
              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1" htmlFor="ws-org-type">
                  {t("orgTypeLabel") || "Organization Type"}
                </label>
                <select
                  id="ws-org-type"
                  disabled={!canEditOrgProfile}
                  value={profileForm.orgType}
                  onChange={(e) => setProfileForm((p) => ({ ...p, orgType: e.target.value }))}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs bg-white disabled:bg-slate-50"
                >
                  {ORG_TYPES.map((typeOption) => (
                    <option key={typeOption} value={typeOption}>
                      {typeOption}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1" htmlFor="ws-contact-email">
                  Contact Email
                </label>
                <input
                  id="ws-contact-email"
                  type="email"
                  disabled={!canEditOrgProfile}
                  value={profileForm.contactEmail}
                  onChange={(e) => setProfileForm((p) => ({ ...p, contactEmail: e.target.value }))}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs disabled:bg-slate-50"
                />
              </div>
            </div>

            {canEditOrgProfile && (
              <button
                type="submit"
                disabled={savingProfile}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#0F566B] hover:bg-[#167D95] text-white text-xs font-extrabold transition disabled:opacity-60"
              >
                <Save className="w-3.5 h-3.5" />
                <span>{savingProfile ? "Saving..." : "Save Profile"}</span>
              </button>
            )}
          </form>
        )}
      </div>
    </div>
  );
}
