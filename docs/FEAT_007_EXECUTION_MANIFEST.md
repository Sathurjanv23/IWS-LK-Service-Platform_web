# IWS.LK — FEAT-007 Execution Manifest

- **Feature:** `FEAT-007` — Worker Profile & Verification
- **Start Verified `origin/main` SHA:** `5c751ea61e511a59af5a83abfcb7437b2209fe49` (`PR #246` merged cleanly into `main`)
- **Feature Status:** `IN_PROGRESS — Tasks 001–005 (PR #247–#251) 6/6 GREEN; Task 006 worker portfolio domain in progress`
- **Repository:** `https://github.com/Sathurjanv23/IWS-LK-Service-Platform_web.git`
- **Workflow Mode:** Autonomous sequential stacked branches from `5c751ea`; ALL PRs target `main`; GREEN-before-next-PR enforced on all 6 CI checks; NO auto-merge/auto-close/force-push.

---

## 1. Seed-to-Task Traceability Matrix (`Seeds 001–120`)

| Seed Range | Capability Area | Baseline State | Assigned Task(s) |
|---|---|---|---|
| `Seeds 001–008` | Profile domain (ID, ownership, display, bio, contact visibility, language prefs, service location, lifecycle/completeness) | `PARTIAL` (flat `users` fields only) | `004`, `014`, `019`, `024` |
| `Seeds 009–016` | Skills (taxonomy, association, proficiency, experience validation, EN/TA/SI labels, duplicates, search, edit endpoint) | `PARTIAL` (basic list on `users`) | `005`, `014`, `019`, `024` |
| `Seeds 017–025` | Portfolio (entity, metadata, description, ownership, safe upload, file linking, reorder, delete, public/private visibility) | `PARTIAL` (unvalidated list on `users`) | `006`, `014`, `019`, `025` |
| `Seeds 026–033` | Qualifications (type, issuer, issue/expiry dates, verification state, supporting evidence, expiry, renewal, validation) | `PARTIAL` (basic certificates array) | `007`, `014`, `020`, `025` |
| `Seeds 034–042` | Verification workflow (request entity, draft, completeness, queue, assignment, approve, reject, corrections, resubmit) | `NOT_IMPLEMENTED` | `008`, `015`, `022`, `026`, `028` |
| `Seeds 043–051` | Private evidence (classification, authorized upload, limits, malware boundary, protected download, reviewer scope, retention, audit, deletion safeguards) | `NOT_IMPLEMENTED` | `009`, `016`, `017`, `021`, `026`, `028` |
| `Seeds 052–059` | Availability & coverage (location, radius, remote eligibility, schedule, `Asia/Colombo` timezone, visibility, public summary, scheduling interface) | `PARTIAL` (basic schedule dict) | `010`, `014`, `019`, `024` |
| `Seeds 060–068` | Profile APIs (self read/update, skills, qualifications, portfolio, verification status, public read, admin reviewer API, pagination) | `PARTIAL` (legacy `/worker/*` only) | `024`, `025`, `026`, `027`, `028` |
| `Seeds 069–076` | Trust presentation (verification badge, verified vs self-reported, expiry badge, public allowlist, suspended visibility, anti-impersonation, report profile, a11y) | `NOT_IMPLEMENTED` | `004`, `011`, `023`, `027`, `034` |
| `Seeds 077–086` | Frontend worker UI (profile editor, skill selector, qualifications, portfolio upload, progress tracker, evidence submission, reviewer feedback, public preview, mobile, EN/TA/SI) | `NOT_IMPLEMENTED` | `030`, `031`, `032`, `033`, `034` |
| `Seeds 087–094` | Review operations (reviewer permission, COI policy, private reviewer notes, action audit, queue filters, correction notifications, retention, verification history) | `PARTIAL` (`VERIFICATION_ADMIN` role only) | `008`, `012`, `015`, `016`, `022`, `028`, `035` |
| `Seeds 095–103` | Regression assurance (ownership, public/private projection, cross-user evidence, file path abuse, expiry, duplicates, concurrent review, suspended profile, E2E) | `NOT_IMPLEMENTED` | `015`, `017`, `029`, `037` |
| `Seeds 104–120` | Cross-cutting assurance (preflight, threat model, ADRs, API compat, migration, config, negative ownership, concurrency, audit redaction, failure handling, pagination, a11y, i18n, E2E, diagnostics, security, closure) | `IN_PROGRESS` | `001`–`003`, `012`–`018`, `029`, `036`–`038` |

---

## 2. Sequential Task Execution Ledger

| Task | Branch | Base SHA | Initial Commit | Corrections | Final Head | PR | CI Status | Merge Pos |
|---|---|---|---|---|---|---|---|---|
| `001` | `feat/007-001-baseline-preflight` | `5c751ea` | `be1c94f` | `0` | `be1c94f` | `#247` | `6/6 PASS` (`53331691220`, `53331691267`, `53331691255`) | `1` |
| `002` | `feat/007-002-worker-verification-threat-model` | `be1c94f` | `1a77dc5` | `0` | `1a77dc5` | `#248` | `6/6 PASS` (`53332254588`, `53332254555`, `53332254560`) | `2` |
| `003` | `feat/007-003-worker-architecture-and-adrs` | `1a77dc5` | `4551473` | `0` | `4551473` | `#249` | `6/6 PASS` (`53332902187`, `53332902189`, `53332902286`) | `3` |
| `004` | `feat/007-004-worker-profile-domain` | `4551473` | `8f8b199` | `0` | `8f8b199` | `#250` | `6/6 PASS` (`53338304158`, `53338304225`, `53338304622`) | `4` |
| `005` | `feat/007-005-worker-skills-domain` | `8f8b199` | `9d8aa1a` | `0` | `9d8aa1a` | `#251` | `6/6 PASS` (`53338941405`, `53338941392`, `53338941497`) | `5` |
| `006` | `feat/007-006-worker-portfolio-domain` | `9d8aa1a` | pending | — | pending | pending | pending | `6` |
