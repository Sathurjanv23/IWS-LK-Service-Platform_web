import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  AlertTriangle,
  ArrowRight,
  Building2,
  CheckCircle2,
  Mail,
  Plus,
  Search,
  UserCheck,
} from "lucide-react";
import { useAuth } from "../context/useAuth";
import { useLanguage } from "../context/useLanguage";
import { createOrganization, listMyOrganizationInvitations } from "../services/api";
import {
  ORG_STATUSES,
  ORG_TYPES,
  buildCreateOrganizationPayload,
  filterOrganizationsForDirectory,
} from "../utils/organizationHelpers";

export default function Organizations() {
  const navigate = useNavigate();
  const { t } = useLanguage();
  const { workspace, selectWorkspace, refreshOrganizations } = useAuth();

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [pendingInvitesCount, setPendingInvitesCount] = useState(0);
  const [creating, setCreating] = useState(false);
  const [switchingOrgId, setSwitchingOrgId] = useState("");
  const [feedback, setFeedback] = useState({ type: "", message: "" });

  const [form, setForm] = useState({
    displayName: "",
    legalName: "",
    slug: "",
    orgType: "smb",
    contactEmail: "",
    countryCode: "LK",
    defaultLocale: "en",
  });

  const loadDirectoryState = useCallback(async () => {
    await refreshOrganizations();
    try {
      const invRes = await listMyOrganizationInvitations({ page: 1, page_size: 10 });
      setPendingInvitesCount(Number(invRes?.meta?.total || 0));
    } catch {
      setPendingInvitesCount(0);
    }
  }, [refreshOrganizations]);

  useEffect(() => {
    let active = true;
    async function init() {
      if (!active) return;
      await loadDirectoryState();
    }
    void init();
    return () => {
      active = false;
    };
  }, [loadDirectoryState]);

  const organizations = useMemo(
    () => (Array.isArray(workspace?.organizations) ? workspace.organizations : []),
    [workspace]
  );

  const filteredOrgs = useMemo(
    () => filterOrganizationsForDirectory(organizations, { search, status: statusFilter }),
    [organizations, search, statusFilter]
  );

  const activeOrg = workspace?.mode === "organization" ? workspace.organization : null;

  const handleCreate = async (e) => {
    e.preventDefault();
    setFeedback({ type: "", message: "" });
    let payload;
    try {
      payload = buildCreateOrganizationPayload(form);
    } catch (err) {
      setFeedback({ type: "error", message: err.message });
      return;
    }

    setCreating(true);
    try {
      const created = await createOrganization(payload);
      const createdId = created?.organization?.organization_id;
      await refreshOrganizations();
      if (createdId) {
        await selectWorkspace(createdId);
      }
      setForm({
        displayName: "",
        legalName: "",
        slug: "",
        orgType: "smb",
        contactEmail: "",
        countryCode: "LK",
        defaultLocale: "en",
      });
      setFeedback({
        type: "success",
        message: `${created?.organization?.display_name || payload.display_name} created.`,
      });
    } catch (err) {
      setFeedback({ type: "error", message: err?.message || "Failed to create organization" });
    } finally {
      setCreating(false);
    }
  };

  const handleSwitch = async (orgId) => {
    setSwitchingOrgId(orgId || "personal");
    setFeedback({ type: "", message: "" });
    try {
      await selectWorkspace(orgId);
      setFeedback({
        type: "success",
        message: orgId
          ? "Switched active organization workspace."
          : t("workspaceSwitchToPersonal") || "Switched to Personal Mode.",
      });
    } catch (err) {
      setFeedback({ type: "error", message: err?.message || "Unable to switch workspace" });
    } finally {
      setSwitchingOrgId("");
    }
  };

  return (
    <div className="min-h-[calc(100vh-72px)] bg-slate-50 p-4 sm:p-6 lg:p-8">
      <div className="mx-auto max-w-6xl space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 bg-white rounded-3xl border border-slate-200 p-6 shadow-sm">
          <div>
            <div className="flex items-center gap-2 text-xs font-extrabold text-[#167D95] uppercase tracking-wider">
              <Building2 className="w-4 h-4" />
              <span>{t("navOrganizations") || "Organizations"}</span>
            </div>
            <h1 className="text-2xl font-extrabold text-slate-900 mt-1">
              {t("orgDirectoryTitle") || "My Organizations"}
            </h1>
            <p className="text-xs text-slate-500 mt-1">
              {activeOrg
                ? `${t("workspaceSwitcherLabel") || "Active Workspace"}: ${activeOrg.display_name}`
                : t("workspacePersonalLabel") || "Personal Workspace"}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {activeOrg && (
              <button
                type="button"
                onClick={() => handleSwitch(null)}
                disabled={switchingOrgId === "personal"}
                className="px-4 py-2 rounded-xl border border-slate-200 text-xs font-bold text-slate-700 hover:bg-slate-100 transition"
              >
                {t("workspaceSwitchToPersonal") || "Switch to Personal Mode"}
              </button>
            )}
            <button
              type="button"
              onClick={() => navigate("/accept-org-invite")}
              data-testid="open-my-invites-btn"
              className="flex items-center gap-2 px-4 py-2 rounded-xl bg-sky-50 border border-sky-200 text-xs font-bold text-[#0F566B] hover:bg-sky-100 transition"
            >
              <Mail className="w-4 h-4" />
              <span>{t("orgInvitesTab") || "Invitations"}</span>
              {pendingInvitesCount > 0 && (
                <span className="px-2 py-0.5 rounded-full bg-[#0F566B] text-white text-[10px] font-extrabold">
                  {pendingInvitesCount}
                </span>
              )}
            </button>
          </div>
        </div>

        {activeOrg?.status === ORG_STATUSES.SUSPENDED && (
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

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 space-y-4">
            <div className="flex flex-col sm:flex-row gap-3 bg-white p-4 rounded-2xl border border-slate-200">
              <div className="relative flex-1">
                <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="search"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Filter organizations by name or slug..."
                  aria-label="Filter organizations"
                  className="w-full pl-9 pr-3 py-2 rounded-xl border border-slate-200 text-xs focus:outline-none focus:ring-2 focus:ring-[#167D95]"
                />
              </div>
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                aria-label="Filter by status"
                className="px-3 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 bg-white"
              >
                <option value="">All Statuses</option>
                <option value="active">Active</option>
                <option value="suspended">Suspended</option>
                <option value="deletion_pending">Deletion Pending</option>
                <option value="archived">Archived</option>
              </select>
            </div>

            {filteredOrgs.length === 0 ? (
              <div className="bg-white rounded-3xl border border-slate-200 p-10 text-center space-y-2">
                <Building2 className="w-8 h-8 text-slate-300 mx-auto" />
                <p className="text-sm font-bold text-slate-700">No matching organizations found</p>
                <p className="text-xs text-slate-400">
                  Create a new tenant workspace or accept a pending invitation.
                </p>
              </div>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                {filteredOrgs.map((entry) => {
                  const org = entry.organization;
                  const role = entry.membership?.role || "member";
                  const isActive = activeOrg?.organization_id === org.organization_id;
                  const isArchived = org.status === ORG_STATUSES.ARCHIVED;

                  return (
                    <div
                      key={org.organization_id}
                      data-testid={`org-card-${org.slug || org.organization_id}`}
                      className={`bg-white rounded-3xl border p-5 shadow-sm flex flex-col justify-between gap-4 transition ${
                        isActive ? "border-[#0F566B] ring-2 ring-[#0F566B]/15" : "border-slate-200"
                      }`}
                    >
                      <div className="space-y-2">
                        <div className="flex items-start justify-between gap-2">
                          <div className="min-w-0">
                            <h2 className="text-base font-extrabold text-slate-900 truncate">
                              {org.display_name}
                            </h2>
                            <p className="text-[11px] font-semibold text-slate-400 truncate">
                              /{org.slug} • {org.org_type}
                            </p>
                          </div>
                          <span
                            className={`px-2.5 py-1 rounded-full text-[10px] font-extrabold uppercase shrink-0 ${
                              org.status === ORG_STATUSES.ACTIVE
                                ? "bg-emerald-50 text-emerald-700"
                                : org.status === ORG_STATUSES.SUSPENDED
                                ? "bg-amber-50 text-amber-700"
                                : "bg-slate-100 text-slate-600"
                            }`}
                          >
                            {org.status}
                          </span>
                        </div>

                        <p className="text-xs text-slate-500 truncate">{org.legal_name}</p>

                        <div className="flex items-center gap-2 pt-1">
                          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-blue-50 text-[#0F566B] text-[10px] font-extrabold uppercase">
                            <UserCheck className="w-3 h-3" />
                            {role}
                          </span>
                          {isActive && (
                            <span className="px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 text-[10px] font-extrabold">
                              Active
                            </span>
                          )}
                        </div>
                      </div>

                      <div className="flex items-center gap-2 pt-3 border-t border-slate-100">
                        <button
                          type="button"
                          disabled={isArchived || isActive || switchingOrgId === org.organization_id}
                          onClick={() => handleSwitch(org.organization_id)}
                          className={`flex-1 px-3 py-2 rounded-xl text-xs font-bold transition ${
                            isActive
                              ? "bg-slate-100 text-slate-400 cursor-default"
                              : isArchived
                              ? "bg-slate-100 text-slate-400 cursor-not-allowed"
                              : "bg-[#0F566B] text-white hover:bg-[#167D95]"
                          }`}
                        >
                          {isActive ? "Selected" : "Switch Workspace"}
                        </button>
                        <button
                          type="button"
                          onClick={() => navigate(`/organizations/${encodeURIComponent(org.organization_id)}`)}
                          data-testid={`open-org-workspace-${org.slug || org.organization_id}`}
                          className="inline-flex items-center gap-1 px-3 py-2 rounded-xl border border-slate-200 text-xs font-bold text-slate-700 hover:bg-slate-100 transition"
                        >
                          <span>Manage</span>
                          <ArrowRight className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          <form
            onSubmit={handleCreate}
            data-testid="create-organization-form"
            className="bg-white rounded-3xl border border-slate-200 p-6 shadow-sm space-y-4 h-fit"
          >
            <div className="flex items-center gap-2">
              <div className="w-8 h-8 rounded-xl bg-sky-50 text-[#0F566B] flex items-center justify-center">
                <Plus className="w-4 h-4" />
              </div>
              <h2 className="text-base font-extrabold text-slate-900">
                {t("orgCreateTitle") || "Create Organization Workspace"}
              </h2>
            </div>

            <div className="space-y-3">
              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1" htmlFor="org-display-name">
                  {t("orgDisplayNameLabel") || "Organization Name"}
                </label>
                <input
                  id="org-display-name"
                  type="text"
                  required
                  value={form.displayName}
                  onChange={(e) => setForm((f) => ({ ...f, displayName: e.target.value }))}
                  placeholder="e.g. Colombo Property Group"
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs focus:outline-none focus:ring-2 focus:ring-[#167D95]"
                />
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1" htmlFor="org-legal-name">
                  {t("orgLegalNameLabel") || "Legal Entity Name"}
                </label>
                <input
                  id="org-legal-name"
                  type="text"
                  value={form.legalName}
                  onChange={(e) => setForm((f) => ({ ...f, legalName: e.target.value }))}
                  placeholder="Optional legal registration name"
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs focus:outline-none focus:ring-2 focus:ring-[#167D95]"
                />
              </div>

              <div className="grid grid-cols-2 gap-2.5">
                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1" htmlFor="org-slug">
                    {t("orgSlugLabel") || "URL Slug"}
                  </label>
                  <input
                    id="org-slug"
                    type="text"
                    value={form.slug}
                    onChange={(e) => setForm((f) => ({ ...f, slug: e.target.value }))}
                    placeholder="auto-generated"
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs focus:outline-none focus:ring-2 focus:ring-[#167D95]"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1" htmlFor="org-type">
                    {t("orgTypeLabel") || "Organization Type"}
                  </label>
                  <select
                    id="org-type"
                    value={form.orgType}
                    onChange={(e) => setForm((f) => ({ ...f, orgType: e.target.value }))}
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs bg-white font-semibold"
                  >
                    {ORG_TYPES.map((typeOption) => (
                      <option key={typeOption} value={typeOption}>
                        {typeOption}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1" htmlFor="org-contact-email">
                  Contact Email
                </label>
                <input
                  id="org-contact-email"
                  type="email"
                  value={form.contactEmail}
                  onChange={(e) => setForm((f) => ({ ...f, contactEmail: e.target.value }))}
                  placeholder="ops@company.lk"
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs focus:outline-none focus:ring-2 focus:ring-[#167D95]"
                />
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1" htmlFor="org-locale">
                  Default Language
                </label>
                <select
                  id="org-locale"
                  value={form.defaultLocale}
                  onChange={(e) => setForm((f) => ({ ...f, defaultLocale: e.target.value }))}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs bg-white font-semibold"
                >
                  <option value="en">English (en)</option>
                  <option value="ta">தமிழ் (ta)</option>
                  <option value="si">සිංහල (si)</option>
                </select>
              </div>
            </div>

            <button
              type="submit"
              disabled={creating}
              data-testid="create-organization-submit"
              className="w-full py-2.5 rounded-xl bg-[#0F566B] hover:bg-[#167D95] text-white text-xs font-extrabold transition disabled:opacity-60"
            >
              {creating ? "Creating..." : t("orgCreateAction") || "Create Organization"}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
