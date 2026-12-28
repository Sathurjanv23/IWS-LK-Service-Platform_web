import { useState } from "react";
import {
  AlertTriangle,
  Archive,
  Download,
  Gauge,
  PauseCircle,
  PlayCircle,
  Save,
  Settings,
  Trash2,
} from "lucide-react";
import {
  TASK_VISIBILITY_OPTIONS,
  WORKSPACE_LOCALE_OPTIONS,
  buildOrganizationSettingsPayload,
  computeSeatUtilization,
  evaluateOrganizationLifecycleActions,
} from "../../utils/organizationHelpers";

export default function OrganizationSettingsPanel({
  organization = null,
  actorMember = null,
  settingsData = null,
  entitlementsData = null,
  exportSummary = null,
  busyAction = "",
  onSaveSettings,
  onExportSummary,
  onSuspendOrg,
  onReactivateOrg,
  onArchiveOrg,
  onRequestDeletion,
}) {
  const [formState, setFormState] = useState(() => ({
    default_task_visibility: settingsData?.default_task_visibility || "marketplace_public",
    allow_external_worker_applications:
      settingsData?.allow_external_worker_applications ?? true,
    require_member_invite_approval: settingsData?.require_member_invite_approval ?? true,
    default_locale: settingsData?.default_locale || "en",
    audit_retention_days: settingsData?.audit_retention_days || 90,
    data_export_enabled: settingsData?.data_export_enabled ?? true,
  }));
  const [formError, setFormError] = useState("");
  const [suspendReason, setSuspendReason] = useState("");
  const [deletionDays, setDeletionDays] = useState("30");
  const [confirmArchive, setConfirmArchive] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);

  const actions = evaluateOrganizationLifecycleActions({
    organizationStatus: organization?.status || "active",
    actorMember,
  });
  const seatSummary = computeSeatUtilization(entitlementsData?.seats);
  const entitlement = entitlementsData?.entitlement || {};
  const usage = entitlementsData?.usage || {};

  const handleSettingsSubmit = async (e) => {
    e.preventDefault();
    setFormError("");
    try {
      const payload = buildOrganizationSettingsPayload(formState);
      await onSaveSettings(payload);
    } catch (err) {
      setFormError(err?.message || "Invalid workspace settings");
    }
  };

  const handleSuspendSubmit = async (e) => {
    e.preventDefault();
    setFormError("");
    const trimmed = suspendReason.trim();
    if (trimmed.length < 5) {
      setFormError("Suspension reason must be at least 5 characters.");
      return;
    }
    await onSuspendOrg(trimmed);
    setSuspendReason("");
  };

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <form
          onSubmit={handleSettingsSubmit}
          className="lg:col-span-7 bg-white rounded-3xl border border-slate-200 p-6 shadow-sm space-y-4"
        >
          <div className="flex items-center gap-2">
            <Settings className="w-5 h-5 text-[#0F566B]" />
            <h2 className="text-base font-extrabold text-slate-900">
              Workspace Policy Settings
            </h2>
          </div>

          {formError && (
            <div
              role="alert"
              className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs font-bold"
            >
              {formError}
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label
                htmlFor="settings-visibility"
                className="block text-xs font-bold text-slate-700 mb-1"
              >
                Default Task Visibility
              </label>
              <select
                id="settings-visibility"
                disabled={!actions.canEditSettings}
                value={formState.default_task_visibility}
                onChange={(e) =>
                  setFormState((prev) => ({
                    ...prev,
                    default_task_visibility: e.target.value,
                  }))
                }
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs bg-white disabled:bg-slate-50"
              >
                {TASK_VISIBILITY_OPTIONS.map((opt) => (
                  <option key={opt} value={opt}>
                    {opt === "organization_only"
                      ? "Organization Private Only"
                      : "Public Marketplace (Default)"}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label
                htmlFor="settings-locale"
                className="block text-xs font-bold text-slate-700 mb-1"
              >
                Default Workspace Locale
              </label>
              <select
                id="settings-locale"
                disabled={!actions.canEditSettings}
                value={formState.default_locale}
                onChange={(e) =>
                  setFormState((prev) => ({ ...prev, default_locale: e.target.value }))
                }
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs bg-white disabled:bg-slate-50"
              >
                {WORKSPACE_LOCALE_OPTIONS.map((loc) => (
                  <option key={loc} value={loc}>
                    {loc.toUpperCase()}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label
                htmlFor="settings-retention"
                className="block text-xs font-bold text-slate-700 mb-1"
              >
                Audit Log Retention (Days: 30–3650)
              </label>
              <input
                id="settings-retention"
                type="number"
                min={30}
                max={3650}
                disabled={!actions.canEditSettings}
                value={formState.audit_retention_days}
                onChange={(e) =>
                  setFormState((prev) => ({
                    ...prev,
                    audit_retention_days: e.target.value,
                  }))
                }
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs disabled:bg-slate-50"
              />
            </div>
          </div>

          <div className="space-y-2.5 pt-2">
            <label className="flex items-center gap-2.5 text-xs font-semibold text-slate-700">
              <input
                type="checkbox"
                disabled={!actions.canEditSettings}
                checked={Boolean(formState.allow_external_worker_applications)}
                onChange={(e) =>
                  setFormState((prev) => ({
                    ...prev,
                    allow_external_worker_applications: e.target.checked,
                  }))
                }
                className="rounded border-slate-300 text-[#0F566B]"
              />
              <span>Allow external verified workers to apply on public tenant tasks</span>
            </label>

            <label className="flex items-center gap-2.5 text-xs font-semibold text-slate-700">
              <input
                type="checkbox"
                disabled={!actions.canEditSettings}
                checked={Boolean(formState.require_member_invite_approval)}
                onChange={(e) =>
                  setFormState((prev) => ({
                    ...prev,
                    require_member_invite_approval: e.target.checked,
                  }))
                }
                className="rounded border-slate-300 text-[#0F566B]"
              />
              <span>Require owner/admin invitation approval to onboard new members</span>
            </label>

            <label className="flex items-center gap-2.5 text-xs font-semibold text-slate-700">
              <input
                type="checkbox"
                disabled={!actions.canEditSettings}
                checked={Boolean(formState.data_export_enabled)}
                onChange={(e) =>
                  setFormState((prev) => ({
                    ...prev,
                    data_export_enabled: e.target.checked,
                  }))
                }
                className="rounded border-slate-300 text-[#0F566B]"
              />
              <span>Enable non-billing organization metadata export summaries</span>
            </label>
          </div>

          {actions.canEditSettings && (
            <button
              type="submit"
              disabled={busyAction === "save-settings"}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#0F566B] hover:bg-[#167D95] text-white text-xs font-extrabold transition disabled:opacity-60"
            >
              <Save className="w-3.5 h-3.5" />
              <span>{busyAction === "save-settings" ? "Saving..." : "Save Settings"}</span>
            </button>
          )}
        </form>

        <div className="lg:col-span-5 bg-white rounded-3xl border border-slate-200 p-6 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Gauge className="w-5 h-5 text-[#0F566B]" />
              <h2 className="text-base font-extrabold text-slate-900">
                Entitlements & Seat Usage
              </h2>
            </div>
            <span className="px-2.5 py-1 rounded-full bg-slate-100 text-slate-700 text-[10px] font-extrabold uppercase">
              {String(entitlement.plan_tier || "free_foundation").replaceAll("_", " ")}
            </span>
          </div>

          <p className="text-[11px] text-slate-500">
            Read-only capacity telemetry (no live billing side-effects enabled).
          </p>

          <div className="space-y-1.5">
            <div className="flex justify-between text-xs font-bold text-slate-700">
              <span>Occupied Seats ({seatSummary.occupiedSeats} / {seatSummary.maxSeats})</span>
              <span>{seatSummary.availableSeats} available</span>
            </div>
            <div className="h-2.5 w-full rounded-full bg-slate-100 overflow-hidden">
              <div
                className="h-full rounded-full bg-[#0F566B] transition-all"
                style={{ width: `${seatSummary.percentage}%` }}
              />
            </div>
            <p className="text-[11px] text-slate-500">
              Active Members: {seatSummary.activeMembers} • Pending Invites: {seatSummary.pendingInvites}
            </p>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-100">
              <span className="text-slate-500 block">Active Tenant Tasks</span>
              <strong className="text-slate-900 text-sm">
                {usage.active_tasks_count ?? 0} / {entitlement.max_active_tasks ?? 100}
              </strong>
            </div>
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-100">
              <span className="text-slate-500 block">Tenant Files Stored</span>
              <strong className="text-slate-900 text-sm">
                {usage.storage_files_count ?? 0}
              </strong>
            </div>
          </div>

          {actions.canExportSummary && (
            <div className="pt-2 border-t border-slate-100 space-y-3">
              <button
                type="button"
                disabled={busyAction === "export"}
                onClick={onExportSummary}
                className="w-full inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-xl border border-slate-200 hover:bg-slate-50 text-slate-700 text-xs font-extrabold transition disabled:opacity-60"
              >
                <Download className="w-3.5 h-3.5" />
                <span>
                  {busyAction === "export"
                    ? "Generating Summary..."
                    : "Export Tenant Metadata Summary"}
                </span>
              </button>

              {exportSummary && (
                <pre className="p-3 rounded-xl bg-slate-900 text-emerald-200 text-[10px] overflow-x-auto max-h-48">
                  {JSON.stringify(exportSummary, null, 2)}
                </pre>
              )}
            </div>
          )}
        </div>
      </div>

      {(actions.canSuspend ||
        actions.canReactivate ||
        actions.canArchive ||
        actions.canRequestDeletion) && (
        <div className="bg-white rounded-3xl border border-rose-200 p-6 shadow-sm space-y-4">
          <div className="flex items-center gap-2 text-rose-800">
            <AlertTriangle className="w-5 h-5 shrink-0" />
            <h2 className="text-base font-extrabold">
              Owner Workspace Lifecycle Controls
            </h2>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {actions.canSuspend && (
              <form onSubmit={handleSuspendSubmit} className="p-4 rounded-2xl bg-amber-50/70 border border-amber-200 space-y-2.5">
                <p className="text-xs font-extrabold text-amber-900">
                  Suspend Workspace Access
                </p>
                <input
                  type="text"
                  value={suspendReason}
                  onChange={(e) => setSuspendReason(e.target.value)}
                  placeholder="Audit reason (min 5 chars)"
                  className="w-full px-3 py-2 rounded-xl border border-amber-200 bg-white text-xs"
                />
                <button
                  type="submit"
                  disabled={busyAction === "suspend"}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-amber-700 hover:bg-amber-800 text-white text-xs font-bold transition disabled:opacity-60"
                >
                  <PauseCircle className="w-3.5 h-3.5" />
                  <span>{busyAction === "suspend" ? "Suspending..." : "Suspend Organization"}</span>
                </button>
              </form>
            )}

            {actions.canReactivate && (
              <div className="p-4 rounded-2xl bg-emerald-50 border border-emerald-200 space-y-2.5 flex flex-col justify-between">
                <div>
                  <p className="text-xs font-extrabold text-emerald-900">
                    Reactivate Workspace
                  </p>
                  <p className="text-[11px] text-emerald-700">
                    Restore active tenant operations and member workspace switching.
                  </p>
                </div>
                <button
                  type="button"
                  disabled={busyAction === "reactivate"}
                  onClick={onReactivateOrg}
                  className="inline-flex items-center gap-1.5 self-start px-3.5 py-2 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white text-xs font-bold transition disabled:opacity-60"
                >
                  <PlayCircle className="w-3.5 h-3.5" />
                  <span>{busyAction === "reactivate" ? "Reactivating..." : "Reactivate Organization"}</span>
                </button>
              </div>
            )}

            {actions.canArchive && (
              <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200 space-y-2.5">
                <p className="text-xs font-extrabold text-slate-900">
                  Archive Organization
                </p>
                <p className="text-[11px] text-slate-500">
                  Blocked if active tasks remain open. Archived workspaces are read-only at admin oversight.
                </p>
                {!confirmArchive ? (
                  <button
                    type="button"
                    onClick={() => setConfirmArchive(true)}
                    className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-300 hover:bg-slate-100 text-slate-800 text-xs font-bold transition"
                  >
                    <Archive className="w-3.5 h-3.5" />
                    <span>Archive Workspace...</span>
                  </button>
                ) : (
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      disabled={busyAction === "archive"}
                      onClick={() => {
                        setConfirmArchive(false);
                        onArchiveOrg();
                      }}
                      className="px-3 py-1.5 rounded-xl bg-slate-900 text-white text-xs font-bold"
                    >
                      Confirm Archive
                    </button>
                    <button
                      type="button"
                      onClick={() => setConfirmArchive(false)}
                      className="px-3 py-1.5 rounded-xl border border-slate-200 text-xs font-bold text-slate-600"
                    >
                      Cancel
                    </button>
                  </div>
                )}
              </div>
            )}

            {actions.canRequestDeletion && (
              <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 space-y-2.5">
                <p className="text-xs font-extrabold text-rose-900">
                  Request Safe Workspace Deletion
                </p>
                <div className="flex items-center gap-2">
                  <label htmlFor="del-retention" className="text-[11px] font-bold text-rose-800">
                    Retention Days (7–365):
                  </label>
                  <input
                    id="del-retention"
                    type="number"
                    min={7}
                    max={365}
                    value={deletionDays}
                    onChange={(e) => setDeletionDays(e.target.value)}
                    className="w-20 px-2 py-1 rounded-lg border border-rose-200 bg-white text-xs"
                  />
                </div>
                {!confirmDelete ? (
                  <button
                    type="button"
                    onClick={() => setConfirmDelete(true)}
                    className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-rose-300 text-rose-800 hover:bg-rose-100 text-xs font-bold transition"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                    <span>Schedule Deletion...</span>
                  </button>
                ) : (
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      disabled={busyAction === "delete"}
                      onClick={() => {
                        setConfirmDelete(false);
                        onRequestDeletion(Number(deletionDays) || 30);
                      }}
                      className="px-3 py-1.5 rounded-xl bg-rose-700 text-white text-xs font-bold"
                    >
                      Confirm Deletion Request
                    </button>
                    <button
                      type="button"
                      onClick={() => setConfirmDelete(false)}
                      className="px-3 py-1.5 rounded-xl border border-rose-200 bg-white text-xs font-bold text-slate-600"
                    >
                      Cancel
                    </button>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
