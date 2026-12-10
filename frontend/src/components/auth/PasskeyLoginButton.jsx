import { useState } from "react";
import { Fingerprint } from "lucide-react";
import { beginPasskeyLogin, completePasskeyLogin } from "../../services/api";
import {
  isWebAuthnSupported,
  prepareRequestOptions,
  serializeAuthenticationCredential,
} from "../../services/webauthnBrowser";

export default function PasskeyLoginButton({ email = "", label = "Sign in with Passkey", onSuccess, onError }) {
  const [loading, setLoading] = useState(false);
  const supported = isWebAuthnSupported();

  const handlePasskeySignIn = async () => {
    if (!supported) {
      if (onError) onError("Passkeys are not supported by this browser.");
      return;
    }

    try {
      setLoading(true);
      const cleanedEmail = String(email || "").trim().toLowerCase();
      const opts = await beginPasskeyLogin(cleanedEmail ? { email: cleanedEmail } : {});
      const credential = await navigator.credentials.get({
        publicKey: prepareRequestOptions(opts.options),
      });
      if (!credential) {
        throw new Error("Passkey selection cancelled.");
      }
      const res = await completePasskeyLogin({
        challenge_token: opts.challenge_token,
        credential: serializeAuthenticationCredential(credential),
      });
      await onSuccess(res);
    } catch (err) {
      if (err?.name === "AbortError" || err?.name === "NotAllowedError") {
        if (onError) onError("Passkey sign-in prompt was cancelled.");
      } else if (onError) {
        onError(err.message || "Passkey authentication failed.");
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <button
      type="button"
      onClick={handlePasskeySignIn}
      disabled={loading || !supported}
      title={supported ? label : "WebAuthn passkeys are unavailable in this browser"}
      className="w-full py-3 px-4 border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 font-bold rounded-2xl flex items-center justify-center gap-2 transition disabled:opacity-50"
    >
      <Fingerprint className="w-4 h-4 text-[#0F566B]" />
      <span>{loading ? "Authenticating..." : label}</span>
    </button>
  );
}
