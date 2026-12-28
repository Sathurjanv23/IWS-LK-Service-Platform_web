import { useState } from "react";
import { Mail, Send, X } from "lucide-react";
import { useLanguage } from "../../context/useLanguage";
import { issueOrganizationInvitation } from "../../services/api";
import {
  TENANT_ROLES,
  buildInviteIssuePayload,
} from "../../utils/organizationHelpers";

export default function InviteMemberModal({ organizationId, onClose, onInvited }) {
  const { t } = useLanguage();
  const [form, setForm] = useState({
    invitedEmail: "",
    role: TENANT_ROLES.MEMBER,
    ttlHours: "72",
  });
  const [submitting, setSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMessage("");
    let payload;
    try {
      payload = buildInviteIssuePayload(form);
    } catch (err) {
      setErrorMessage(err.message);
      return;
    }
    setSubmitting(true);
    try {
      const res = await issueOrganizationInvitation(organizationId, payload);
      if (typeof onInvited === "function") {
        onInvited(res);
      }
      onClose();
    } catch (err) {
      setErrorMessage(err?.message || "Failed to send organization invitation");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="invite-member-title"
        className="w-full max-w-md rounded-3xl bg-white p-6 shadow-2xl border border-slate-200 space-y-4"
      >
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Mail className="w-4 h-4 text-[#0F566B]" />
            <h2 id="invite-member-title" className="text-base font-extrabold text-slate-900">
              {t("orgInviteMemberAction") || "Invite Member"}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close invite modal"
            className="p-1.5 rounded-xl text-slate-400 hover:bg-slate-100 hover:text-slate-700"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {errorMessage && (
          <p role="alert" className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs font-bold text-rose-700">
            {errorMessage}
          </p>
        )}

        <form onSubmit={handleSubmit} className="space-y-3">
          <div>
            <label htmlFor="invite-email" className="block text-xs font-bold text-slate-700 mb-1">
              {t("email") || "Email"}
            </label>
            <input
              id="invite-email"
              type="email"
              required
              value={form.invitedEmail}
              onChange={(e) => setForm((f) => ({ ...f, invitedEmail: e.target.value }))}
              placeholder="colleague@company.lk"
              className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs focus:outline-none focus:ring-2 focus:ring-[#167D95]"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="invite-role" className="block text-xs font-bold text-slate-700 mb-1">
                Role
              </label>
              <select
                id="invite-role"
                value={form.role}
                onChange={(e) => setForm((f) => ({ ...f, role: e.target.value }))}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs bg-white font-bold"
              >
                <option value={TENANT_ROLES.VIEWER}>viewer</option>
                <option value={TENANT_ROLES.MEMBER}>member</option>
                <option value={TENANT_ROLES.ADMIN}>admin</option>
              </select>
            </div>

            <div>
              <label htmlFor="invite-ttl" className="block text-xs font-bold text-slate-700 mb-1">
                Expiry (Hours)
              </label>
              <input
                id="invite-ttl"
                type="number"
                min={1}
                max={720}
                value={form.ttlHours}
                onChange={(e) => setForm((f) => ({ ...f, ttlHours: e.target.value }))}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs focus:outline-none focus:ring-2 focus:ring-[#167D95]"
              />
            </div>
          </div>

          <div className="flex items-center justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl border border-slate-200 text-xs font-bold text-slate-700 hover:bg-slate-100"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              data-testid="submit-org-invite-btn"
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#0F566B] hover:bg-[#167D95] text-white text-xs font-extrabold disabled:opacity-60"
            >
              <Send className="w-3.5 h-3.5" />
              <span>{submitting ? "Sending..." : "Send Invitation"}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
