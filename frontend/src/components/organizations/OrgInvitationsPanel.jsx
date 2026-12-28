import { Ban, MailPlus, RefreshCw } from "lucide-react";
import { useLanguage } from "../../context/useLanguage";
import { TENANT_ROLES, evaluateInvitationRowActions } from "../../utils/organizationHelpers";

export default function OrgInvitationsPanel({
  invitations = [],
  actorMember = null,
  organizationStatus = "active",
  busyInviteId = "",
  onOpenInviteModal,
  onResendInvite,
  onRevokeInvite,
}) {
  const { t } = useLanguage();
  const actorRole = String(actorMember?.role || "").toLowerCase();
  const canIssue =
    (actorRole === TENANT_ROLES.OWNER || actorRole === TENANT_ROLES.ADMIN) &&
    organizationStatus === "active";

  return (
    <div className="bg-white rounded-3xl border border-slate-200 shadow-sm overflow-hidden">
      <div className="px-6 py-4 border-b border-slate-100 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-extrabold text-slate-900">
            {t("orgInvitesTab") || "Invitations"} ({invitations.length})
          </h2>
          <p className="text-[11px] text-slate-500">
            Invitation tokens are hashed server-side and delivered securely via email fragments.
          </p>
        </div>

        {canIssue && (
          <button
            type="button"
            onClick={onOpenInviteModal}
            data-testid="open-invite-modal-btn"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#0F566B] hover:bg-[#167D95] text-white text-xs font-extrabold transition"
          >
            <MailPlus className="w-3.5 h-3.5" />
            <span>{t("orgInviteMemberAction") || "Invite Member"}</span>
          </button>
        )}
      </div>

      {invitations.length === 0 ? (
        <div className="p-8 text-center text-xs text-slate-500">
          No pending invitations in this workspace.
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="bg-slate-50 text-slate-500 font-extrabold uppercase tracking-wider text-[10px] border-b border-slate-100">
                <th className="py-3 px-4">Recipient</th>
                <th className="py-3 px-4">Role</th>
                <th className="py-3 px-4">Resends</th>
                <th className="py-3 px-4">Expires</th>
                <th className="py-3 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {invitations.map((inv) => {
                const actions = evaluateInvitationRowActions({
                  organizationStatus,
                  actorMember,
                  invitation: inv,
                });
                const isBusy = busyInviteId === inv.invite_id;

                return (
                  <tr
                    key={inv.invite_id}
                    data-testid={`invite-row-${inv.invited_email}`}
                    className="hover:bg-slate-50/60 transition"
                  >
                    <td className="py-3 px-4">
                      <div className="font-bold text-slate-900">{inv.invited_email}</div>
                      <div className="text-[10px] text-slate-400">{inv.invite_id}</div>
                    </td>
                    <td className="py-3 px-4">
                      <span className="px-2.5 py-1 rounded-full bg-blue-50 text-[#0F566B] font-extrabold uppercase text-[10px]">
                        {inv.role}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-slate-600 font-semibold">
                      {inv.resend_count} / {inv.max_resends}
                    </td>
                    <td className="py-3 px-4 text-slate-500">
                      {inv.expires_at ? String(inv.expires_at).slice(0, 16).replace("T", " ") : "-"}
                    </td>
                    <td className="py-3 px-4 text-right space-x-2">
                      {actions.canResend && (
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => onResendInvite(inv)}
                          data-testid={`resend-invite-btn-${inv.invite_id}`}
                          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl bg-sky-50 hover:bg-sky-100 text-[#0F566B] font-bold text-[11px] disabled:opacity-50"
                        >
                          <RefreshCw className="w-3 h-3" />
                          <span>Resend</span>
                        </button>
                      )}
                      {actions.canRevoke && (
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => onRevokeInvite(inv)}
                          data-testid={`revoke-invite-btn-${inv.invite_id}`}
                          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl bg-rose-50 hover:bg-rose-100 text-rose-700 font-bold text-[11px] disabled:opacity-50"
                        >
                          <Ban className="w-3 h-3" />
                          <span>Revoke</span>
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
