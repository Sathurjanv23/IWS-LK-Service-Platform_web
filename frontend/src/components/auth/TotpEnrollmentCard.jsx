import { useCallback, useEffect, useState } from "react";
import { ShieldCheck, KeyRound, Copy, RefreshCw, AlertCircle, CheckCircle2 } from "lucide-react";
import {
  disableMfa,
  enableTotpMfa,
  getMfaStatus,
  regenerateRecoveryCodes,
  setupTotpMfa,
} from "../../services/api";

export default function TotpEnrollmentCard({ onToast }) {
  const [mfaStatus, setMfaStatus] = useState(null);
  const [loading, setLoading] = useState(true);
  const [setupData, setSetupData] = useState(null);
  const [totpCode, setTotpCode] = useState("");
  const [recoveryCodes, setRecoveryCodes] = useState([]);
  const [stepUpPassword, setStepUpPassword] = useState("");
  const [stepUpCode, setStepUpCode] = useState("");
  const [actionMode, setActionMode] = useState(null); // null | 'disable' | 'regenerate'
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const loadStatus = useCallback(async () => {
    try {
      setLoading(true);
      const data = await getMfaStatus();
      setMfaStatus(data);
    } catch (err) {
      setError(err.message || "Unable to load MFA status.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => {
      void loadStatus();
    }, 0);
    return () => clearTimeout(timer);
  }, [loadStatus]);

  const handleStartSetup = async () => {
    setError("");
    setRecoveryCodes([]);
    try {
      setSubmitting(true);
      const data = await setupTotpMfa();
      setSetupData(data);
    } catch (err) {
      setError(err.message || "Could not start authenticator setup.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleConfirmSetup = async (e) => {
    e.preventDefault();
    setError("");
    try {
      setSubmitting(true);
      const res = await enableTotpMfa(totpCode.trim());
      setRecoveryCodes(Array.isArray(res.recovery_codes) ? res.recovery_codes : []);
      setSetupData(null);
      setTotpCode("");
      await loadStatus();
      if (onToast) onToast(res.message || "Two-factor authentication enabled.");
    } catch (err) {
      setError(err.message || "Verification code did not match.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleStepUpSubmit = async (e) => {
    e.preventDefault();
    setError("");
    const payload = {
      ...(stepUpPassword ? { current_password: stepUpPassword } : {}),
      ...(stepUpCode ? { code: stepUpCode.trim() } : {}),
    };

    try {
      setSubmitting(true);
      if (actionMode === "disable") {
        const res = await disableMfa(payload);
        setRecoveryCodes([]);
        setActionMode(null);
        setStepUpPassword("");
        setStepUpCode("");
        await loadStatus();
        if (onToast) onToast(res.message || "MFA disabled.");
      } else if (actionMode === "regenerate") {
        const res = await regenerateRecoveryCodes(payload);
        setRecoveryCodes(Array.isArray(res.recovery_codes) ? res.recovery_codes : []);
        setActionMode(null);
        setStepUpPassword("");
        setStepUpCode("");
        await loadStatus();
        if (onToast) onToast(res.message || "New recovery codes generated.");
      }
    } catch (err) {
      setError(err.message || "Step-up verification failed.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleCopyRecoveryCodes = async () => {
    if (!recoveryCodes.length || typeof navigator === "undefined" || !navigator.clipboard) return;
    try {
      await navigator.clipboard.writeText(recoveryCodes.join("\n"));
      if (onToast) onToast("Recovery codes copied to clipboard.");
    } catch {
      setError("Could not copy recovery codes automatically.");
    }
  };

  return (
    <div className="p-5 rounded-2xl border border-slate-200 space-y-4 bg-white">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-start gap-3">
          <div className="w-9 h-9 rounded-xl bg-sky-50 border border-sky-100 flex items-center justify-center">
            <ShieldCheck className="w-5 h-5 text-[#0F566B]" />
          </div>
          <div>
            <h3 className="text-xs sm:text-sm font-extrabold text-slate-900">
              Two-Factor Authentication (TOTP)
            </h3>
            <p className="text-[11px] text-slate-500">
              Protect your account with an authenticator app and single-use backup codes.
            </p>
          </div>
        </div>

        {!loading && mfaStatus && (
          <span
            className={`px-3 py-1 rounded-lg text-[11px] font-extrabold ${
              mfaStatus.enabled
                ? "bg-emerald-100 text-emerald-800"
                : "bg-slate-100 text-slate-600"
            }`}
          >
            {mfaStatus.enabled ? "Enabled" : "Not Enabled"}
          </span>
        )}
      </div>

      {error && (
        <div role="alert" className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs font-semibold flex items-center gap-2">
          <AlertCircle className="w-4 h-4 text-rose-600 flex-shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {recoveryCodes.length > 0 && (
        <div className="p-4 rounded-2xl bg-amber-50 border border-amber-200 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-amber-900 text-xs font-extrabold">
              <CheckCircle2 className="w-4 h-4 text-emerald-600" />
              <span>Save Your Single-Use Recovery Codes</span>
            </div>
            <button
              type="button"
              onClick={handleCopyRecoveryCodes}
              className="px-2.5 py-1 rounded-lg bg-white border border-amber-300 text-amber-900 text-[11px] font-bold flex items-center gap-1 hover:bg-amber-100"
            >
              <Copy className="w-3 h-3" />
              <span>Copy All</span>
            </button>
          </div>
          <p className="text-[11px] text-amber-800">
            Each code works once and is never shown again after leaving this page.
          </p>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
            {recoveryCodes.map((code) => (
              <code
                key={code}
                className="px-2.5 py-1.5 rounded-lg bg-white border border-amber-200 text-center font-mono text-[11px] font-bold text-slate-800"
              >
                {code}
              </code>
            ))}
          </div>
        </div>
      )}

      {!loading && !mfaStatus?.enabled && !setupData && (
        <button
          type="button"
          onClick={handleStartSetup}
          disabled={submitting}
          className="px-4 py-2 bg-[#0F566B] hover:bg-[#0c4454] text-white text-xs font-bold rounded-xl transition disabled:opacity-50"
        >
          {submitting ? "Preparing QR Code..." : "Set Up Authenticator App"}
        </button>
      )}

      {setupData && (
        <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200 space-y-4">
          <div className="flex flex-col sm:flex-row gap-4 items-center">
            {setupData.qr_svg && (
              <img
                src={`data:image/svg+xml;utf8,${encodeURIComponent(setupData.qr_svg)}`}
                alt="Authenticator Setup QR Code"
                className="w-36 h-36 rounded-xl bg-white p-2 border border-slate-200 flex-shrink-0"
              />
            )}
            <div className="space-y-2 text-xs">
              <p className="font-bold text-slate-800">
                1. Scan the QR code with Google Authenticator, Authy, or 1Password.
              </p>
              <p className="text-slate-600">
                Or enter this manual setup key:
              </p>
              <code className="block px-3 py-2 rounded-xl bg-white border border-slate-200 font-mono text-[11px] font-bold text-slate-800 break-all">
                {setupData.manual_entry}
              </code>
            </div>
          </div>

          <form onSubmit={handleConfirmSetup} className="flex flex-col sm:flex-row gap-2">
            <input
              type="text"
              inputMode="numeric"
              maxLength={6}
              value={totpCode}
              onChange={(e) => setTotpCode(e.target.value.replace(/\D/g, ""))}
              placeholder="Enter 6-digit code"
              className="flex-1 px-3.5 py-2.5 rounded-xl border border-slate-200 bg-white font-mono text-xs font-bold outline-none focus:border-[#0F566B]"
              required
            />
            <button
              type="submit"
              disabled={submitting || totpCode.trim().length !== 6}
              className="px-4 py-2.5 bg-[#0F566B] text-white text-xs font-bold rounded-xl disabled:opacity-50"
            >
              {submitting ? "Activating..." : "Confirm & Enable MFA"}
            </button>
            <button
              type="button"
              onClick={() => {
                setSetupData(null);
                setTotpCode("");
              }}
              className="px-3 py-2.5 bg-white border border-slate-200 text-slate-600 text-xs font-bold rounded-xl"
            >
              Cancel
            </button>
          </form>
        </div>
      )}

      {!loading && mfaStatus?.enabled && (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-600">
            <span>
              Remaining recovery codes:{" "}
              <strong className="text-slate-900">{mfaStatus.recovery_codes_remaining ?? 0}</strong>
            </span>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => {
                  setActionMode("regenerate");
                  setError("");
                }}
                className="px-3 py-1.5 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-800 text-xs font-bold flex items-center gap-1"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                <span>Regenerate Codes</span>
              </button>
              <button
                type="button"
                onClick={() => {
                  setActionMode("disable");
                  setError("");
                }}
                className="px-3 py-1.5 rounded-xl bg-rose-50 hover:bg-rose-100 border border-rose-200 text-rose-800 text-xs font-bold"
              >
                Disable MFA
              </button>
            </div>
          </div>

          {actionMode && (
            <form onSubmit={handleStepUpSubmit} className="p-4 rounded-2xl bg-slate-50 border border-slate-200 space-y-3 text-xs">
              <div className="flex items-center gap-1.5 font-extrabold text-slate-800">
                <KeyRound className="w-4 h-4 text-[#0F566B]" />
                <span>
                  {actionMode === "disable"
                    ? "Confirm identity to disable Two-Factor Authentication"
                    : "Confirm identity to issue new recovery codes"}
                </span>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                <input
                  type="password"
                  value={stepUpPassword}
                  onChange={(e) => setStepUpPassword(e.target.value)}
                  placeholder="Current password (if set)"
                  className="px-3 py-2 rounded-xl border border-slate-200 bg-white font-semibold"
                />
                <input
                  type="text"
                  inputMode="numeric"
                  value={stepUpCode}
                  onChange={(e) => setStepUpCode(e.target.value)}
                  placeholder="Or 6-digit TOTP code"
                  className="px-3 py-2 rounded-xl border border-slate-200 bg-white font-mono font-bold"
                />
              </div>
              <div className="flex gap-2">
                <button
                  type="submit"
                  disabled={submitting}
                  className="px-4 py-2 bg-[#0F566B] text-white font-bold rounded-xl disabled:opacity-50"
                >
                  {submitting ? "Processing..." : "Confirm"}
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setActionMode(null);
                    setStepUpPassword("");
                    setStepUpCode("");
                  }}
                  className="px-3 py-2 bg-white border border-slate-200 text-slate-600 font-bold rounded-xl"
                >
                  Cancel
                </button>
              </div>
            </form>
          )}
        </div>
      )}
    </div>
  );
}
