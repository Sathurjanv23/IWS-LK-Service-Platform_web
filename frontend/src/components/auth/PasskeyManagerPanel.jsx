import { useCallback, useEffect, useState } from "react";
import { Fingerprint, Plus, Trash2, Edit3, AlertCircle, Check } from "lucide-react";
import {
  beginPasskeyRegistration,
  completePasskeyRegistration,
  deletePasskey,
  listPasskeys,
  renamePasskey,
} from "../../services/api";
import {
  isWebAuthnSupported,
  prepareCreationOptions,
  serializeRegistrationCredential,
} from "../../services/webauthnBrowser";

export default function PasskeyManagerPanel({ onToast }) {
  const [passkeys, setPasskeys] = useState([]);
  const [loading, setLoading] = useState(true);
  const [registering, setRegistering] = useState(false);
  const [deviceName, setDeviceName] = useState("");
  const [editingId, setEditingId] = useState(null);
  const [editName, setEditName] = useState("");
  const [error, setError] = useState("");

  const supported = isWebAuthnSupported();

  const loadPasskeys = useCallback(async () => {
    try {
      setLoading(true);
      const data = await listPasskeys();
      setPasskeys(Array.isArray(data?.passkeys) ? data.passkeys : []);
    } catch (err) {
      setError(err.message || "Failed to load registered passkeys.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => {
      void loadPasskeys();
    }, 0);
    return () => clearTimeout(timer);
  }, [loadPasskeys]);

  const handleRegisterPasskey = async (e) => {
    e.preventDefault();
    setError("");
    if (!supported) {
      setError("WebAuthn passkeys are not supported in this browser.");
      return;
    }

    try {
      setRegistering(true);
      const cleanName = deviceName.trim() || "My Device Passkey";
      const opts = await beginPasskeyRegistration(cleanName);
      const created = await navigator.credentials.create({
        publicKey: prepareCreationOptions(opts.options),
      });
      if (!created) {
        throw new Error("Passkey creation was cancelled.");
      }
      const verified = await completePasskeyRegistration({
        challenge_token: opts.challenge_token,
        credential: serializeRegistrationCredential(created),
        device_name: cleanName,
      });
      setDeviceName("");
      await loadPasskeys();
      if (onToast) onToast(verified.message || "Passkey added to your account.");
    } catch (err) {
      if (err?.name === "AbortError" || err?.name === "NotAllowedError") {
        setError("Passkey registration prompt was cancelled.");
      } else {
        setError(err.message || "Could not register passkey.");
      }
    } finally {
      setRegistering(false);
    }
  };

  const handleRename = async (credentialId) => {
    const clean = editName.trim();
    if (!clean) return;
    setError("");
    try {
      const res = await renamePasskey(credentialId, clean);
      setEditingId(null);
      setEditName("");
      await loadPasskeys();
      if (onToast) onToast(res.message || "Passkey renamed.");
    } catch (err) {
      setError(err.message || "Failed to rename passkey.");
    }
  };

  const handleDelete = async (credentialId) => {
    setError("");
    try {
      const res = await deletePasskey(credentialId);
      await loadPasskeys();
      if (onToast) onToast(res.message || "Passkey removed.");
    } catch (err) {
      setError(err.message || "Cannot remove passkey.");
    }
  };

  return (
    <div className="p-5 rounded-2xl border border-slate-200 space-y-4 bg-white">
      <div className="flex items-start gap-3">
        <div className="w-9 h-9 rounded-xl bg-teal-50 border border-teal-100 flex items-center justify-center">
          <Fingerprint className="w-5 h-5 text-[#0F566B]" />
        </div>
        <div>
          <h3 className="text-xs sm:text-sm font-extrabold text-slate-900">
            Passkeys & Hardware Security Keys
          </h3>
          <p className="text-[11px] text-slate-500">
            Sign in rapidly with Touch ID, Face ID, Windows Hello, or a FIDO2 security key.
          </p>
        </div>
      </div>

      {error && (
        <div role="alert" className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs font-semibold flex items-center gap-2">
          <AlertCircle className="w-4 h-4 text-rose-600 flex-shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <form onSubmit={handleRegisterPasskey} className="flex flex-col sm:flex-row gap-2 text-xs">
        <input
          type="text"
          value={deviceName}
          onChange={(e) => setDeviceName(e.target.value)}
          placeholder="Label (e.g. Pixel 9, Work Laptop)"
          maxLength={80}
          className="flex-1 px-3.5 py-2.5 rounded-xl border border-slate-200 font-semibold outline-none focus:border-[#0F566B]"
        />
        <button
          type="submit"
          disabled={registering || !supported}
          className="px-4 py-2.5 bg-[#0F566B] hover:bg-[#0c4454] text-white font-bold rounded-xl flex items-center justify-center gap-1.5 disabled:opacity-50"
        >
          <Plus className="w-4 h-4" />
          <span>{registering ? "Waiting for Device..." : "Add Passkey"}</span>
        </button>
      </form>

      {loading ? (
        <p className="text-xs text-slate-400">Loading registered passkeys...</p>
      ) : passkeys.length === 0 ? (
        <p className="text-xs text-slate-400">No passkeys registered yet.</p>
      ) : (
        <div className="space-y-2">
          {passkeys.map((item) => (
            <div
              key={item.credential_id}
              className="p-3 rounded-xl border border-slate-200 bg-slate-50 flex flex-wrap items-center justify-between gap-2 text-xs"
            >
              <div className="space-y-0.5 min-w-0">
                {editingId === item.credential_id ? (
                  <div className="flex items-center gap-1.5">
                    <input
                      type="text"
                      value={editName}
                      onChange={(e) => setEditName(e.target.value)}
                      maxLength={80}
                      className="px-2.5 py-1 rounded-lg border border-slate-300 bg-white font-bold text-xs"
                    />
                    <button
                      type="button"
                      onClick={() => handleRename(item.credential_id)}
                      className="p-1.5 rounded-lg bg-[#0F566B] text-white"
                      aria-label="Save passkey name"
                    >
                      <Check className="w-3.5 h-3.5" />
                    </button>
                  </div>
                ) : (
                  <p className="font-extrabold text-slate-800 truncate">{item.device_name}</p>
                )}
                <p className="text-[11px] text-slate-500">
                  {item.backup_eligible ? "Synced / Multi-device" : "Hardware-bound"} • Added{" "}
                  {new Date(item.created_at).toLocaleDateString()}
                </p>
              </div>

              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => {
                    setEditingId(item.credential_id);
                    setEditName(item.device_name);
                  }}
                  className="p-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-100 text-slate-600"
                  aria-label="Rename passkey"
                >
                  <Edit3 className="w-3.5 h-3.5" />
                </button>
                <button
                  type="button"
                  onClick={() => handleDelete(item.credential_id)}
                  className="p-1.5 rounded-lg border border-rose-200 bg-rose-50 hover:bg-rose-100 text-rose-700"
                  aria-label="Delete passkey"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
