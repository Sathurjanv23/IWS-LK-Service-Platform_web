import { RefreshCw, Shield } from "lucide-react";

export default function OrgAuditLogPanel({
  logs = [],
  meta = { page: 1, total_pages: 1, total: 0 },
  eventFilter = "",
  actorFilter = "",
  onFilterChange,
  onPageChange,
  onRefresh,
}) {
  return (
    <div className="bg-white rounded-3xl border border-slate-200 p-6 shadow-sm space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Shield className="w-5 h-5 text-[#0F566B]" />
          <div>
            <h2 className="text-base font-extrabold text-slate-900">
              Tenant Audit Trail
            </h2>
            <p className="text-xs text-slate-500">
              Redacted security & membership events scoped exclusively to this workspace ({meta.total || 0} total).
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <input
            type="text"
            value={eventFilter}
            onChange={(e) => onFilterChange({ eventType: e.target.value, actorUserId: actorFilter })}
            placeholder="Filter event_type (e.g. role_updated)"
            className="px-3 py-1.5 rounded-xl border border-slate-200 text-xs"
          />
          <input
            type="text"
            value={actorFilter}
            onChange={(e) => onFilterChange({ eventType: eventFilter, actorUserId: e.target.value })}
            placeholder="Filter actor_user_id"
            className="px-3 py-1.5 rounded-xl border border-slate-200 text-xs"
          />
          <button
            type="button"
            onClick={onRefresh}
            aria-label="Refresh audit logs"
            className="p-2 rounded-xl border border-slate-200 hover:bg-slate-50 text-slate-600"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
        </div>
      </div>

      {logs.length === 0 ? (
        <p className="text-xs text-slate-500 py-6 text-center">
          No organization audit events matched the selected filters.
        </p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500 uppercase text-[10px]">
                <th className="py-2 pr-3">Occurred At</th>
                <th className="py-2 pr-3">Event Type</th>
                <th className="py-2 pr-3">Actor</th>
                <th className="py-2 pr-3">Target / Scope</th>
                <th className="py-2">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {logs.map((entry) => (
                <tr key={entry.event_id}>
                  <td className="py-2.5 pr-3 whitespace-nowrap text-slate-500">
                    {entry.occurred_at ? new Date(entry.occurred_at).toLocaleString() : "-"}
                  </td>
                  <td className="py-2.5 pr-3">
                    <span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-800 text-[10px] font-bold">
                      {entry.event_type}
                    </span>
                  </td>
                  <td className="py-2.5 pr-3 font-mono text-[11px] text-slate-700">
                    {entry.actor_user_id}
                  </td>
                  <td className="py-2.5 pr-3 text-slate-600">
                    <div>{entry.target_user_id || entry.target_resource_id || "-"}</div>
                    <div className="text-[10px] text-slate-400">{entry.scope_source}</div>
                  </td>
                  <td className="py-2.5 text-slate-600">
                    {entry.support_reason && (
                      <div className="text-[11px] font-semibold text-amber-800">
                        Support Reason: {entry.support_reason}
                      </div>
                    )}
                    <div className="font-mono text-[10px] text-slate-500">
                      {JSON.stringify(entry.metadata || {})}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {meta.total_pages > 1 && (
        <div className="flex items-center justify-end gap-2 pt-2">
          <button
            type="button"
            disabled={meta.page <= 1}
            onClick={() => onPageChange(meta.page - 1)}
            className="px-3 py-1.5 rounded-xl border border-slate-200 text-xs font-bold disabled:opacity-40"
          >
            Previous
          </button>
          <span className="text-xs text-slate-600 font-semibold">
            Page {meta.page} / {meta.total_pages}
          </span>
          <button
            type="button"
            disabled={meta.page >= meta.total_pages}
            onClick={() => onPageChange(meta.page + 1)}
            className="px-3 py-1.5 rounded-xl border border-slate-200 text-xs font-bold disabled:opacity-40"
          >
            Next
          </button>
        </div>
      )}
    </div>
  );
}
