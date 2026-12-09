# ADR-009: Argon2id Password Hashing and Legacy bcrypt Migration

- **Status:** Proposed (FEAT-004 Tasks `013`–`016`)
- **Context:** `app/utils/auth.py` currently truncates UTF-8 passwords over 72 bytes (`password[:72]`) using `bcrypt` (`SEC-005`), silently dropping trailing entropy and causing prefix collisions without warning, while needing backward compatibility for all existing `bcrypt` user hashes stored in MongoDB.
- **Decision:**
  1. **Primary Hasher (`Argon2id`):** Adopt `argon2-cffi` with OWASP-aligned configurable cost parameters (`time_cost`, `memory_cost`, `parallelism`) and a bounded verification concurrency semaphore + route rate limiting so hashing cannot be weaponized into CPU/memory exhaustion DoS.
  2. **UTF-8 Password Policy:** Support long passwords and arbitrary Unicode UTF-8 characters (validated byte/character bounds without silent truncation), enforce sensible minimum/maximum lengths, reject trivial/common passwords where configured, and validate confirmation in registration/reset/password-change flows without rigid unhelpful symbol heuristics blocking long passphrases.
  3. **Explicit Legacy `bcrypt` Compatibility (`SEC-005`):** Retain `bcrypt` verification exclusively as a read-only legacy adapter for pre-existing `$2a$`/`$2b$`/`$2y$` stored hashes: passwords <= 72 UTF-8 bytes verify normally; passwords > 72 UTF-8 bytes against legacy `bcrypt` hashes are handled explicitly as ambiguous legacy credentials (never silently truncated into new hashes) with guided secure reset when incompatible.
  4. **Automatic Race-Safe Rehash:** Upon successful, unambiguous legacy `bcrypt` login verification, upgrade the stored hash in-place to `argon2id` using a conditional MongoDB update (`password` / `security_version` match) so concurrent password changes are never overwritten.
- **Alternatives Considered:**
  - Pre-hashing passwords with SHA-256 before `bcrypt`: rejected because `Argon2id` provides memory-hard brute-force resistance directly without extra custom wrapper nuances, while legacy hashes still need migration.
  - Mass-invalidating all existing user passwords: rejected as destructive to live users.
- **Consequences & Limitations:** Keeps `passlib`/`bcrypt` read compatibility until legacy accounts migrate or reset; `Argon2id` memory allocation requires bounded worker concurrency configuration.
- **Reversal Conditions:** Once telemetry confirms 100% legacy hash migration (in `FEAT-024+`), the legacy `bcrypt` verifier path may be retired via configuration flag.
