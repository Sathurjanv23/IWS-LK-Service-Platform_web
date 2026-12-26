import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  CheckCircle2,
  Eye,
  KeyRound,
  Plus,
  RefreshCw,
  Search,
  Shield,
  ShieldAlert,
  Trash2,
  X,
} from "lucide-react";
import { useAuth } from "../../context/useAuth";
import { useLanguage } from "../../context/useLanguage";
import {
  createAuthzGrant,
  getAuthzCatalog,
  getUserAuthzSummary,
  listAuthzAuditEvents,
  listAuthzGrants,
  revokeAuthzGrant,
} from "../../services/api";
import {
  PERMISSIONS,
  buildGrantCreatePayload,
  canMutateTargetAccount,
  isStepUpReauthError,
  sanitizeAuthzAuditRow,
} from "../../utils/permissionHelpers";
import PermissionGate from "../auth/PermissionGate";

export default function AdminAuthorizationPanel({ users = [], admins = [], onPolicyChanged }) {
  const { t } = useLanguage();
  const { user, can, policyVersion, refreshPermissions } = useAuth();
  const currentUserId = String(user?.id || user?._id || "");

  const canReadPolicies = can(PERMISSIONS.AUTHZ_POLICY_READ);
  const canGrantPolicies = can(PERMISSIONS.AUTHZ_POLICY_GRANT);
  const canRevokePolicies = can(PERMISSIONS.AUTHZ_POLICY_REVOKE);

  const [subTab, setSubTab] = useState(canReadPolicies ? "grants" : "audit");
  const [loading, setLoading] = useState(false);
  const [catalog, setCatalog] = useState({ catalog_version: "-", policy_version: 0, roles: [], permissions: [] });
  const [grants, setGrants] = useState([]);
  const [auditEvents, setAuditEvents] = useState([]);
  const [includeInactive, setIncludeInactive] = useState(false);
  const [catalogSearch, setCatalogSearch] = useState("");
  const [auditFilter, setAuditFilter] = useState("");

  const [selectedUserId, setSelectedUserId] = useState("");
  const [inspectedUser, setInspectedUser] = useState(null);
  const [inspectLoading, setInspectLoading] = useState(false);

  const [showGrantModal, setShowGrantModal] = useState(false);
  const [grantForm, setGrantForm] = useState({
    userId: "",
    effect: "allow",
    roleId: "",
    permissions: [],
    reason: "",
  });
  const [grantSubmitting, setGrantSubmitting] = useState(false);

  const [feedback, setFeedback] = useState({ type: "", message: "" });
  const [stepUpNeeded, setStepUpNeeded] = useState(false);

  const knownAccounts = useMemo(() => {
    const map = new Map();
    for (const row of [...admins, ...users]) {
      const id = String(row?.id || row?._id || "").trim();
      if (!id) continue;
      if (!map.has(id)) {
        map.set(id, {
          id,
          label: `${row.name || row.first_name || row.email || id} (${row.admin_role || row.role || "USER"})`,
          email: row.email || "",
        });
      }
    }
    return Array.from(map.values());
  }, [admins, users]);

  const loadGovernanceData = useCallback(async ({ preserveFeedback = false } = {}) => {
    setLoading(true);
    if (!preserveFeedback) {
      setFeedback({ type: "", message: "" });
    }
    try {
      const tasks = [
        listAuthzAuditEvents({ decision_outcome: auditFilter || undefined, limit: 40 }),
      ];
      if (canReadPolicies) {
        tasks.unshift(
          getAuthzCatalog(),
          listAuthzGrants({ include_inactive: includeInactive, limit: 100 })
        );
      }
      const results = await Promise.allSettled(tasks);
      if (canReadPolicies) {
        if (results[0]?.status === "fulfilled" && results[0].value) {
          setCatalog(results[0].value);
        }
        if (results[1]?.status === "fulfilled") {
          setGrants(results[1].value?.items || []);
        }
        if (results[2]?.status === "fulfilled") {
          setAuditEvents((results[2].value?.items || []).map(sanitizeAuthzAuditRow));
        }
      } else if (results[0]?.status === "fulfilled") {
        setAuditEvents((results[0].value?.items || []).map(sanitizeAuthzAuditRow));
      }
    } catch (err) {
      setFeedback({ type: "error", message: err?.message || "Failed to load authorization governance data." });
    } finally {
      setLoading(false);
    }
  }, [auditFilter, canReadPolicies, includeInactive]);

  useEffect(() => {
    const timer = setTimeout(() => {
      void loadGovernanceData();
    }, 0);
    return () => clearTimeout(timer);
  }, [loadGovernanceData]);

  const handleInspectUser = async () => {
    const targetId = String(selectedUserId || "").trim();
    if (!targetId || !canReadPolicies) return;
    setInspectLoading(true);
    setFeedback({ type: "", message: "" });
    try {
      const summary = await getUserAuthzSummary(targetId);
      setInspectedUser(summary);
    } catch (err) {
      setFeedback({ type: "error", message: err?.message || "Failed to inspect target user." });
    } finally {
      setInspectLoading(false);
    }
  };

  const toggleFormPermission = (permValue) => {
    setGrantForm((prev) => {
      const exists = prev.permissions.includes(permValue);
      return {
        ...prev,
        permissions: exists
          ? prev.permissions.filter((p) => p !== permValue)
          : [...prev.permissions, permValue],
      };
    });
  };

  const targetMutationGuard = useMemo(
    () =>
      canMutateTargetAccount({
        actorUserId: currentUserId,
        targetUserId: grantForm.userId,
        allowedByPermission: canGrantPolicies,
      }),
    [canGrantPolicies, currentUserId, grantForm.userId]
  );

  const handleCreateGrant = async (e) => {
    e.preventDefault();
    if (!targetMutationGuard.allowed) return;
    setStepUpNeeded(false);
    setFeedback({ type: "", message: "" });
    try {
      const payload = buildGrantCreatePayload(grantForm);
      setGrantSubmitting(true);
      await createAuthzGrant(payload);
      setFeedback({ type: "success", message: "Authorization grant created successfully." });
      setShowGrantModal(false);
      setGrantForm({ userId: "", effect: "allow", roleId: "", permissions: [], reason: "" });
      await refreshPermissions({ broadcast: true });
      await loadGovernanceData({ preserveFeedback: true });
      if (inspectedUser?.user_id === payload.user_id) {
        const refreshed = await getUserAuthzSummary(payload.user_id);
        setInspectedUser(refreshed);
      }
      if (onPolicyChanged) void onPolicyChanged();
      setFeedback({ type: "success", message: "Authorization grant created successfully." });
    } catch (err) {
      if (isStepUpReauthError(err)) {
        setStepUpNeeded(true);
      }
      setFeedback({ type: "error", message: err?.message || "Failed to apply grant." });
    } finally {
      setGrantSubmitting(false);
    }
  };

  const handleRevokeGrant = async (grant) => {
    const guard = canMutateTargetAccount({
      actorUserId: currentUserId,
      targetUserId: grant.user_id,
      allowedByPermission: canRevokePolicies,
    });
    if (!guard.allowed) return;
    const reason = window.prompt("Enter audit reason for revoking this grant:", "Shift completed");
    if (!reason || reason.trim().length < 3) return;
    setStepUpNeeded(false);
    setFeedback({ type: "", message: "" });
    try {
      await revokeAuthzGrant(grant.grant_id, reason.trim());
      setFeedback({ type: "success", message: "Authorization grant revoked." });
      await refreshPermissions({ broadcast: true });
      await loadGovernanceData({ preserveFeedback: true });
      if (onPolicyChanged) void onPolicyChanged();
      setFeedback({ type: "success", message: "Authorization grant revoked." });
    } catch (err) {
      if (isStepUpReauthError(err)) {
        setStepUpNeeded(true);
      }
      setFeedback({ type: "error", message: err?.message || "Failed to revoke grant." });
    }
  };

  const filteredPermissions = useMemo(() => {
    const q = catalogSearch.trim().toLowerCase();
    const list = catalog.permissions || [];
    if (!q) return list;
    return list.filter(
      (p) =>
        p.permission.toLowerCase().includes(q) ||
        p.description.toLowerCase().includes(q)
    );
  }, [catalog.permissions, catalogSearch]);

  const assignableRoles = useMemo(
    () => (catalog.roles || []).filter((r) => r.assignable_via_grant !== false),
    [catalog.roles]
  );

  return (
    <div
      data-testid="admin-authz-panel"
      className="rounded-3xl bg-white p-6 sm:p-8 shadow-sm border border-slate-100 space-y-6"
    >
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-slate-100">
        <div>
          <div className="flex items-center gap-2">
            <Shield className="w-5 h-5 text-[#0F566B]" />
            <h3 className="text-lg font-extrabold text-slate-900">
              {t("authzTabTitle") || "Roles & Access Policies"}
            </h3>
            <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-slate-100 text-slate-700">
              {t("authzPolicyVersionLabel") || "Policy Version"}: v
              {catalog.policy_version || policyVersion || 1}
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-1">
            Inspect effective roles, grant or revoke scoped overrides with MFA step-up verification, and audit access decisions.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => void loadGovernanceData()}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-slate-200 text-xs font-bold text-slate-600 hover:bg-slate-50 disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
            <span>Refresh</span>
          </button>
          <PermissionGate permission={PERMISSIONS.AUTHZ_POLICY_GRANT}>
            <button
              type="button"
              data-testid="open-grant-modal-btn"
              onClick={() => {
                setStepUpNeeded(false);
                setShowGrantModal(true);
              }}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#0F566B] text-white text-xs font-bold hover:bg-[#0c4556]"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>{t("authzGrantAction") || "Grant Permission / Role"}</span>
            </button>
          </PermissionGate>
        </div>
      </div>

      {stepUpNeeded && (
        <div
          data-testid="stepup-reauth-banner"
          className="p-4 rounded-2xl bg-amber-50 border border-amber-200 text-amber-900 text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-3"
        >
          <div className="flex items-center gap-2 font-semibold">
            <ShieldAlert className="w-4 h-4 text-amber-600 shrink-0" />
            <span>
              {t("authzStepUpRequired") ||
                "Fresh MFA verification is required to modify authorization grants."}
            </span>
          </div>
          <Link
            to="/profile"
            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl bg-amber-600 text-white font-bold hover:bg-amber-700 shrink-0"
          >
            <KeyRound className="w-3.5 h-3.5" />
            <span>Open Security Settings</span>
          </Link>
        </div>
      )}

      {feedback.message && (
        <div
          className={`p-3.5 rounded-2xl text-xs font-bold flex items-center gap-2 border ${
            feedback.type === "success"
              ? "bg-emerald-50 border-emerald-200 text-emerald-800"
              : "bg-rose-50 border-rose-200 text-rose-800"
          }`}
        >
          {feedback.type === "success" ? (
            <CheckCircle2 className="w-4 h-4 shrink-0" />
          ) : (
            <AlertTriangle className="w-4 h-4 shrink-0" />
          )}
          <span>{feedback.message}</span>
        </div>
      )}

      {/* Sub-navigation */}
      <div className="flex flex-wrap gap-2">
        {canReadPolicies && (
          <>
            <button
              type="button"
              onClick={() => setSubTab("grants")}
              className={`px-3.5 py-2 rounded-xl text-xs font-bold ${
                subTab === "grants"
                  ? "bg-slate-900 text-white"
                  : "bg-slate-100 text-slate-600 hover:bg-slate-200"
              }`}
            >
              Active Grants ({grants.length})
            </button>
            <button
              type="button"
              onClick={() => setSubTab("catalog")}
              className={`px-3.5 py-2 rounded-xl text-xs font-bold ${
                subTab === "catalog"
                  ? "bg-slate-900 text-white"
                  : "bg-slate-100 text-slate-600 hover:bg-slate-200"
              }`}
            >
              {t("authzCatalogTitle") || "Role & Permission Catalog"}
            </button>
          </>
        )}
        <button
          type="button"
          onClick={() => setSubTab("audit")}
          className={`px-3.5 py-2 rounded-xl text-xs font-bold ${
            subTab === "audit"
              ? "bg-slate-900 text-white"
              : "bg-slate-100 text-slate-600 hover:bg-slate-200"
          }`}
        >
          {t("authzAuditFeedTitle") || "Authorization Audit Feed"}
        </button>
      </div>

      {/* SUB-TAB: GRANTS & USER INSPECTION */}
      {subTab === "grants" && canReadPolicies && (
        <div className="space-y-6">
          <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200 space-y-3">
            <div className="flex flex-col sm:flex-row gap-2">
              <select
                value={selectedUserId}
                onChange={(e) => setSelectedUserId(e.target.value)}
                className="flex-1 p-2.5 rounded-xl border border-slate-200 bg-white text-xs font-semibold"
              >
                <option value="">Select user account to inspect effective permissions...</option>
                {knownAccounts.map((acc) => (
                  <option key={acc.id} value={acc.id}>
                    {acc.label}
                  </option>
                ))}
              </select>
              <button
                type="button"
                disabled={!selectedUserId || inspectLoading}
                onClick={() => void handleInspectUser()}
                className="inline-flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-xl bg-slate-900 text-white text-xs font-bold disabled:opacity-50"
              >
                <Eye className="w-3.5 h-3.5" />
                <span>{inspectLoading ? "Loading..." : "Inspect Access"}</span>
              </button>
            </div>

            {inspectedUser && (
              <div className="p-4 rounded-xl bg-white border border-slate-200 space-y-2 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-extrabold text-slate-900">
                    {inspectedUser.email || inspectedUser.user_id}
                  </span>
                  <div className="flex flex-wrap gap-1.5">
                    {(inspectedUser.effective_roles || []).map((r) => (
                      <span
                        key={r}
                        className="px-2 py-0.5 rounded-full bg-[#0F566B]/10 text-[#0F566B] font-bold text-[11px]"
                      >
                        {r}
                      </span>
                    ))}
                  </div>
                </div>
                <div className="flex flex-wrap gap-1 pt-1">
                  {(inspectedUser.effective_permissions || []).map((p) => (
                    <span
                      key={p}
                      className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-mono text-[10px]"
                    >
                      {p}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>

          <div className="flex items-center justify-between">
            <label className="inline-flex items-center gap-2 text-xs font-semibold text-slate-600 cursor-pointer">
              <input
                type="checkbox"
                checked={includeInactive}
                onChange={(e) => setIncludeInactive(e.target.checked)}
                className="rounded border-slate-300"
              />
              <span>Show revoked / inactive grants</span>
            </label>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-100 text-slate-400 font-bold uppercase tracking-wider">
                  <th className="pb-2.5">Target User</th>
                  <th className="pb-2.5">Effect</th>
                  <th className="pb-2.5">Role / Permissions</th>
                  <th className="pb-2.5">Reason</th>
                  <th className="pb-2.5">Status</th>
                  <th className="pb-2.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {grants.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="py-6 text-center text-slate-400">
                      No explicit authorization grants found.
                    </td>
                  </tr>
                ) : (
                  grants.map((g) => {
                    const revokeGuard = canMutateTargetAccount({
                      actorUserId: currentUserId,
                      targetUserId: g.user_id,
                      allowedByPermission: canRevokePolicies && !g.revoked_at,
                    });
                    return (
                      <tr key={g.grant_id} className="hover:bg-slate-50">
                        <td className="py-3 font-mono text-[11px] text-slate-700">{g.user_id}</td>
                        <td className="py-3">
                          <span
                            className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                              String(g.effect || "").toLowerCase() === "allow"
                                ? "bg-emerald-50 text-emerald-700"
                                : "bg-rose-50 text-rose-700"
                            }`}
                          >
                            {String(g.effect || "").toUpperCase()}
                          </span>
                        </td>
                        <td className="py-3">
                          {g.role_id && (
                            <span className="inline-block mr-1 px-2 py-0.5 rounded bg-sky-50 text-sky-800 font-bold text-[10px]">
                              {g.role_id}
                            </span>
                          )}
                          {(g.permissions || []).map((p) => (
                            <span
                              key={p}
                              className="inline-block mr-1 px-1.5 py-0.5 rounded bg-slate-100 text-slate-700 font-mono text-[10px]"
                            >
                              {p}
                            </span>
                          ))}
                        </td>
                        <td className="py-3 text-slate-600">{g.reason || "-"}</td>
                        <td className="py-3">
                          <span className="text-[11px] font-semibold text-slate-500">
                            {g.revoked_at ? "Revoked" : "Active"}
                          </span>
                        </td>
                        <td className="py-3 text-right">
                          {!g.revoked_at && canRevokePolicies && (
                            <button
                              type="button"
                              disabled={!revokeGuard.allowed}
                              title={
                                revokeGuard.disabledReason === "self_modification_blocked"
                                  ? t("authzSelfModifyBlocked") ||
                                    "You cannot modify your own authorization grants."
                                  : t("authzRevokeAction") || "Revoke Grant"
                              }
                              onClick={() => void handleRevokeGrant(g)}
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-rose-50 text-rose-700 hover:bg-rose-100 font-bold disabled:opacity-40 disabled:cursor-not-allowed"
                            >
                              <Trash2 className="w-3 h-3" />
                              <span>{t("authzRevokeAction") || "Revoke"}</span>
                            </button>
                          )}
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* SUB-TAB: CATALOG BROWSER */}
      {subTab === "catalog" && canReadPolicies && (
        <div className="space-y-5">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {(catalog.roles || []).map((r) => (
              <div key={r.role_id} className="p-4 rounded-2xl border border-slate-200 bg-slate-50/70 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="font-extrabold text-sm text-slate-900">{r.role_id}</span>
                  <span className="text-[11px] font-bold text-slate-500">Rank {r.rank}</span>
                </div>
                <p className="text-xs text-slate-600">{r.description}</p>
                <p className="text-[11px] font-semibold text-[#0F566B]">
                  {(r.permissions || []).length} permissions •{" "}
                  {r.assignable_via_grant ? "Grantable" : "Super-Admin Only"}
                </p>
              </div>
            ))}
          </div>

          <div className="space-y-3">
            <div className="relative">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
              <input
                type="text"
                value={catalogSearch}
                onChange={(e) => setCatalogSearch(e.target.value)}
                placeholder="Search canonical permissions..."
                className="w-full pl-9 pr-4 py-2.5 rounded-xl border border-slate-200 text-xs"
              />
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 max-h-72 overflow-y-auto pr-1">
              {filteredPermissions.map((p) => (
                <div
                  key={p.permission}
                  className="p-2.5 rounded-xl border border-slate-100 bg-slate-50 text-xs"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono font-bold text-slate-900">{p.permission}</span>
                    {p.privileged && (
                      <span className="px-1.5 py-0.5 rounded bg-rose-50 text-rose-700 text-[10px] font-bold">
                        Privileged
                      </span>
                    )}
                  </div>
                  <p className="text-[11px] text-slate-500 mt-0.5">{p.description}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* SUB-TAB: REDACTED AUTHORIZATION AUDIT FEED */}
      {subTab === "audit" && (
        <div className="space-y-4">
          <div className="flex items-center gap-2">
            <select
              value={auditFilter}
              onChange={(e) => setAuditFilter(e.target.value)}
              className="p-2 rounded-xl border border-slate-200 text-xs font-semibold bg-white"
            >
              <option value="">All Outcomes</option>
              <option value="deny">Deny Decisions</option>
              <option value="allow">Allow Decisions</option>
              <option value="mutation">Policy Mutations</option>
            </select>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-100 text-slate-400 font-bold uppercase tracking-wider">
                  <th className="pb-2.5">Timestamp</th>
                  <th className="pb-2.5">Event</th>
                  <th className="pb-2.5">Outcome</th>
                  <th className="pb-2.5">Permission / Role</th>
                  <th className="pb-2.5">Actor → Target</th>
                  <th className="pb-2.5">Reason / Ref</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {auditEvents.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="py-6 text-center text-slate-400">
                      No authorization audit events recorded.
                    </td>
                  </tr>
                ) : (
                  auditEvents.map((ev) => (
                    <tr key={ev.eventId || `${ev.occurredAt}-${ev.permission}`} className="hover:bg-slate-50">
                      <td className="py-2.5 font-mono text-[11px] text-slate-400">
                        {ev.occurredAt ? ev.occurredAt.slice(0, 19) : "-"}
                      </td>
                      <td className="py-2.5 font-bold text-slate-800">{ev.eventType}</td>
                      <td className="py-2.5">
                        <span
                          className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                            ev.outcome === "deny"
                              ? "bg-rose-50 text-rose-700"
                              : ev.outcome === "mutation"
                              ? "bg-amber-50 text-amber-800"
                              : "bg-emerald-50 text-emerald-700"
                          }`}
                        >
                          {ev.outcome}
                        </span>
                      </td>
                      <td className="py-2.5 font-mono text-[11px] text-slate-700">{ev.permission}</td>
                      <td className="py-2.5 font-mono text-[10px] text-slate-500">
                        {ev.actorUserId} → {ev.targetUserId}
                      </td>
                      <td className="py-2.5 text-slate-600">{ev.reason}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* GRANT / DENY MODAL */}
      {showGrantModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="w-full max-w-lg rounded-3xl bg-white p-6 shadow-2xl space-y-4 text-xs">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <h4 className="text-base font-extrabold text-slate-900">
                {t("authzGrantAction") || "Grant Permission / Role"}
              </h4>
              <button
                type="button"
                onClick={() => setShowGrantModal(false)}
                className="text-slate-400 hover:text-slate-600"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleCreateGrant} className="space-y-3">
              <div>
                <label className="block font-bold text-slate-700 mb-1">
                  {t("authzTargetUser") || "Target Account"}
                </label>
                <select
                  value={grantForm.userId}
                  onChange={(e) => setGrantForm({ ...grantForm, userId: e.target.value })}
                  required
                  className="w-full p-2.5 rounded-xl border border-slate-200 bg-white font-semibold"
                >
                  <option value="">Select user account...</option>
                  {knownAccounts.map((acc) => (
                    <option key={acc.id} value={acc.id}>
                      {acc.label}
                    </option>
                  ))}
                </select>
              </div>

              {targetMutationGuard.disabledReason === "self_modification_blocked" && (
                <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 font-bold">
                  {t("authzSelfModifyBlocked") ||
                    "You cannot modify your own roles or authorization grants."}
                </div>
              )}

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-bold text-slate-700 mb-1">Effect</label>
                  <select
                    value={grantForm.effect}
                    onChange={(e) => setGrantForm({ ...grantForm, effect: e.target.value })}
                    className="w-full p-2.5 rounded-xl border border-slate-200 bg-white font-bold"
                  >
                    <option value="allow">ALLOW</option>
                    <option value="deny">DENY</option>
                  </select>
                </div>

                <div>
                  <label className="block font-bold text-slate-700 mb-1">
                    {t("authzRoleLabel") || "Assigned Role"} (optional)
                  </label>
                  <select
                    value={grantForm.roleId}
                    onChange={(e) => setGrantForm({ ...grantForm, roleId: e.target.value })}
                    className="w-full p-2.5 rounded-xl border border-slate-200 bg-white font-semibold"
                  >
                    <option value="">None (permission-only)</option>
                    {assignableRoles.map((r) => (
                      <option key={r.role_id} value={r.role_id}>
                        {r.role_id}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div>
                <label className="block font-bold text-slate-700 mb-1">
                  {t("authzPermissionLabel") || "Additional Permission"}
                </label>
                <div className="max-h-32 overflow-y-auto grid grid-cols-2 gap-1.5 p-2.5 rounded-xl border border-slate-200 bg-slate-50">
                  {(catalog.permissions || []).slice(0, 30).map((p) => (
                    <label key={p.permission} className="inline-flex items-center gap-1.5 font-mono text-[10px]">
                      <input
                        type="checkbox"
                        checked={grantForm.permissions.includes(p.permission)}
                        onChange={() => toggleFormPermission(p.permission)}
                      />
                      <span>{p.permission}</span>
                    </label>
                  ))}
                </div>
              </div>

              <div>
                <label className="block font-bold text-slate-700 mb-1">
                  {t("authzReasonLabel") || "Audit Reason"}
                </label>
                <input
                  type="text"
                  value={grantForm.reason}
                  onChange={(e) => setGrantForm({ ...grantForm, reason: e.target.value })}
                  placeholder="Temporary verification shift assignment"
                  minLength={3}
                  required
                  className="w-full p-2.5 rounded-xl border border-slate-200"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowGrantModal(false)}
                  className="px-4 py-2 text-slate-600 font-bold"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={!targetMutationGuard.allowed || grantSubmitting}
                  className="px-5 py-2.5 rounded-xl bg-[#0F566B] text-white font-extrabold disabled:opacity-40 disabled:cursor-not-allowed"
                >
                  {grantSubmitting ? "Saving..." : "Apply Grant"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
