import { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  Building2,
  Eye,
  PauseCircle,
  PlayCircle,
  RefreshCw,
  Search,
  X,
} from "lucide-react";
import {
  adminReactivateOrganization,
  adminSuspendOrganization,
  inspectAdminOrganization,
  listAdminOrganizations,
} from "../../services/api";
import {
  buildAdminOrgSuspendReason,
  validateAdminSupportReason,
} from "../../utils/organizationHelpers";

export default function AdminOrganizationsPanel({
  canSuspendOrgs = false,
  canActivateOrgs = false,
}) {
  const [items, setItems] = useState([]);
  const [meta, setMeta] = useState({ page: 1, total_pages: 1, total: 0 });
  const [statusCounts, setStatusCounts] = useState({});
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [errorBanner, setErrorBanner] = useState("");
  const [toastBanner, setToastBanner] = useState("");

  const [inspectTarget, setInspectTarget] = useState(null);
  const [supportReason, setSupportReason] = useState("");
  const [inspectDetail, setInspectDetail] = useState(null);
  const [busyInspect, setBusyInspect] = useState(false);

  const [suspendTarget, setSuspendTarget] = useState(null);
  const [suspendReason, setSuspendReason] = useState("");
  const [busyActionId, setBusyActionId] = useState("");

  const loadOrganizations = useCallback(
    async (page = 1) => {
      try {
        setLoading(true);
        setErrorBanner("");
        const res = await listAdminOrganizations({
          page,
          page_size: 20,
          status: statusFilter || undefined,
          search: search.trim() || undefined,
        });
        setItems(Array.isArray(res?.items) ? res.items : []);
        setMeta(res?.meta || { page, total_pages: 1, total: 0 });
        setStatusCounts(res?.status_counts || {});
      } catch (err) {
        setErrorBanner(err?.message || "Failed loading platform organizations");
      } finally {
        setLoading(false);
      }
    },
    [search, statusFilter]
  );

  useEffect(() => {
    let active = true;
    async function init() {
      if (!active) return;
      await loadOrganizations(1);
    }
    void init();
    return () => {
      active = false;
    };
  }, [loadOrganizations]);

  const handleInspectSubmit = async (e) => {
    e.preventDefault();
    if (!inspectTarget) return;
    setErrorBanner("");
    try {
      const cleanedReason = validateAdminSupportReason(supportReason);
      setBusyInspect(true);
      const detail = await inspectAdminOrganization(
        inspectTarget.organization_id,
        cleanedReason
      );
      setInspectDetail(detail);
    } catch (err) {
      setErrorBanner(err?.message || "Audited inspection failed");
    } finally {
      setBusyInspect(false);
    }
  };

  const handleSuspendSubmit = async (e) => {
    e.preventDefault();
    if (!suspendTarget) return;
    setErrorBanner("");
    setToastBanner("");
    try {
      const cleaned = buildAdminOrgSuspendReason(suspendReason);
      setBusyActionId(suspendTarget.organization_id);
      await adminSuspendOrganization(suspendTarget.organization_id, cleaned);
      setSuspendTarget(null);
      setSuspendReason("");
      setToastBanner(`Suspended organization ${suspendTarget.display_name}.`);
      await loadOrganizations(meta.page || 1);
    } catch (err) {
      setErrorBanner(err?.message || "Failed suspending organization");
    } finally {
      setBusyActionId("");
    }
  };

  const handleReactivate = async (org) => {
    setErrorBanner("");
    setToastBanner("");
    try {
      setBusyActionId(org.organization_id);
      await adminReactivateOrganization(org.organization_id);
      setToastBanner(`Reactivated organization ${org.display_name}.`);
      await loadOrganizations(meta.page || 1);
    } catch (err) {
      setErrorBanner(err?.message || "Failed reactivating organization");
    } finally {
      setBusyActionId("");
    }
  };

  return (
    <div className="rounded-3xl bg-white p-6 shadow-sm border border-slate-100 space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-100">
        <div className="flex items-center gap-2">
          <Building2 className="w-5 h-5 text-[#0F566B]" />
          <div>
            <h3 className="text-lg font-extrabold text-slate-900">
              Multi-Tenant Organization Oversight
            </h3>
            <p className="text-xs text-slate-500">
              Platform lifecycle visibility ({meta.total || 0} organizations). Inspection emits mandatory X-Support-Reason audit records.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search name, slug, id..."
              className="pl-8 pr-3 py-1.5 rounded-xl border border-slate-200 text-xs"
            />
          </div>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-1.5 rounded-xl border border-slate-200 text-xs bg-white font-semibold"
          >
            <option value="">All Statuses</option>
            <option value="active">Active</option>
            <option value="suspended">Suspended</option>
            <option value="archived">Archived</option>
            <option value="deletion_pending">Deletion Pending</option>
          </select>
          <button
            type="button"
            onClick={() => void loadOrganizations(meta.page || 1)}
            aria-label="Refresh organizations"
            className="p-2 rounded-xl border border-slate-200 hover:bg-slate-50 text-slate-600"
          >
            <RefreshCw className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
        {["active", "suspended", "archived", "deletion_pending"].map((key) => (
          <div key={key} className="p-3 rounded-2xl bg-slate-50 border border-slate-100">
            <span className="text-[10px] font-bold uppercase text-slate-400 block">
              {key.replaceAll("_", " ")}
            </span>
            <strong className="text-base font-extrabold text-slate-900">
              {statusCounts?.[key] ?? 0}
            </strong>
          </div>
        ))}
      </div>

      {errorBanner && (
        <div role="alert" className="flex items-center gap-2 p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs font-bold">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{errorBanner}</span>
        </div>
      )}

      {toastBanner && (
        <div role="status" className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-bold">
          {toastBanner}
        </div>
      )}

      {loading ? (
        <p className="text-xs text-slate-500 py-6 text-center">Loading platform organizations...</p>
      ) : items.length === 0 ? (
        <p className="text-xs text-slate-500 py-6 text-center">No organizations matched your filter.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-100 text-slate-400 font-bold uppercase text-[10px]">
                <th className="pb-2.5">Organization</th>
                <th className="pb-2.5">Type</th>
                <th className="pb-2.5">Status</th>
                <th className="pb-2.5">Seats / Invites</th>
                <th className="pb-2.5">Tasks / Files</th>
                <th className="pb-2.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {items.map((row) => {
                const org = row.organization || {};
                const isBusy = busyActionId === org.organization_id;
                const status = String(org.status || "").toLowerCase();
                return (
                  <tr key={org.organization_id} className="hover:bg-slate-50/70">
                    <td className="py-3">
                      <div className="font-bold text-slate-900">{org.display_name}</div>
                      <div className="text-[11px] text-slate-400 font-mono">
                        /{org.slug} • {org.organization_id}
                      </div>
                    </td>
                    <td className="py-3 uppercase text-[11px] font-semibold text-slate-600">
                      {org.org_type}
                    </td>
                    <td className="py-3">
                      <span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-800 text-[10px] font-extrabold uppercase">
                        {status}
                      </span>
                    </td>
                    <td className="py-3 text-slate-600">
                      {row.member_count} members • {row.pending_invite_count} pending
                    </td>
                    <td className="py-3 text-slate-600">
                      {row.active_tasks_count}/{row.total_tasks_count} tasks • {row.storage_files_count} files
                    </td>
                    <td className="py-3 text-right space-x-1.5 whitespace-nowrap">
                      <button
                        type="button"
                        onClick={() => {
                          setInspectTarget(org);
                          setSupportReason("");
                          setInspectDetail(null);
                        }}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-slate-200 hover:bg-slate-100 text-slate-700 font-bold"
                      >
                        <Eye className="w-3.5 h-3.5" />
                        <span>Inspect</span>
                      </button>

                      {canSuspendOrgs && status === "active" && (
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => {
                            setSuspendTarget(org);
                            setSuspendReason("");
                          }}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-amber-50 text-amber-800 hover:bg-amber-100 font-bold disabled:opacity-50"
                        >
                          <PauseCircle className="w-3.5 h-3.5" />
                          <span>Suspend</span>
                        </button>
                      )}

                      {canActivateOrgs && (status === "suspended" || status === "deletion_pending") && (
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => void handleReactivate(org)}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-emerald-50 text-emerald-800 hover:bg-emerald-100 font-bold disabled:opacity-50"
                        >
                          <PlayCircle className="w-3.5 h-3.5" />
                          <span>Reactivate</span>
                        </button>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {meta.total_pages > 1 && (
        <div className="flex items-center justify-end gap-2">
          <button
            type="button"
            disabled={meta.page <= 1}
            onClick={() => void loadOrganizations(meta.page - 1)}
            className="px-3 py-1 rounded-xl border border-slate-200 text-xs font-bold disabled:opacity-40"
          >
            Previous
          </button>
          <span className="text-xs text-slate-500">
            Page {meta.page} / {meta.total_pages}
          </span>
          <button
            type="button"
            disabled={meta.page >= meta.total_pages}
            onClick={() => void loadOrganizations(meta.page + 1)}
            className="px-3 py-1 rounded-xl border border-slate-200 text-xs font-bold disabled:opacity-40"
          >
            Next
          </button>
        </div>
      )}

      {inspectTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="w-full max-w-lg rounded-3xl bg-white p-6 shadow-2xl space-y-4 text-xs">
            <div className="flex items-center justify-between pb-2 border-b border-slate-100">
              <h4 className="text-sm font-extrabold text-slate-900">
                Audited Support Inspection: {inspectTarget.display_name}
              </h4>
              <button
                type="button"
                onClick={() => {
                  setInspectTarget(null);
                  setInspectDetail(null);
                }}
                className="text-slate-400 hover:text-slate-600"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleInspectSubmit} className="space-y-2.5">
              <label htmlFor="admin-support-reason" className="block font-bold text-slate-700">
                Mandatory Audit Support Reason (`X-Support-Reason`, min 8 chars)
              </label>
              <input
                id="admin-support-reason"
                type="text"
                value={supportReason}
                onChange={(e) => setSupportReason(e.target.value)}
                placeholder="e.g. Investigating ticket #4812 seat lock"
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs"
              />
              <button
                type="submit"
                disabled={busyInspect}
                className="px-4 py-2 rounded-xl bg-[#0F566B] text-white font-bold disabled:opacity-50"
              >
                {busyInspect ? "Inspecting..." : "Run Audited Inspection"}
              </button>
            </form>

            {inspectDetail && (
              <div className="p-3 rounded-2xl bg-slate-50 border border-slate-200 space-y-1.5 text-[11px]">
                <p><strong>Organization ID:</strong> {inspectDetail.organization?.organization_id}</p>
                <p><strong>Status:</strong> {inspectDetail.organization?.status}</p>
                <p><strong>Support Reason Logged:</strong> {inspectDetail.support_reason}</p>
                <p><strong>Audit Events:</strong> {inspectDetail.audit_event_count} • <strong>Members:</strong> {inspectDetail.member_count}</p>
                <p><strong>Task Visibility Default:</strong> {inspectDetail.settings?.default_task_visibility}</p>
              </div>
            )}
          </div>
        </div>
      )}

      {suspendTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="w-full max-w-md rounded-3xl bg-white p-6 shadow-2xl space-y-4 text-xs">
            <div className="flex items-center justify-between pb-2 border-b border-slate-100">
              <h4 className="text-sm font-extrabold text-slate-900">
                Suspend {suspendTarget.display_name}
              </h4>
              <button type="button" onClick={() => setSuspendTarget(null)} className="text-slate-400">
                <X className="w-4 h-4" />
              </button>
            </div>
            <form onSubmit={handleSuspendSubmit} className="space-y-3">
              <input
                type="text"
                value={suspendReason}
                onChange={(e) => setSuspendReason(e.target.value)}
                placeholder="Platform suspension reason (min 5 chars)"
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs"
              />
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setSuspendTarget(null)}
                  className="px-3 py-1.5 rounded-xl border border-slate-200 font-bold"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={Boolean(busyActionId)}
                  className="px-4 py-1.5 rounded-xl bg-amber-700 text-white font-bold"
                >
                  Confirm Suspend
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
