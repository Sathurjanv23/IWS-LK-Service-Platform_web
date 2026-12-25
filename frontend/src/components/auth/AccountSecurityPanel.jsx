import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertCircle,
  CheckCircle2,
  KeyRound,
  Link2,
  LogOut,
  MonitorSmartphone,
  ShieldCheck,
  Trash2,
  Unlink,
} from "lucide-react";
import {
  beginOAuthLink,
  getSecurityActivity,
  listActiveSessions,
  listOAuthLinks,
  logoutAllSessions,
  revokeSession,
  unlinkOAuthProvider,
} from "../../services/api";
import { useLanguage } from "../../context/useLanguage";
import PasskeyManagerPanel from "./PasskeyManagerPanel";
import TotpEnrollmentCard from "./TotpEnrollmentCard";

function formatEventLabel(eventType = "") {
  return String(eventType || "auth_event")
    .replaceAll("_", " ")
    .toLowerCase()
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

function formatDateTime(raw) {
  if (!raw) return "Unknown";
  try {
    return new Date(raw).toLocaleString();
  } catch {
    return String(raw);
  }
}

export default function AccountSecurityPanel({
  profile,
  oauthLinkStatus = "",
  onOpenPasswordModal,
  onToast,
  onError,
  onSignedOutAll,
}) {
  const { t } = useLanguage();
  const [sessions, setSessions] = useState([]);
  const [activity, setActivity] = useState([]);
  const [oauthInfo, setOauthInfo] = useState({ has_password: true, providers: [] });
  const [loading, setLoading] = useState(true);
  const [busyKey, setBusyKey] = useState("");
  const [panelError, setPanelError] = useState("");

  const isPrivilegedRole = ["ADMIN", "SUPER_ADMIN", "SUPPORT_ADMIN", "VERIFICATION_ADMIN"].includes(
    String(profile?.role || "").toUpperCase()
  );

  const loadSecurityData = useCallback(async () => {
    try {
      setLoading(true);
      setPanelError("");
      const [sessRes, actRes, oauthRes] = await Promise.all([
        listActiveSessions().catch(() => ({ sessions: [] })),
        getSecurityActivity(15).catch(() => ({ events: [] })),
        listOAuthLinks().catch(() => ({ has_password: true, providers: [] })),
      ]);
      setSessions(Array.isArray(sessRes?.sessions) ? sessRes.sessions : []);
      setActivity(Array.isArray(actRes?.events) ? actRes.events : []);
      setOauthInfo({
        has_password: Boolean(oauthRes?.has_password ?? true),
        providers: Array.isArray(oauthRes?.providers) ? oauthRes.providers : [],
      });
    } catch (err) {
      setPanelError(err?.message || "Failed to load account security details.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => {
      void loadSecurityData();
    }, 0);
    return () => clearTimeout(timer);
  }, [loadSecurityData]);

  const handleRevokeSession = async (sessionId) => {
    try {
      setBusyKey(`revoke-${sessionId}`);
      await revokeSession(sessionId);
      setSessions((prev) => prev.filter((item) => item.session_id !== sessionId));
      onToast?.(t("sessionRevokedNotice") || "Device session signed out.");
      await loadSecurityData();
    } catch (err) {
      const msg = err?.message || "Could not revoke device session.";
      setPanelError(msg);
      onError?.(msg);
    } finally {
      setBusyKey("");
    }
  };

  const handleSignOutDevices = async (keepCurrent) => {
    try {
      setBusyKey(keepCurrent ? "logout-others" : "logout-all");
      await logoutAllSessions(keepCurrent);
      if (!keepCurrent) {
        onSignedOutAll?.();
        return;
      }
      onToast?.(t("otherSessionsSignedOut") || "Signed out all other devices.");
      await loadSecurityData();
    } catch (err) {
      const msg = err?.message || "Failed to update sessions.";
      setPanelError(msg);
      onError?.(msg);
    } finally {
      setBusyKey("");
    }
  };

  const handleBeginGoogleLink = async () => {
    try {
      setBusyKey("oauth-link");
      const res = await beginOAuthLink();
      if (res?.url) {
        window.location.assign(res.url);
      }
    } catch (err) {
      const msg = err?.message || "Could not initiate Google account linking.";
      setPanelError(msg);
      onError?.(msg);
      setBusyKey("");
    }
  };

  const handleUnlinkGoogle = async () => {
    try {
      setBusyKey("oauth-unlink");
      await unlinkOAuthProvider("google");
      onToast?.(t("googleUnlinkedNotice") || "Google account unlinked.");
      await loadSecurityData();
    } catch (err) {
      const msg = err?.message || "Could not unlink Google account.";
      setPanelError(msg);
      onError?.(msg);
    } finally {
      setBusyKey("");
    }
  };

  const googleLink = oauthInfo.providers.find((item) => item.provider === "google");

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-3xl p-6 sm:p-8 border border-slate-200/80 shadow-sm space-y-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="text-lg sm:text-xl font-extrabold text-slate-900">
              {t("securitySettingsTitle") || "Account Security"}
            </h2>
            <p className="text-xs text-slate-500 font-medium mt-0.5">
              {t("securitySettingsSubtitle") ||
                "Manage your password, multi-factor authentication, passkeys, linked logins, and active sessions."}
            </p>
          </div>
          <span className="inline-flex items-center gap-1.5 px-3 py-1 bg-emerald-100 text-emerald-800 text-[11px] font-extrabold rounded-lg">
            <ShieldCheck className="w-3.5 h-3.5" />
            <span>{t("emailVerifiedBadge") || "Email Verified"}</span>
          </span>
        </div>

        {oauthLinkStatus === "success" && (
          <div className="flex items-center gap-2 p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-bold">
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span>{t("oauthLinkedSuccess") || "Google account linked successfully."}</span>
          </div>
        )}

        {oauthLinkStatus === "conflict" && (
          <div className="flex items-center gap-2 p-3 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-xs font-bold">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>
              {t("oauthLinkConflictNotice") ||
                "This Google account is already linked to a different IWS.LK account."}
            </span>
          </div>
        )}

        {panelError && (
          <div className="flex items-center gap-2 p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs font-bold">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{panelError}</span>
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="p-4 rounded-2xl border border-slate-200 flex items-center justify-between gap-3">
            <div className="space-y-0.5">
              <h3 className="text-xs font-extrabold text-slate-800 flex items-center gap-1.5">
                <KeyRound className="w-3.5 h-3.5 text-[#0F566B]" />
                <span>{t("passwordLabel") || "Password"}</span>
              </h3>
              <p className="text-[11px] text-slate-500">
                {oauthInfo.has_password
                  ? t("passwordConfiguredHint") || "Protected with Argon2id hashing and reuse detection."
                  : t("passwordNotSetHint") || "No local password set yet. Add one or use passkey/MFA."}
              </p>
            </div>
            <button
              type="button"
              onClick={onOpenPasswordModal}
              className="px-4 py-2 bg-slate-900 hover:bg-slate-800 text-white text-xs font-bold rounded-xl transition shrink-0"
            >
              {t("changePasswordBtn") || "Change Password"}
            </button>
          </div>

          <div className="p-4 rounded-2xl border border-slate-200 flex items-center justify-between gap-3">
            <div className="space-y-0.5 min-w-0">
              <h3 className="text-xs font-extrabold text-slate-800 flex items-center gap-1.5">
                <Link2 className="w-3.5 h-3.5 text-[#0F566B]" />
                <span>{t("linkedAccounts") || "Linked Sign-In Accounts"}</span>
              </h3>
              <p className="text-[11px] text-slate-500 truncate">
                {googleLink
                  ? `Google (${googleLink.email || profile?.email || ""})`
                  : profile?.email || ""}
              </p>
            </div>

            {!isPrivilegedRole && (
              googleLink ? (
                <button
                  type="button"
                  disabled={busyKey === "oauth-unlink"}
                  onClick={handleUnlinkGoogle}
                  className="inline-flex items-center gap-1.5 px-3 py-2 border border-rose-200 text-rose-700 hover:bg-rose-50 text-xs font-bold rounded-xl transition disabled:opacity-50 shrink-0"
                >
                  <Unlink className="w-3.5 h-3.5" />
                  <span>{t("unlinkGoogle") || "Unlink Google"}</span>
                </button>
              ) : (
                <button
                  type="button"
                  disabled={busyKey === "oauth-link"}
                  onClick={handleBeginGoogleLink}
                  className="inline-flex items-center gap-1.5 px-3 py-2 border border-slate-200 text-slate-700 hover:bg-slate-50 text-xs font-bold rounded-xl transition disabled:opacity-50 shrink-0"
                >
                  <Link2 className="w-3.5 h-3.5" />
                  <span>{t("linkGoogle") || "Link Google"}</span>
                </button>
              )
            )}
          </div>
        </div>
      </div>

      {/* Multi-Factor Authentication & Passkeys */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <TotpEnrollmentCard onToast={onToast} />
        <PasskeyManagerPanel onToast={onToast} />
      </div>

      {/* Active Device Sessions */}
      <div className="bg-white rounded-3xl p-6 sm:p-8 border border-slate-200/80 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="p-2 rounded-xl bg-sky-50 text-[#0F566B]">
              <MonitorSmartphone className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-base font-extrabold text-slate-900">
                {t("activeSessions") || "Active Device Sessions"}
              </h3>
              <p className="text-xs text-slate-500 font-medium">
                {t("activeSessionsSubtitle") || "Review signed-in browsers and remotely revoke unfamiliar sessions."}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={busyKey === "logout-others" || loading}
              onClick={() => handleSignOutDevices(true)}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-slate-200 text-slate-700 hover:bg-slate-50 text-xs font-bold transition disabled:opacity-50"
            >
              <LogOut className="w-3.5 h-3.5" />
              <span>{t("signOutOtherDevices") || "Sign Out Other Devices"}</span>
            </button>
            <button
              type="button"
              disabled={busyKey === "logout-all" || loading}
              onClick={() => handleSignOutDevices(false)}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-rose-600 hover:bg-rose-700 text-white text-xs font-bold transition disabled:opacity-50"
            >
              <LogOut className="w-3.5 h-3.5" />
              <span>{t("signOutAllDevices") || "Sign Out All Devices"}</span>
            </button>
          </div>
        </div>

        {loading ? (
          <p className="text-xs text-slate-400 font-medium">Loading active device sessions...</p>
        ) : sessions.length === 0 ? (
          <p className="text-xs text-slate-400 font-medium">No active device sessions found.</p>
        ) : (
          <div className="space-y-2.5">
            {sessions.map((sess) => (
              <div
                key={sess.session_id}
                className="p-3.5 rounded-2xl border border-slate-200 flex flex-wrap items-center justify-between gap-3"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs font-extrabold text-slate-900">
                      {sess.device_label || "Browser Session"}
                    </span>
                    {sess.is_current && (
                      <span className="px-2 py-0.5 rounded-md bg-emerald-100 text-emerald-800 text-[10px] font-extrabold">
                        {t("currentDeviceBadge") || "Current Device"}
                      </span>
                    )}
                    {Array.isArray(sess.amr) &&
                      sess.amr.map((method) => (
                        <span
                          key={method}
                          className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-600 text-[10px] font-bold uppercase"
                        >
                          {method}
                        </span>
                      ))}
                  </div>
                  <p className="text-[11px] text-slate-500">
                    Network: <span className="font-mono">{sess.ip_prefix || "unknown"}</span> • Last active:{" "}
                    {formatDateTime(sess.last_seen_at)}
                  </p>
                </div>

                {!sess.is_current && (
                  <button
                    type="button"
                    disabled={busyKey === `revoke-${sess.session_id}`}
                    onClick={() => handleRevokeSession(sess.session_id)}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl border border-rose-200 text-rose-700 hover:bg-rose-50 text-[11px] font-bold transition disabled:opacity-50"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                    <span>{t("revokeSession") || "Revoke"}</span>
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Recent Security Activity */}
      <div className="bg-white rounded-3xl p-6 sm:p-8 border border-slate-200/80 shadow-sm space-y-4">
        <div className="flex items-center gap-2.5">
          <div className="p-2 rounded-xl bg-slate-100 text-slate-700">
            <Activity className="w-5 h-5" />
          </div>
          <div>
            <h3 className="text-base font-extrabold text-slate-900">
              {t("securityActivity") || "Recent Security Activity"}
            </h3>
            <p className="text-xs text-slate-500 font-medium">
              {t("securityActivitySubtitle") || "Audit timeline of sign-ins, factor changes, and revocations."}
            </p>
          </div>
        </div>

        {loading ? (
          <p className="text-xs text-slate-400 font-medium">Loading security audit trail...</p>
        ) : activity.length === 0 ? (
          <p className="text-xs text-slate-400 font-medium">No recent security events recorded yet.</p>
        ) : (
          <div className="divide-y divide-slate-100">
            {activity.map((ev) => (
              <div key={ev.event_id} className="py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs">
                <div>
                  <span className="font-bold text-slate-800">{formatEventLabel(ev.event_type)}</span>
                  <span className="text-slate-400 mx-1.5">•</span>
                  <span className="text-slate-500">{ev.device_label || "Unknown Device"}</span>
                  {ev.ip_prefix && (
                    <span className="text-slate-400 font-mono ml-1.5">({ev.ip_prefix})</span>
                  )}
                </div>
                <div className="flex items-center gap-2">
                  <span
                    className={`px-2 py-0.5 rounded-md text-[10px] font-extrabold uppercase ${
                      ev.outcome === "success"
                        ? "bg-emerald-100 text-emerald-800"
                        : ev.outcome === "blocked"
                        ? "bg-amber-100 text-amber-800"
                        : "bg-rose-100 text-rose-800"
                    }`}
                  >
                    {ev.outcome}
                  </span>
                  <span className="text-[11px] text-slate-400">{formatDateTime(ev.created_at)}</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
