import test from "node:test";
import assert from "node:assert/strict";
import {
  base64UrlToUint8Array,
  bufferToBase64Url,
  prepareCreationOptions,
  prepareRequestOptions,
  serializeAuthenticationCredential,
  serializeRegistrationCredential,
} from "../src/services/webauthnBrowser.js";

test("base64Url round-trips arbitrary binary buffers without padding", () => {
  const sample = new Uint8Array([0, 1, 42, 127, 128, 254, 255]);
  const encoded = bufferToBase64Url(sample);
  assert.ok(!encoded.includes("="));
  assert.ok(!encoded.includes("+"));
  assert.ok(!encoded.includes("/"));
  assert.deepEqual(base64UrlToUint8Array(encoded), sample);
});

test("prepareCreationOptions decodes challenge, user id, and excluded credential IDs", () => {
  const challenge = bufferToBase64Url(new Uint8Array([10, 20, 30]));
  const userId = bufferToBase64Url(new TextEncoder().encode("user-123"));
  const excludeId = bufferToBase64Url(new Uint8Array([99, 100]));

  const prepared = prepareCreationOptions({
    challenge,
    rp: { id: "localhost", name: "IWS.LK" },
    user: { id: userId, name: "u@iws.lk" },
    excludeCredentials: [{ id: excludeId, type: "public-key" }],
  });

  assert.deepEqual(prepared.challenge, new Uint8Array([10, 20, 30]));
  assert.equal(new TextDecoder().decode(prepared.user.id), "user-123");
  assert.deepEqual(prepared.excludeCredentials[0].id, new Uint8Array([99, 100]));
});

test("serializeRegistrationCredential encodes ArrayBuffers into JSON WebAuthn verification format", () => {
  const serialized = serializeRegistrationCredential({
    id: "cred-1",
    rawId: new Uint8Array([1, 2, 3]).buffer,
    type: "public-key",
    response: {
      clientDataJSON: new Uint8Array([4, 5]).buffer,
      attestationObject: new Uint8Array([6, 7]).buffer,
      getTransports: () => ["internal", "hybrid"],
    },
  });

  assert.equal(serialized.id, "cred-1");
  assert.equal(serialized.rawId, bufferToBase64Url(new Uint8Array([1, 2, 3])));
  assert.equal(serialized.response.clientDataJSON, bufferToBase64Url(new Uint8Array([4, 5])));
  assert.equal(serialized.response.attestationObject, bufferToBase64Url(new Uint8Array([6, 7])));
  assert.deepEqual(serialized.response.transports, ["internal", "hybrid"]);
});

test("prepareRequestOptions and serializeAuthenticationCredential handle assertion payloads", () => {
  const challenge = bufferToBase64Url(new Uint8Array([77, 88]));
  const allowId = bufferToBase64Url(new Uint8Array([11, 22]));

  const opts = prepareRequestOptions({
    challenge,
    allowCredentials: [{ id: allowId, type: "public-key" }],
  });
  assert.deepEqual(opts.challenge, new Uint8Array([77, 88]));
  assert.deepEqual(opts.allowCredentials[0].id, new Uint8Array([11, 22]));

  const serialized = serializeAuthenticationCredential({
    id: "cred-1",
    rawId: new Uint8Array([11, 22]).buffer,
    type: "public-key",
    response: {
      clientDataJSON: new Uint8Array([1]).buffer,
      authenticatorData: new Uint8Array([2]).buffer,
      signature: new Uint8Array([3]).buffer,
      userHandle: new TextEncoder().encode("u-99").buffer,
    },
  });

  assert.equal(serialized.response.signature, bufferToBase64Url(new Uint8Array([3])));
  assert.equal(new TextDecoder().decode(base64UrlToUint8Array(serialized.response.userHandle)), "u-99");
});
