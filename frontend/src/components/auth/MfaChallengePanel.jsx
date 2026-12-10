import { useState } from "react";
import { ShieldCheck, KeyRound, Fingerprint, ArrowLeft, AlertCircle } from "lucide-react";
import { beginPasskeyLogin, completePasskeyLogin, verifyMfaChallenge } from "../../services/api";
import {
  isWebAuthnSupported,
  prepareRequestOptions,
  serializeAuthenticationCredential,
} from "../../services/webauthnBrowser";

export default function MfaChallengePanel({ mfaChallenge, onAuthenticated, onCancel, dark = false }) {
  const methods = Array.isArray(mfaChallenge?.methods) ? mfaChallenge.methods : ["totp", "recovery"];
  const supportsPasskey = methods.includes("passkey") && isWebAuthnSupported();

  const [mode, setMode] = useState(methods.includes("totp") ? "totp" : "recovery");
  const [code, setCode] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [passkeyLoading, setPasskeyLoading] = useState(false);
  const [error, setError] = useState("");

  const handleVerifyCode = async (e) => {
    e.preventDefault();
    setError("");
    const cleaned = code.trim();
    if (!cleaned) {
      setError(mode === "totp" ? "Enter your 6-digit authenticator code." : "Enter a single-use recovery code.");
      return;
    }

    try {
      setSubmitting(true);
      const res = await verifyMfaChallenge({
        mfa_token: mfaChallenge.mfaToken,
        code: cleaned,
        method: mode,
      });
      await onAuthenticated(res);
    } catch (err) {
      setError(err.message || "Invalid MFA verification code.");
    } finally {
      setSubmitting(false);
    }
  };

  const handlePasskeyStepUp = async () => {
    setError("");
    try {
      setPasskeyLoading(true);
      const opts = await beginPasskeyLogin({ mfa_token: mfaChallenge.mfaToken });
      const credential = await navigator.credentials.get({
        publicKey: prepareRequestOptions(opts.options),
      });
      if (!credential) {
        throw new Error("Passkey verification was cancelled.");
      }
      const res = await completePasskeyLogin({
        challenge_token: opts.challenge_token,
        credential: serializeAuthenticationCredential(credential),
        mfa_token: mfaChallenge.mfaToken,
      });
      await onAuthenticated(res);
    } catch (err) {
      if (err?.name === "AbortError" || err?.name === "NotAllowedError") {
        setError("Passkey verification prompt was dismissed.");
      } else {
        setError(err.message || "Passkey verification failed.");
      }
    } finally {
      setPasskeyLoading(false);
    }
  };

  const cardText = dark ? "text-slate-900" : "text-slate-900";

  return (
    <div className={`space-y-4 text-xs ${cardText}`} data-testid="mfa-challenge-panel">
      <div className="p-3.5 rounded-2xl bg-sky-50 border border-sky-200 text-sky-900 flex items-start gap-2.5">
        <ShieldCheck className="w-4 h-4 text-[#0F566B] flex-shrink-0 mt-0.5" />
        <div>
          <p className="font-extrabold">Two-Factor Verification Required</p>
          <p className="text-[11px] text-slate-600 mt-0.5">
            Verify your identity using your authenticator app{supportsPasskey ? ", passkey," : ""} or recovery code.
          </p>
        </div>
      </div>

      {error && (
        <div role="alert" className="p-3 rounded-2xl bg-rose-50 border border-rose-200 text-rose-800 font-semibold flex items-center gap-2">
          <AlertCircle className="w-4 h-4 text-rose-600 flex-shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <div className="grid grid-cols-2 gap-2">
        <button
          type="button"
          onClick={() => {
            setMode("totp");
            setCode("");
            setError("");
          }}
          className={`py-2 px-3 rounded-xl font-bold border transition ${
            mode === "totp"
              ? "bg-[#0F566B] text-white border-[#0F566B]"
              : "bg-slate-50 text-slate-700 border-slate-200 hover:bg-slate-100"
          }`}
        >
          Authenticator Code
        </button>
        <button
          type="button"
          onClick={() => {
            setMode("recovery");
            setCode("");
            setError("");
          }}
          className={`py-2 px-3 rounded-xl font-bold border transition ${
            mode === "recovery"
              ? "bg-[#0F566B] text-white border-[#0F566B]"
              : "bg-slate-50 text-slate-700 border-slate-200 hover:bg-slate-100"
          }`}
        >
          Recovery Code
        </button>
      </div>

      <form onSubmit={handleVerifyCode} className="space-y-3">
        <div>
          <label htmlFor="mfa-code-input" className="block font-bold text-slate-700 mb-1">
            {mode === "totp" ? "6-Digit Authenticator Code" : "Backup Recovery Code"}
          </label>
          <div className="relative">
            <KeyRound className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              id="mfa-code-input"
              type="text"
              autoComplete="one-time-code"
              inputMode={mode === "totp" ? "numeric" : "text"}
              value={code}
              onChange={(e) => setCode(e.target.value)}
              placeholder={mode === "totp" ? "123456" : "XXXX-XXXX-XXXX"}
              className="w-full pl-10 pr-3.5 py-3 rounded-2xl border border-slate-200 font-mono text-sm font-bold tracking-wider outline-none focus:border-[#0F566B] focus:ring-2 focus:ring-[#0F566B]/15"
              required
            />
          </div>
        </div>

        <button
          type="submit"
          disabled={submitting || passkeyLoading}
          className="w-full py-3 px-4 bg-[#0F566B] hover:bg-[#0c4454] text-white font-extrabold rounded-2xl transition disabled:opacity-50"
        >
          {submitting ? "Verifying..." : "Verify & Continue"}
        </button>
      </form>

      {supportsPasskey && (
        <button
          type="button"
          onClick={handlePasskeyStepUp}
          disabled={passkeyLoading || submitting}
          className="w-full py-2.5 px-4 border border-slate-200 bg-slate-50 hover:bg-slate-100 text-slate-800 font-bold rounded-2xl flex items-center justify-center gap-2 transition disabled:opacity-50"
        >
          <Fingerprint className="w-4 h-4 text-[#0F566B]" />
          <span>{passkeyLoading ? "Waiting for Passkey..." : "Verify Using Passkey"}</span>
        </button>
      )}

      <button
        type="button"
        onClick={onCancel}
        className="w-full py-2 text-slate-500 hover:text-slate-800 font-bold flex items-center justify-center gap-1.5"
      >
        <ArrowLeft className="w-3.5 h-3.5" />
        <span>Use a different account</span>
      </button>
    </div>
  );
}
