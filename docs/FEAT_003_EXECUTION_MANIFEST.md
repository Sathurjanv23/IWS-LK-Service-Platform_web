# FEAT-003 Execution Manifest

**Starting `origin/main` SHA:** `01f7558d247e22ee8df237ec191a092d29867efe`

| Inc | Branch | Base SHA | Head SHA | PR # | Target | Summary | Local Results | CI Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 001 | `feat/003-01-baseline-preflight` | `01f7558` | `078295f` | #37 | `main` | Reconfirm `01f7558` baseline, `89` pytest, `11` dev npm vulns, planning docs | 89/89 pytest, 2/2 FE, 0 lint errs | Triggered |
| 002 | `feat/003-02-development-environment` | `078295f` | Pending | Pending | `01` | Split `requirements.txt` vs `requirements-dev.txt`, `.python-version`, `.nvmrc`, setup/test scripts | `pip check` clean; `run-tests.ps1` | Pending |
