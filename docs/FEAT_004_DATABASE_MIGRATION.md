# FEAT-004 Database Migration and Identity Indexing Plan

**Status:** Baseline Indexes & Backfill Implemented (Task 008)  
**Target Database:** MongoDB (`users`, `auth_sessions`, `auth_tokens`, `auth_audit_logs`, `webauthn_credentials`, `auth_rate_limits`)

---

## 1. Backward-Compatible Schema Evolution

All FEAT-004 MongoDB updates remain **strictly additive** so existing `_id`, role strings (`client`, `worker`, `admin`), profile attributes, job history, and password hashes remain untouched during rolling deploys.

### Additive `users` Fields

| Field | Purpose | Backfill Rule (`run_identity_migration`) |
| --- | --- | --- |
| `normalized_email` | Canonical lowercase/trimmed email identifier | Set from `email.strip().lower()` when missing |
| `password_scheme` | Explicit hash format (`argon2id`, `bcrypt`, `none`) | Inferred safely via `HashScheme.detect(password)` |
| `email_verified` / `email_verified_at` | Explicit verification state separate from lifecycle status | `True` for existing `Active` accounts; `False` otherwise |
| `external_identities` | List of verified OAuth/OIDC provider bindings | Mirrors existing `google_id` if present; `[]` otherwise |
| `failed_login_attempts` / `login_locked_until` | Bounded brute-force throttling state separate from `Suspended` | Defaults `failed_login_attempts` to `0` |
| `mfa_enabled` | TOTP MFA enrollment indicator | Defaults `mfa_enabled` to `False` |

---

## 2. Additive Collections & Indexes (`ensure_indexes`)

1. **`users`**
   - `email` (`unique=True`, preserved)
   - `normalized_email` (`unique=True, sparse=True`)
   - `google_id` (`unique=True, sparse=True`)
   - `(external_identities.provider, external_identities.provider_subject)` (`unique=True, sparse=True`)
   - `role`, `status`, `login_locked_until`
2. **`auth_sessions`** (Task 017+)
   - `session_id` (`unique=True`), `user_id`, `token_family_id`, `refresh_token_digest` (`unique=True, sparse=True`), `expires_at` (`TTL=0`)
3. **`auth_tokens`** (OTP / verification / OAuth state / password reset single-use digests)
   - `token_hash` (`unique=True`), `(user_id, purpose)`, `expires_at` (`TTL=0`)
4. **`auth_audit_logs`** (Privacy-aware security event log)
   - `(user_id, created_at DESC)`, `(event_type, created_at DESC)`, `expires_at` (`TTL=0`)
5. **`webauthn_credentials`** (Passkey descriptors & sign counts)
   - `credential_id` (`unique=True`), `user_id`
6. **`auth_rate_limits`** (Distributed atomic rate-limit buckets)
   - `bucket_key` (`unique=True`), `expires_at` (`TTL=0`)

---

## 3. Safe Execution & Rollback Procedure

1. Run preflight audit in read-only dry-run mode before production deployment:
   `python -m scripts.migrate_identity_records --dry-run`
2. Resolve any reported `duplicate_emails` (case-insensitive collisions such as `User@x.lk` vs `user@x.lk`) manually with owner verification before enforcing normalized uniqueness — automation never deletes or merges user accounts silently.
3. Run live additive migration and index verification:
   `python -m scripts.migrate_identity_records`
4. **Rollback safety:** Because `email`, `password`, `google_id`, `status`, and `_id` are preserved verbatim, application rollback requires no destructive schema reversal.
