export const MIN_PASSWORD_LENGTH = 8;

const POLICY_CHECKS = [
  { key: "length", test: (v) => v.length >= MIN_PASSWORD_LENGTH, label: "At least 8 characters" },
  { key: "uppercase", test: (v) => /[A-Z]/.test(v), label: "Uppercase letter (A-Z)" },
  { key: "lowercase", test: (v) => /[a-z]/.test(v), label: "Lowercase letter (a-z)" },
  { key: "number", test: (v) => /\d/.test(v), label: "Number (0-9)" },
  { key: "symbol", test: (v) => /[@$!%*?&#^()_\-+=[\]{}|]/.test(v), label: "Special character (@$!%*?&#...)" },
];

export function evaluatePasswordPolicy(password = "") {
  const value = String(password || "");
  const rules = POLICY_CHECKS.map((rule) => ({
    key: rule.key,
    label: rule.label,
    passed: rule.test(value),
  }));
  const passedCount = rules.filter((r) => r.passed).length;
  return {
    valid: passedCount === rules.length,
    passedCount,
    totalCount: rules.length,
    rules,
  };
}
