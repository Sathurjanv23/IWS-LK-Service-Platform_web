import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertTriangle, Building2, CheckCircle2, KeyRound, ShieldCheck, XCircle } from "lucide-react";
import { useAuth } from "../context/useAuth";
import { useLanguage } from "../context/useLanguage";
import {
  acceptOrganizationInvitation,
  listMyOrganizationInvitations,
  rejectOrganizationInvitation,
} from "../services/api";
import {
  buildScrubbedInvitePath,
  extractInviteTokenFromLocation,
} from "../utils/organizationHelpers";

export default function AcceptOrganizationInvite() {
  const navigate = useNavigate();
  const { t } = useLanguage();
  const { refreshOrganizations, selectWorkspace } = useAuth();

  const [capturedToken, setCapturedToken] = useState(() =>
    typeof window !== "undefined" ? extractInviteTokenFromLocation(window.location) : ""
  );
  const [manualToken, setManualToken] = useState("");
  const [pendingInvites, setPendingInvites] = useState([]);
  const [loadingList, setLoadingList] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState({ type: "", message: "" });

  useEffect(() => {
    if (typeof window !== "undefined" && (window.location.hash.includes("token=") || window.location.search.includes("token="))) {
      const scrubbed = buildScrubbedInvitePath(window.location.pathname);
      window.history.replaceState({}, document.title, scrubbed);
    }
  }, []);

  const loadPendingInvites = useCallback(async () => {
    try {
      const res = await listMyOrganizationInvitations({ page: 1, page_size: 25 });
      setPendingInvites(Array.isArray(res?.items) ? res.items : []);
    } catch {
      setPendingInvites([]);
    } finally {
      setLoadingList(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    async function init() {
      if (!active) return;
      await loadPendingInvites();
    }
    void init();
    return () => {
      active = false;
    };
  }, [loadPendingInvites]);

  const effectiveToken = (capturedToken || manualToken).trim();

  const handleAccept = async (e) => {
    if (e) e.preventDefault();
    if (!effectiveToken) {
      setFeedback({ type: "error", message: "Please enter or open a valid invitation token link." });
      return;
    }
    setSubmitting(true);
    setFeedback({ type: "", message: "" });
    try {
      const res = await acceptOrganizationInvitation(effectiveToken);
      setCapturedToken("");
      setManualToken("");
      const joinedOrgId = res?.organization?.organization_id;
      await refreshOrganizations();
      if (joinedOrgId) {
        await selectWorkspace(joinedOrgId);
        navigate(`/organizations/${encodeURIComponent(joinedOrgId)}`, { replace: true });
        return;
      }
      await loadPendingInvites();
      setFeedback({ type: "success", message: "Invitation accepted successfully." });
    } catch (err) {
      setFeedback({ type: "error", message: err?.message || "Unable to accept invitation." });
    } finally {
      setSubmitting(false);
    }
  };

  const handleRejectByToken = async () => {
    if (!effectiveToken) return;
    setSubmitting(true);
    setFeedback({ type: "", message: "" });
    try {
      await rejectOrganizationInvitation({ token: effectiveToken });
      setCapturedToken("");
      setManualToken("");
      await loadPendingInvites();
      setFeedback({ type: "success", message: "Invitation declined." });
    } catch (err) {
      setFeedback({ type: "error", message: err?.message || "Unable to reject invitation." });
    } finally {
      setSubmitting(false);
    }
  };

  const handleRejectRow = async (inv) => {
    setSubmitting(true);
    setFeedback({ type: "", message: "" });
    try {
      await rejectOrganizationInvitation({
        organization_id: inv.organization_id,
        invite_id: inv.invite_id,
      });
      await loadPendingInvites();
      setFeedback({ type: "success", message: "Invitation declined." });
    } catch (err) {
      setFeedback({ type: "error", message: err?.message || "Unable to reject invitation." });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-[calc(100vh-72px)] bg-slate-50 p-4 sm:p-6 lg:p-8">
      <div className="mx-auto max-w-3xl space-y-6">
        <div className="bg-white rounded-3xl border border-slate-200 p-6 shadow-sm space-y-4">
          <div className="flex items-center gap-2.5">
            <div className="w-10 h-10 rounded-2xl bg-sky-50 text-[#0F566B] flex items-center justify-center">
              <Building2 className="w-5 h-5" />
            </div>
            <div>
              <h1 className="text-xl font-extrabold text-slate-900">
                {t("orgAcceptInviteTitle") || "Organization Invitation"}
              </h1>
              <p className="text-xs text-slate-500">
                Confirm your invitation to join a multi-tenant organization workspace.
              </p>
            </div>
          </div>

          {feedback.message && (
            <div
              role={feedback.type === "error" ? "alert" : "status"}
              className={`flex items-center gap-2 p-3.5 rounded-2xl border text-xs font-bold ${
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

          {capturedToken ? (
            <div className="p-4 rounded-2xl bg-sky-50 border border-sky-200 space-y-3">
              <div className="flex items-center gap-2 text-xs font-bold text-[#0F566B]">
                <ShieldCheck className="w-4 h-4" />
                <span>Invitation token loaded securely and scrubbed from the browser URL bar.</span>
              </div>
              <div className="flex flex-wrap items-center gap-2.5">
                <button
                  type="button"
                  disabled={submitting}
                  onClick={() => handleAccept(null)}
                  data-testid="accept-captured-invite-btn"
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#0F566B] hover:bg-[#167D95] text-white text-xs font-extrabold disabled:opacity-60"
                >
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  <span>{t("orgAcceptInviteAction") || "Accept Invitation"}</span>
                </button>
                <button
                  type="button"
                  disabled={submitting}
                  onClick={handleRejectByToken}
                  data-testid="reject-captured-invite-btn"
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl border border-rose-200 text-rose-700 hover:bg-rose-50 text-xs font-bold disabled:opacity-60"
                >
                  <XCircle className="w-3.5 h-3.5" />
                  <span>{t("orgRejectInviteAction") || "Reject Invitation"}</span>
                </button>
              </div>
            </div>
          ) : (
            <form onSubmit={handleAccept} className="space-y-3">
              <label htmlFor="manual-invite-token" className="block text-xs font-bold text-slate-700">
                Paste Invitation Token
              </label>
              <div className="flex flex-col sm:flex-row gap-2.5">
                <div className="relative flex-1">
                  <KeyRound className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                  <input
                    id="manual-invite-token"
                    type="password"
                    value={manualToken}
                    onChange={(e) => setManualToken(e.target.value)}
                    placeholder="Paste secure invitation token"
                    className="w-full pl-9 pr-3 py-2 rounded-xl border border-slate-200 text-xs focus:outline-none focus:ring-2 focus:ring-[#167D95]"
                  />
                </div>
                <button
                  type="submit"
                  disabled={submitting || !manualToken.trim()}
                  data-testid="accept-manual-invite-btn"
                  className="px-4 py-2 rounded-xl bg-[#0F566B] hover:bg-[#167D95] text-white text-xs font-extrabold disabled:opacity-60"
                >
                  {t("orgAcceptInviteAction") || "Accept Invitation"}
                </button>
              </div>
            </form>
          )}
        </div>

        <div className="bg-white rounded-3xl border border-slate-200 p-6 shadow-sm space-y-3">
          <h2 className="text-base font-extrabold text-slate-900">
            My Pending Invitations ({pendingInvites.length})
          </h2>
          {loadingList ? (
            <p className="text-xs text-slate-500">Loading invitations...</p>
          ) : pendingInvites.length === 0 ? (
            <p className="text-xs text-slate-500">You have no pending organization invitations.</p>
          ) : (
            <div className="space-y-2.5">
              {pendingInvites.map((inv) => (
                <div
                  key={inv.invite_id}
                  data-testid={`my-pending-invite-${inv.invite_id}`}
                  className="flex flex-wrap items-center justify-between gap-3 p-4 rounded-2xl border border-slate-100 bg-slate-50"
                >
                  <div>
                    <p className="text-xs font-extrabold text-slate-900">
                      Organization ID: {inv.organization_id}
                    </p>
                    <p className="text-[11px] text-slate-500">
                      Role: <span className="font-bold uppercase">{inv.role}</span> • Expires{" "}
                      {String(inv.expires_at || "").slice(0, 16).replace("T", " ")}
                    </p>
                  </div>
                  <button
                    type="button"
                    disabled={submitting}
                    onClick={() => handleRejectRow(inv)}
                    className="px-3 py-1.5 rounded-xl border border-rose-200 text-rose-700 hover:bg-rose-50 text-xs font-bold"
                  >
                    {t("orgRejectInviteAction") || "Reject Invitation"}
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
