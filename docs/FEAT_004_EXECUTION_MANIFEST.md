# FEAT-004 Execution Manifest

**Starting Verified `origin/main` SHA:** `462fca1a52484c467365271c3fb51df664d3b16e` (`PR #97` merged `2026-12-09T13:44:57Z`)  
**Mandatory Workflow:** Every PR targets `main`; sequential branch stacking; same-PR CI recovery; zero auto-merges; green CI required before starting the next task.

| Task ID | Task Title | Branch | Base SHA | Initial Commit | Same-PR Fixes | Final Verified SHA | PR # | PR URL | PR Target | Files Changed Summary | Local Tests | Actual CI Result | Security Findings / Notes | Manual Merge Position | Remaining Limitations |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `001` | Repository, CI/CD and Security Preflight | `feat/004-001-baseline-preflight` | `462fca1` | Pending commit | None | Pending push | Pending | Pending | `main` | `docs/FEAT_004_MASTER_PLAN.md`, `docs/FEAT_004_EXECUTION_MANIFEST.md`, `docs/FEAT_004_BASELINE_REPORT.md` | 75 non-Mongo pytest, Ruff 0, Bandit 0, 5/5 FE, ESLint 0, Secret/SCA/Compose PASS | Pending PR CI | `SEC-001` rotation pending; `SEC-005` & JWT `PYSEC` open pending Tasks `009`–`016` | Safe Merge #1 | Local `mypy` `.pyd` & Windows Rolldown `.node` blocked by OS App Control (verified on CI Linux) |
| `002`–`060` | Planned FEAT-004 Increments | `feat/004-002-*` .. `feat/004-060-*` | Sequential | Pending | — | Pending | Pending | Pending | `main` | Per `docs/FEAT_004_MASTER_PLAN.md` | Pending | Pending | Populated incrementally upon completion | Sequential `#2`–`#60`+ | Live execution checkpoints updated per PR |
