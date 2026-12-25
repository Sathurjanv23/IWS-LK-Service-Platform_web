import test from "node:test";
import assert from "node:assert/strict";
import { evaluatePasswordPolicy, MIN_PASSWORD_LENGTH } from "../src/utils/passwordPolicy.js";
import { translations } from "../src/utils/translations.js";

test("evaluatePasswordPolicy validates all enterprise character-class rules", () => {
  assert.equal(MIN_PASSWORD_LENGTH, 8);
  assert.equal(evaluatePasswordPolicy("").valid, false);
  assert.equal(evaluatePasswordPolicy("short1!A").valid, true);
  assert.equal(evaluatePasswordPolicy("alllowercase1!").valid, false);
  assert.equal(evaluatePasswordPolicy("ALLUPPERCASE1!").valid, false);
  assert.equal(evaluatePasswordPolicy("NoNumbersHere!").valid, false);
  assert.equal(evaluatePasswordPolicy("NoSymbols123").valid, false);

  const unicodeResult = evaluatePasswordPolicy("StrongUnicodePass#2026_සිංහල_தமிழ்_VeryLongPasswordBeyond72BytesLimitCheck!");
  assert.equal(unicodeResult.valid, true);
  assert.equal(unicodeResult.passedCount, unicodeResult.totalCount);
});

test("trilingual translations define all Account Security and recovery UI keys across EN, TA, and SI", () => {
  const requiredKeys = [
    "securitySettingsSubtitle",
    "linkGoogle",
    "unlinkGoogle",
    "signOutOtherDevices",
    "signOutAllDevices",
    "keepCurrentSession",
    "forgotPasswordTitle",
    "resetPasswordTitle",
    "passwordMismatchError",
    "magicLoggingIn",
  ];
  for (const lang of ["en", "ta", "si"]) {
    const dict = translations[lang];
    assert.ok(dict, `Missing dictionary for '${lang}'`);
    for (const key of requiredKeys) {
      assert.equal(typeof dict[key], "string", `Missing '${key}' in '${lang}' translations`);
      assert.ok(dict[key].trim().length > 0, `Empty '${key}' in '${lang}' translations`);
    }
  }
});
