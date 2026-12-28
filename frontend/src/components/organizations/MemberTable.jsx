import { ArrowRightLeft, LogOut, Shield, Trash2, Users } from "lucide-react";
import { useLanguage } from "../../context/useLanguage";
import {
  TENANT_ROLES,
  canLeaveOrganization,
  evaluateMemberManagementActions,
} from "../../utils/organizationHelpers";

export default function MemberTable({
  members = [],
  actorMember = null,
  organizationStatus = "active",
  busyMemberId = "",
  onRoleChange,
  onRemoveMember,
  onTransferOwnership,
  onLeaveOrganization,
}) {
  const { t } = useLanguage();
  const leaveVerdict = canLeaveOrganization(members, actorMember);
  const actorRole = String(actorMember?.role || "").toLowerCase();

  return (
    <div className="bg-white rounded-3xl border border-slate-200 shadow-sm overflow-hidden">
      <div className="px-6 py-4 border-b border-slate-100 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Users className="w-4 h-4 text-[#0F566B]" />
          <h2 className="text-base font-extrabold text-slate-900">
            {t("orgMembersTab") || "Members"} ({members.length})
          </h2>
        </div>

        {actorMember && (
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={!leaveVerdict.allowed || busyMemberId === "self-leave"}
              title={
                !leaveVerdict.allowed
                  ? "Transfer organization ownership before leaving as the sole owner."
                  : undefined
              }
              onClick={onLeaveOrganization}
              data-testid="leave-organization-btn"
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-rose-200 text-xs font-bold text-rose-700 hover:bg-rose-50 disabled:opacity-50 disabled:cursor-not-allowed transition"
            >
              <LogOut className="w-3.5 h-3.5" />
              <span>{t("orgLeaveAction") || "Leave Organization"}</span>
            </button>
          </div>
        )}
      </div>

      {members.length === 0 ? (
        <div className="p-8 text-center text-xs text-slate-500">
          No active members found in this workspace.
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="bg-slate-50 text-slate-500 font-extrabold uppercase tracking-wider text-[10px] border-b border-slate-100">
                <th className="py-3 px-4">Member</th>
                <th className="py-3 px-4">Role</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4">Joined</th>
                <th className="py-3 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {members.map((member) => {
                const isSelf = actorMember?.member_id === member.member_id;
                const actions = evaluateMemberManagementActions({
                  organizationStatus,
                  actorMember,
                  targetMember: member,
                  members,
                });
                const isBusy = busyMemberId === member.member_id;

                return (
                  <tr
                    key={member.member_id}
                    data-testid={`member-row-${member.user_id}`}
                    className="hover:bg-slate-50/60 transition"
                  >
                    <td className="py-3 px-4">
                      <div className="font-bold text-slate-900">
                        {member.user_id}
                        {isSelf && (
                          <span className="ml-2 px-2 py-0.5 rounded-full bg-sky-50 text-[#0F566B] text-[10px] font-extrabold">
                            You
                          </span>
                        )}
                      </div>
                      <div className="text-[10px] text-slate-400">
                        {member.join_method} • {member.member_id}
                      </div>
                    </td>

                    <td className="py-3 px-4">
                      {actions.canEditRole ? (
                        <select
                          aria-label={`Role for ${member.user_id}`}
                          value={member.role}
                          disabled={isBusy}
                          onChange={(e) => onRoleChange(member.member_id, e.target.value)}
                          data-testid={`member-role-select-${member.user_id}`}
                          className="px-2.5 py-1.5 rounded-xl border border-slate-200 bg-white text-xs font-bold text-slate-700"
                        >
                          <option value={TENANT_ROLES.VIEWER}>viewer</option>
                          <option value={TENANT_ROLES.MEMBER}>member</option>
                          <option value={TENANT_ROLES.ADMIN}>admin</option>
                          {actorRole === TENANT_ROLES.OWNER && (
                            <option value={TENANT_ROLES.OWNER}>owner</option>
                          )}
                        </select>
                      ) : (
                        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-blue-50 text-[#0F566B] font-extrabold uppercase text-[10px]">
                          <Shield className="w-3 h-3" />
                          {member.role}
                        </span>
                      )}
                    </td>

                    <td className="py-3 px-4">
                      <span className="px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-700 font-extrabold uppercase text-[10px]">
                        {member.status}
                      </span>
                    </td>

                    <td className="py-3 px-4 text-slate-500">
                      {member.joined_at ? String(member.joined_at).slice(0, 10) : "-"}
                    </td>

                    <td className="py-3 px-4 text-right space-x-2">
                      {actions.canTransferOwnership && (
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => onTransferOwnership(member)}
                          data-testid={`transfer-owner-btn-${member.user_id}`}
                          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl bg-amber-50 hover:bg-amber-100 text-amber-800 font-bold text-[11px] transition disabled:opacity-50"
                        >
                          <ArrowRightLeft className="w-3 h-3" />
                          <span>{t("orgTransferOwnershipAction") || "Transfer Ownership"}</span>
                        </button>
                      )}
                      {actions.canRemove && (
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => onRemoveMember(member)}
                          data-testid={`remove-member-btn-${member.user_id}`}
                          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl bg-rose-50 hover:bg-rose-100 text-rose-700 font-bold text-[11px] transition disabled:opacity-50"
                        >
                          <Trash2 className="w-3 h-3" />
                          <span>Remove</span>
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
    </div>
  );
}
