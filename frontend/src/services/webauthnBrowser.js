export function isWebAuthnSupported() {
  return (
    typeof window !== "undefined" &&
    typeof window.PublicKeyCredential !== "undefined" &&
    typeof navigator !== "undefined" &&
    Boolean(navigator.credentials && typeof navigator.credentials.create === "function")
  );
}

export function base64UrlToUint8Array(base64Url) {
  const cleaned = String(base64Url || "").trim();
  const padded = cleaned.replace(/-/g, "+").replace(/_/g, "/").padEnd(Math.ceil(cleaned.length / 4) * 4, "=");
  const binary = atob(padded);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) {
    bytes[i] = binary.charCodeAt(i);
  }
  return bytes;
}

export function bufferToBase64Url(buffer) {
  if (!buffer) return "";
  const bytes = buffer instanceof Uint8Array ? buffer : new Uint8Array(buffer);
  let binary = "";
  for (let i = 0; i < bytes.byteLength; i += 1) {
    binary += String.fromCharCode(bytes[i]);
  }
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

export function prepareCreationOptions(serverOptions) {
  const opts = { ...(serverOptions || {}) };
  return {
    ...opts,
    challenge: base64UrlToUint8Array(opts.challenge),
    user: {
      ...(opts.user || {}),
      id: base64UrlToUint8Array(opts.user?.id),
    },
    excludeCredentials: Array.isArray(opts.excludeCredentials)
      ? opts.excludeCredentials.map((cred) => ({
          ...cred,
          id: base64UrlToUint8Array(cred.id),
        }))
      : [],
  };
}

export function serializeRegistrationCredential(credential) {
  if (!credential || !credential.response) {
    throw new Error("Incomplete WebAuthn registration credential returned by browser.");
  }
  const transports =
    typeof credential.response.getTransports === "function"
      ? credential.response.getTransports()
      : Array.isArray(credential.response.transports)
      ? credential.response.transports
      : [];

  return {
    id: credential.id,
    rawId: bufferToBase64Url(credential.rawId),
    type: credential.type || "public-key",
    authenticatorAttachment: credential.authenticatorAttachment || undefined,
    response: {
      clientDataJSON: bufferToBase64Url(credential.response.clientDataJSON),
      attestationObject: bufferToBase64Url(credential.response.attestationObject),
      transports,
    },
  };
}

export function prepareRequestOptions(serverOptions) {
  const opts = { ...(serverOptions || {}) };
  const allowList = Array.isArray(opts.allowCredentials)
    ? opts.allowCredentials.map((cred) => ({
        ...cred,
        id: base64UrlToUint8Array(cred.id),
      }))
    : undefined;

  return {
    ...opts,
    challenge: base64UrlToUint8Array(opts.challenge),
    ...(allowList ? { allowCredentials: allowList } : {}),
  };
}

export function serializeAuthenticationCredential(credential) {
  if (!credential || !credential.response) {
    throw new Error("Incomplete WebAuthn authentication assertion returned by browser.");
  }
  const userHandle = credential.response.userHandle
    ? bufferToBase64Url(credential.response.userHandle)
    : undefined;

  return {
    id: credential.id,
    rawId: bufferToBase64Url(credential.rawId),
    type: credential.type || "public-key",
    authenticatorAttachment: credential.authenticatorAttachment || undefined,
    response: {
      clientDataJSON: bufferToBase64Url(credential.response.clientDataJSON),
      authenticatorData: bufferToBase64Url(credential.response.authenticatorData),
      signature: bufferToBase64Url(credential.response.signature),
      ...(userHandle ? { userHandle } : {}),
    },
  };
}
