import { useCallback, useEffect, useRef, useState } from "react";
import {
  ShieldCheck,
  Users,
  Briefcase,
  Building2,
  FileText,
  Activity,
  UserPlus,
  CheckCircle2,
  AlertCircle,
  RefreshCw,
  Shield,
  X,
} from "lucide-react";
import { useLanguage } from "../context/useLanguage";
import { useAuth } from "../context/useAuth";
import AdminAuthorizationPanel from "../components/admin/AdminAuthorizationPanel";
import AdminOrganizationsPanel from "../components/admin/AdminOrganizationsPanel";
import PermissionGate from "../components/auth/PermissionGate";
import {
  PERMISSIONS,
  canAccessAuthzGovernancePanel,
  canMutateTargetAccount,
} from "../utils/permissionHelpers";
import {
  getAdminDashboard,
  getAllUsers,
  getAllTasks,
  getAdminsList,
  inviteAdmin,
  updateAdminRole,
  updateAdminStatus,
  getAuditLog,
} from "../services/api";

export default function AdminDashboard() {
  const { t } = useLanguage();
  const { user, permissionSnapshot, can, canAny } = useAuth();
  const adminRole = user?.admin_role || user?.role || "ADMIN";
  const currentAdminId = String(user?.id || user?._id || "");
  const canListAdmins = can(PERMISSIONS.ADMIN_ACCOUNT_LIST);
  const canInviteAdmins = can(PERMISSIONS.ADMIN_ACCOUNT_CREATE);
  const canUpdateAdminRole = can(PERMISSIONS.ADMIN_ACCOUNT_UPDATE);
  const canToggleAdminStatus = canAny([
    PERMISSIONS.ADMIN_ACCOUNT_SUSPEND,
    PERMISSIONS.ADMIN_ACCOUNT_ACTIVATE,
  ]);
  const canViewGovernance = canAccessAuthzGovernancePanel(permissionSnapshot);
  const canListOrganizations = can(PERMISSIONS.ORGANIZATION_LIST);
  const canSuspendOrganizations = can(PERMISSIONS.ORGANIZATION_SUSPEND);
  const canActivateOrganizations = can(PERMISSIONS.ORGANIZATION_ACTIVATE);

  const [activeTab, setActiveTab] = useState("overview");
  const [loading, setLoading] = useState(true);
  const hasLoadedRef = useRef(false);
  const [stats, setStats] = useState({});
  const [users, setUsers] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [admins, setAdmins] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);

  const [toastMessage, setToastMessage] = useState("");
  const [errorMessage, setErrorMessage] = useState("");

  // Invite Modal
  const [showInviteModal, setShowInviteModal] = useState(false);
  const [inviteData, setInviteData] = useState({
    email: "",
    first_name: "",
    last_name: "",
    admin_role: "ADMIN",
  });
  const [inviteLoading, setInviteLoading] = useState(false);
  const [devInviteLink, setDevInviteLink] = useState("");

  const showToast = (msg) => {
    setToastMessage(msg);
    setTimeout(() => setToastMessage(""), 4000);
  };

  const fetchData = useCallback(async ({ silent = false } = {}) => {
    const showSpinner = !silent && !hasLoadedRef.current;
    try {
      if (showSpinner) {
        setLoading(true);
      }
      const [dashRes, usersRes, tasksRes, adminsRes, auditRes] = await Promise.allSettled([
        getAdminDashboard(),
        can(PERMISSIONS.USER_ACCOUNT_LIST) ? getAllUsers() : Promise.resolve({ users: [] }),
        can(PERMISSIONS.TASK_LIST) ? getAllTasks() : Promise.resolve({ tasks: [] }),
        canListAdmins ? getAdminsList() : Promise.resolve({ admins: [] }),
        can(PERMISSIONS.AUDIT_LOG_READ) && getAuditLog ? getAuditLog() : Promise.resolve({ logs: [] }),
      ]);

      if (dashRes.status === "fulfilled") setStats(dashRes.value?.stats || {});
      if (usersRes.status === "fulfilled") {
        const u = usersRes.value;
        setUsers(Array.isArray(u) ? u : u?.users || []);
      }
      if (tasksRes.status === "fulfilled") {
        const tsk = tasksRes.value;
        setTasks(Array.isArray(tsk) ? tsk : tsk?.tasks || []);
      }
      if (adminsRes.status === "fulfilled") {
        setAdmins(adminsRes.value?.admins || []);
      }
      if (auditRes.status === "fulfilled") {
        setAuditLogs(auditRes.value?.logs || []);
      }
    } catch (error) {
      console.error("Admin dashboard error:", error);
      setErrorMessage("Failed to load administrative resources.");
    } finally {
      hasLoadedRef.current = true;
      if (showSpinner) {
        setLoading(false);
      }
    }
  }, [can, canListAdmins]);

  useEffect(() => {
    const timer = setTimeout(() => {
      void fetchData();
    }, 0);
    return () => clearTimeout(timer);
  }, [fetchData]);

  // Handle Invite Admin
  const handleInviteSubmit = async (e) => {
    e.preventDefault();
    if (!inviteData.email) return;

    try {
      setInviteLoading(true);
      const res = await inviteAdmin(inviteData);
      showToast(res?.message || "Invitation sent successfully!");
      if (res?.invite_link_dev) {
        setDevInviteLink(res.invite_link_dev);
      } else {
        setShowInviteModal(false);
      }
      setInviteData({ email: "", first_name: "", last_name: "", admin_role: "ADMIN" });
      fetchData();
    } catch (err) {
      alert(err.message || "Failed to invite administrator");
    } finally {
      setInviteLoading(false);
    }
  };

  // Toggle Admin Status
  const handleToggleAdminStatus = async (adminId, currentStatus) => {
    const newStatus = currentStatus === "Active" ? "Suspended" : "Active";
    if (!window.confirm(`Set status of this administrator to ${newStatus}?`)) return;

    try {
      const res = await updateAdminStatus(adminId, { status: newStatus });
      showToast(res?.message || "Admin status updated.");
      fetchData();
    } catch (err) {
      alert(err.message || "Failed to update admin status");
    }
  };

  // Change Admin Role
  const handleChangeRole = async (adminId, newRole) => {
    try {
      const res = await updateAdminRole(adminId, { admin_role: newRole });
      showToast(res?.message || "Admin role updated.");
      fetchData();
    } catch (err) {
      alert(err.message || "Failed to change admin role");
    }
  };

  if (loading) {
    return (
      <div className="flex h-[calc(100vh-72px)] items-center justify-center bg-slate-50">
        <div className="flex flex-col items-center gap-3">
          <div className="w-10 h-10 border-4 border-[#0F566B] border-t-transparent rounded-full animate-spin" />
          <p className="text-sm font-semibold text-slate-600">Loading Admin Portal...</p>
        </div>
      </div>
    );
  }

  const tabs = [
    { id: "overview", label: "Overview & Analytics", icon: <Activity className="w-4 h-4" /> },
    ...(canListAdmins
      ? [{ id: "admins", label: `Admin Management (${admins.length})`, icon: <ShieldCheck className="w-4 h-4" /> }]
      : []),
    ...(can(PERMISSIONS.USER_ACCOUNT_LIST)
      ? [{ id: "users", label: `Users (${users.length})`, icon: <Users className="w-4 h-4" /> }]
      : []),
    ...(can(PERMISSIONS.TASK_LIST)
      ? [{ id: "tasks", label: `Tasks (${tasks.length})`, icon: <Briefcase className="w-4 h-4" /> }]
      : []),
    ...(can(PERMISSIONS.AUDIT_LOG_READ)
      ? [{ id: "audit", label: "Audit Logs", icon: <FileText className="w-4 h-4" /> }]
      : []),
    ...(canViewGovernance
      ? [{ id: "authz", label: t("navAuthzGovernance") || "Access Governance", icon: <Shield className="w-4 h-4" /> }]
      : []),
    ...(canListOrganizations
      ? [{ id: "organizations", label: "Organizations", icon: <Building2 className="w-4 h-4" /> }]
      : []),
  ];

  return (
    <div className="min-h-[calc(100vh-72px)] bg-slate-50 p-4 md:p-8">
      <div className="mx-auto max-w-7xl space-y-6">

        {/* HEADER */}
        <div className="rounded-3xl bg-white p-6 sm:p-8 shadow-sm border border-slate-100 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <span className="text-xs bg-slate-900 text-white font-extrabold px-3 py-1 rounded-full">
                {adminRole}
              </span>
              <span className="text-xs bg-emerald-50 text-emerald-700 font-bold px-2.5 py-0.5 rounded-full border border-emerald-200">
                Authorized Access
              </span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900">
              {t("adminDashboard")}
            </h1>
            <p className="text-xs sm:text-sm text-slate-500">
              Welcome back, {user?.name || user?.first_name || "Administrator"}. Secure platform control center.
            </p>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={fetchData}
              className="p-2.5 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-slate-600 transition"
              title="Refresh Data"
            >
              <RefreshCw className="w-4 h-4" />
            </button>
            <PermissionGate permission={PERMISSIONS.ADMIN_ACCOUNT_CREATE}>
              <button
                onClick={() => {
                  setDevInviteLink("");
                  setShowInviteModal(true);
                }}
                className="flex items-center gap-1.5 px-4 py-2.5 bg-[#0F566B] hover:bg-[#0c4454] text-white text-xs font-extrabold rounded-2xl shadow-sm transition"
              >
                <UserPlus className="w-4 h-4" />
                <span>Invite Administrator</span>
              </button>
            </PermissionGate>
          </div>
        </div>

        {/* TOAST / ERROR NOTIFICATIONS */}
        {errorMessage && (
          <div className="flex items-center gap-2 p-4 bg-rose-50 border border-rose-200 text-rose-800 text-xs font-bold rounded-2xl">
            <AlertCircle className="w-4 h-4 text-rose-600 flex-shrink-0" />
            <span>{errorMessage}</span>
          </div>
        )}
        {toastMessage && (
          <div className="flex items-center gap-2 p-4 bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-bold rounded-2xl animate-in fade-in">
            <CheckCircle2 className="w-4 h-4 text-emerald-600 flex-shrink-0" />
            <span>{toastMessage}</span>
          </div>
        )}

        {/* TABS */}
        <div className="flex items-center gap-2 overflow-x-auto pb-2 scrollbar-none">
          {tabs.map((tab) => {
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`flex items-center gap-2 px-4 py-2.5 rounded-2xl text-xs font-bold whitespace-nowrap transition ${
                  isActive
                    ? "bg-[#0F566B] text-white shadow-sm"
                    : "bg-white text-slate-600 hover:bg-slate-100 border border-slate-100"
                }`}
              >
                {tab.icon}
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>

        {/* TAB 1: OVERVIEW */}
        {activeTab === "overview" && (
          <div className="space-y-6">
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <StatCard title="Total Registered Users" value={stats.totalUsers || users.length} icon={<Users className="w-5 h-5 text-[#0F566B]" />} />
              <StatCard title="Active Service Providers" value={stats.totalWorkers || 0} icon={<Briefcase className="w-5 h-5 text-emerald-600 text-xs" />} />
              <StatCard title="Client Accounts" value={stats.totalClients || 0} icon={<Users className="w-5 h-5 text-sky-600" />} />
              <StatCard title="Total Task Posts" value={stats.totalTasks || tasks.length} icon={<Briefcase className="w-5 h-5 text-purple-600" />} />
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              <div className="rounded-3xl bg-white p-6 shadow-sm border border-slate-100 space-y-3">
                <h3 className="font-extrabold text-sm text-slate-900">Task Lifecycle Breakdown</h3>
                <div className="grid grid-cols-2 gap-3 text-xs">
                  <div className="p-3 bg-slate-50 rounded-xl"><span>Open Tasks:</span> <strong className="float-right text-emerald-700">{stats.openTasks || 0}</strong></div>
                  <div className="p-3 bg-slate-50 rounded-xl"><span>Assigned Tasks:</span> <strong className="float-right text-blue-700">{stats.assignedTasks || 0}</strong></div>
                  <div className="p-3 bg-slate-50 rounded-xl"><span>In Progress:</span> <strong className="float-right text-sky-700">{stats.workerCompletedTasks || 0}</strong></div>
                  <div className="p-3 bg-slate-50 rounded-xl"><span>Completed:</span> <strong className="float-right text-purple-700">{stats.completedTasks || 0}</strong></div>
                </div>
              </div>

              <div className="rounded-3xl bg-white p-6 shadow-sm border border-slate-100 space-y-3">
                <h3 className="font-extrabold text-sm text-slate-900">Security &amp; System Health</h3>
                <div className="space-y-2 text-xs text-slate-600">
                  <p className="flex justify-between p-2.5 bg-emerald-50 text-emerald-800 rounded-xl font-bold">
                    <span>MongoDB Atlas Database</span>
                    <span>Connected (Healthy)</span>
                  </p>
                  <p className="flex justify-between p-2.5 bg-blue-50 text-blue-800 rounded-xl font-bold">
                    <span>AI Inference Models</span>
                    <span>Loaded (v2.0)</span>
                  </p>
                  <p className="flex justify-between p-2.5 bg-slate-50 text-slate-800 rounded-xl font-bold">
                    <span>Active Administrators</span>
                    <span>{admins.length} Staff</span>
                  </p>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* TAB 2: ADMIN MANAGEMENT */}
        {activeTab === "admins" && canListAdmins && (
          <div className="rounded-3xl bg-white p-6 sm:p-8 shadow-sm border border-slate-100 space-y-6">
            <div className="flex items-center justify-between pb-4 border-b border-slate-100">
              <div>
                <h3 className="text-lg font-extrabold text-slate-900">Platform Administrators</h3>
                <p className="text-xs text-slate-500">Authorized administrative personnel and permission roles.</p>
              </div>
              {canInviteAdmins && (
                <button
                  onClick={() => {
                    setDevInviteLink("");
                    setShowInviteModal(true);
                  }}
                  className="flex items-center gap-1 px-4 py-2 bg-[#0F566B] text-white text-xs font-bold rounded-xl"
                >
                  <UserPlus className="w-3.5 h-3.5" />
                  <span>Invite Admin</span>
                </button>
              )}
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-100 text-slate-400 font-bold uppercase tracking-wider">
                    <th className="pb-3">Administrator</th>
                    <th className="pb-3">Admin Role</th>
                    <th className="pb-3">Status</th>
                    <th className="pb-3">Last Login</th>
                    <th className="pb-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {admins.map((adm) => {
                    const roleGuard = canMutateTargetAccount({
                      actorUserId: currentAdminId,
                      targetUserId: adm.id,
                      allowedByPermission: canUpdateAdminRole,
                    });
                    const statusGuard = canMutateTargetAccount({
                      actorUserId: currentAdminId,
                      targetUserId: adm.id,
                      allowedByPermission: canToggleAdminStatus,
                    });
                    return (
                      <tr key={adm.id} className="hover:bg-slate-50/60">
                        <td className="py-3.5 font-bold text-slate-900">
                          {adm.name}
                          <span className="block text-[11px] text-slate-400 font-normal">{adm.email}</span>
                        </td>
                        <td className="py-3.5">
                          <select
                            value={adm.admin_role || "ADMIN"}
                            disabled={!roleGuard.allowed}
                            onChange={(e) => handleChangeRole(adm.id, e.target.value)}
                            className="p-1.5 rounded-lg border border-slate-200 bg-white font-bold text-xs disabled:opacity-50 disabled:cursor-not-allowed"
                          >
                            <option value="SUPER_ADMIN">SUPER_ADMIN</option>
                            <option value="ADMIN">ADMIN</option>
                            <option value="SUPPORT_ADMIN">SUPPORT_ADMIN</option>
                            <option value="VERIFICATION_ADMIN">VERIFICATION_ADMIN</option>
                          </select>
                        </td>
                        <td className="py-3.5">
                          <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${adm.status === "Active" ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-700"}`}>
                            {adm.status}
                          </span>
                        </td>
                        <td className="py-3.5 text-slate-500">
                          {adm.last_login_at ? adm.last_login_at.slice(0, 16) : "Never"}
                        </td>
                        <td className="py-3.5 text-right">
                          <button
                            disabled={!statusGuard.allowed}
                            onClick={() => handleToggleAdminStatus(adm.id, adm.status)}
                            className={`px-3 py-1 rounded-lg text-xs font-bold disabled:opacity-40 disabled:cursor-not-allowed ${adm.status === "Active" ? "bg-rose-50 text-rose-700 hover:bg-rose-100" : "bg-emerald-50 text-emerald-700 hover:bg-emerald-100"}`}
                          >
                            {adm.status === "Active" ? "Suspend" : "Activate"}
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* TAB 3: USER MODERATION */}
        {activeTab === "users" && (
          <div className="rounded-3xl bg-white p-6 shadow-sm border border-slate-100 space-y-4">
            <h3 className="text-lg font-extrabold text-slate-900">User Moderation</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-100 text-slate-400 font-bold uppercase tracking-wider">
                    <th className="pb-3">User</th>
                    <th className="pb-3">Role</th>
                    <th className="pb-3">District</th>
                    <th className="pb-3">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {users.slice(0, 15).map((u) => (
                    <tr key={u.id} className="hover:bg-slate-50">
                      <td className="py-3 font-bold text-slate-900">{u.name || u.first_name} <span className="block text-slate-400 text-[11px] font-normal">{u.email}</span></td>
                      <td className="py-3">{u.role}</td>
                      <td className="py-3">{u.district || "Colombo"}</td>
                      <td className="py-3"><span className="px-2 py-0.5 rounded text-[10px] font-bold bg-slate-100">{u.status || "Active"}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* TAB 4: TASK MODERATION */}
        {activeTab === "tasks" && (
          <div className="rounded-3xl bg-white p-6 shadow-sm border border-slate-100 space-y-4">
            <h3 className="text-lg font-extrabold text-slate-900">Task Moderation</h3>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              {tasks.slice(0, 8).map((t) => (
                <div key={t.id} className="p-4 rounded-2xl border border-slate-100 bg-slate-50 space-y-2 text-xs">
                  <div className="flex justify-between items-start">
                    <span className="font-bold text-sm text-slate-900">{t.title}</span>
                    <span className="font-extrabold text-[#0F566B]">Rs. {Number(t.budget || 0).toLocaleString()}</span>
                  </div>
                  <p className="text-slate-500">{t.category} • {t.district || "Colombo"}</p>
                  <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-blue-50 text-blue-700">{t.status}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* TAB 5: AUDIT LOGS */}
        {activeTab === "audit" && (
          <div className="rounded-3xl bg-white p-6 shadow-sm border border-slate-100 space-y-4">
            <h3 className="text-lg font-extrabold text-slate-900">Security &amp; Administrative Audit Log</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-100 text-slate-400 font-bold uppercase tracking-wider">
                    <th className="pb-3">Timestamp</th>
                    <th className="pb-3">Action</th>
                    <th className="pb-3">Actor / Target</th>
                    <th className="pb-3">Details</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {auditLogs.map((log) => (
                    <tr key={log.id} className="hover:bg-slate-50">
                      <td className="py-2.5 font-mono text-[11px] text-slate-400">{log.createdAt?.slice(0, 19)}</td>
                      <td className="py-2.5 font-bold text-slate-900">{log.action}</td>
                      <td className="py-2.5 text-slate-600">{log.adminId || log.target}</td>
                      <td className="py-2.5 text-slate-500">{log.detail || "-"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* TAB 6: ACCESS GOVERNANCE */}
        {activeTab === "authz" && canViewGovernance && (
          <AdminAuthorizationPanel
            users={users}
            admins={admins}
            onPolicyChanged={() => fetchData({ silent: true })}
          />
        )}

        {activeTab === "organizations" && canListOrganizations && (
          <AdminOrganizationsPanel
            canSuspendOrgs={canSuspendOrganizations}
            canActivateOrgs={canActivateOrganizations}
          />
        )}

      </div>

      {/* INVITE ADMIN MODAL */}
      {showInviteModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="w-full max-w-md rounded-3xl bg-white p-6 sm:p-8 shadow-2xl space-y-5 text-xs animate-in fade-in">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <h3 className="text-base font-extrabold text-slate-900">Invite Administrator</h3>
              <button onClick={() => setShowInviteModal(false)} className="text-slate-400 hover:text-slate-600">
                <X className="w-5 h-5" />
              </button>
            </div>

            {devInviteLink ? (
              <div className="space-y-4">
                <div className="p-4 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-2xl space-y-2">
                  <p className="font-bold">Invitation Generated Successfully!</p>
                  <p className="text-[11px]">Direct Invitation Link (Local Dev / Email fallback):</p>
                  <input
                    type="text"
                    readOnly
                    value={devInviteLink}
                    className="w-full p-2 bg-white rounded border border-emerald-300 font-mono text-[10px]"
                  />
                </div>
                <button
                  type="button"
                  onClick={() => setShowInviteModal(false)}
                  className="w-full py-3 bg-slate-900 text-white font-bold rounded-xl"
                >
                  Done
                </button>
              </div>
            ) : (
              <form onSubmit={handleInviteSubmit} className="space-y-3">
                <div>
                  <label className="block font-bold text-slate-700 mb-1">Email Address</label>
                  <input
                    type="email"
                    value={inviteData.email}
                    onChange={(e) => setInviteData({ ...inviteData, email: e.target.value })}
                    placeholder="admin.name@iws.lk"
                    required
                    className="w-full p-2.5 rounded-xl border border-slate-200"
                  />
                </div>

                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="block font-bold text-slate-700 mb-1">First Name</label>
                    <input
                      type="text"
                      value={inviteData.first_name}
                      onChange={(e) => setInviteData({ ...inviteData, first_name: e.target.value })}
                      placeholder="Jane"
                      required
                      className="w-full p-2.5 rounded-xl border border-slate-200"
                    />
                  </div>
                  <div>
                    <label className="block font-bold text-slate-700 mb-1">Last Name</label>
                    <input
                      type="text"
                      value={inviteData.last_name}
                      onChange={(e) => setInviteData({ ...inviteData, last_name: e.target.value })}
                      placeholder="Doe"
                      className="w-full p-2.5 rounded-xl border border-slate-200"
                    />
                  </div>
                </div>

                <div>
                  <label className="block font-bold text-slate-700 mb-1">Admin Permission Role</label>
                  <select
                    value={inviteData.admin_role}
                    onChange={(e) => setInviteData({ ...inviteData, admin_role: e.target.value })}
                    className="w-full p-2.5 rounded-xl border border-slate-200 bg-white font-semibold"
                  >
                    <option value="ADMIN">ADMIN (Operations, Users, Tasks)</option>
                    <option value="SUPER_ADMIN">SUPER_ADMIN (Full Platform Access)</option>
                    <option value="SUPPORT_ADMIN">SUPPORT_ADMIN (Disputes &amp; Complaints)</option>
                    <option value="VERIFICATION_ADMIN">VERIFICATION_ADMIN (Identity/Trade Queue)</option>
                  </select>
                </div>

                <div className="flex justify-end gap-2 pt-3">
                  <button
                    type="button"
                    onClick={() => setShowInviteModal(false)}
                    className="px-4 py-2 text-slate-600 font-semibold"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={inviteLoading}
                    className="px-5 py-2.5 bg-[#0F566B] text-white font-extrabold rounded-xl shadow-sm disabled:opacity-50"
                  >
                    {inviteLoading ? "Sending..." : "Send Invitation"}
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}

    </div>
  );
}

function StatCard({ title, value, icon }) {
  return (
    <div className="p-5 bg-white rounded-3xl shadow-sm border border-slate-100 flex items-center justify-between">
      <div>
        <p className="text-[11px] font-bold text-slate-400 uppercase tracking-wider">{title}</p>
        <p className="text-2xl font-extrabold text-slate-900 mt-1">{value}</p>
      </div>
      <div className="p-3 bg-slate-50 rounded-2xl">{icon}</div>
    </div>
  );
}