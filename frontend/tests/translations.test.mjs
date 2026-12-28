import test from "node:test";
import assert from "node:assert/strict";
import { translations } from "../src/utils/translations.js";

const REQUIRED_KEYS = [
  "login",
  "register",
  "email",
  "password",
  "client",
  "worker",
  "district",
  "agreeTerms",
  "accountLockedAlert",
  "oauthAdminBlockedAlert",
  "oauthLinkRequiredAlert",
  "mfaStepRequiredNotice",
  "signInWithPasskey",
  "securitySettingsTitle",
  "accessDeniedTitle",
  "accessDeniedReturnDashboard",
  "authzTabTitle",
  "authzGrantAction",
  "authzRevokeAction",
  "authzStepUpRequired",
  "navOrganizations",
  "workspacePersonalLabel",
  "workspaceSwitcherLabel",
  "orgDirectoryTitle",
  "orgCreateTitle",
  "orgMembersTab",
  "orgInvitesTab",
  "orgSettingsTab",
  "orgAuditTab",
  "orgAcceptInviteTitle",
  "orgSuspendedBanner",
  "adminOrgOversightTab",
  "adminSupportReasonLabel",
];

test("trilingual dictionary defines English, Tamil, and Sinhala languages", () => {
  for (const lang of ["en", "ta", "si"]) {
    assert.ok(translations[lang], `Missing locale dictionary for '${lang}'`);
    for (const key of REQUIRED_KEYS) {
      const value = translations[lang][key];
      assert.equal(typeof value, "string", `Expected string for ${lang}.${key}`);
      assert.ok(value.trim().length > 0, `Empty translation value for ${lang}.${key}`);
    }
  }
});

test("English translation keyset stays non-trivial across all sections", () => {
  const enKeys = Object.keys(translations.en);
  assert.ok(enKeys.length >= 20, "Expected rich English translation catalog");
  for (const lang of ["ta", "si"]) {
    const overlap = enKeys.filter((k) => Boolean(translations[lang]?.[k]));
    assert.ok(overlap.length >= 20, `Locale '${lang}' missing expected translated keys`);
  }
});
