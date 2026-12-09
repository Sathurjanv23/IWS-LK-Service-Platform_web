# Environment Deployment Matrix

| Dimension | Development | Testing / CI | Staging | Production |
| --- | --- | --- | --- | --- |
| `APP_ENV` | `development` | `testing` | `staging` | `production` |
| Signing Keys | Local non-prod placeholder (>= 32 chars) | Ephemeral test keys (`test-` prefix allowed only in dev/testing) | Managed secret manager (distinct from prod) | Hardware/Cloud Secret Manager (`SECRET_KEY != OTP_PEPPER`) |
| Test Key Prefix Check | Allowed | Allowed | **Blocked fail-fast** | **Blocked fail-fast** |
| Database Target | Local Docker MongoDB (`iws_db`) | Ephemeral `test_iws_db` / `mongomock` | Isolated staging MongoDB cluster | Managed production MongoDB (`TLS`, RBAC, backups) |
| CORS Origins | `http://localhost:5173`, `http://127.0.0.1:5173` | Loopback test origins | Explicit staging HTTPS origin only | Explicit `https://iws.lk` origins only (`*` blocked) |
| Logging Format | Text (`LOG_JSON=false`) | Text (`LOG_JSON=false`) | Structured JSON with correlation ID & redaction | Structured JSON with correlation ID & redaction |
| Current Release Readiness | Ready | Ready (Verified CI) | Ready (Manual `deploy-staging.yml` smoke gate) | **BLOCKED (`SEC-001` OAuth credential rotation pending owner verification)** |
