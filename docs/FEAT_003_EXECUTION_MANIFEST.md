# FEAT-003 Execution Manifest

**Starting `origin/main` SHA:** `01f7558d247e22ee8df237ec191a092d29867efe`

| Inc | Branch | Base SHA | Head SHA | PR # | Target | Summary | Local Results | CI Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 001 | `feat/003-01-baseline-preflight` | `01f7558` | `078295f` | #37 | `main` | Reconfirm `01f7558` baseline, `89` pytest, `11` dev npm vulns, planning docs | 89/89 pytest, 2/2 FE, 0 lint errs | Triggered |
| 002 | `feat/003-02-development-environment` | `078295f` | `629a16a` | #38 | `01` | Split `requirements.txt` vs `requirements-dev.txt`, `.python-version`, `.nvmrc`, setup/test scripts | 89/89 pytest, 2/2 FE, `pip check` clean | Triggered |
| 003 | `feat/003-03-database-test-infrastructure` | `629a16a` | `264bc87` | #39 | `02` | `pyproject.toml`, `tests/conftest.py` isolation/teardown, bounded timeouts, isolation tests | 91/91 pytest PASS | Triggered |
| 004 | `feat/003-04-frontend-dependency-security` | `264bc87` | `0b99717` | #40 | `03` | Safe `npm audit fix` (no `--force`): 11 dev vulns -> `0` total vulns (`vite` 8.4.2) | `npm audit`: 0 vulns; `npm test` 2/2; Linux CI build pass | Triggered |
| 005 | `feat/003-05-python-dependency-security` | `0b99717` | Pending | Pending | `04` | Upgraded `fastapi`, `starlette`, `python-multipart`, `pymongo`, `python-dotenv`, `requests`, `pytest`; `pip-audit` 24 -> 2 (`python-jose`/`ecdsa`, no upstream fix, FEAT-004) | 91/91 pytest PASS; `pip check` clean | Pending |
