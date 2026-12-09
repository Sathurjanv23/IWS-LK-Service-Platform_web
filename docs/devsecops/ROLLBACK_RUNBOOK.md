# Container & Application Rollback Runbook

## When to Trigger a Rollback
- `/health/live` or `/health/ready` returns non-200 after deployment
- Critical authentication, authorization, or payment/task-lifecycle regression observed
- Smoke verifier (`scripts/smoke-check.py`) fails post-rollout

## Rollback Procedure (Immutable Image Digest / Tag)
1. **Verify Last Known Good Artifact:** Locate the previous passing `iws-release-vX.Y.Z` artifact and confirm `sha256sum -c release-checksums.txt`.
2. **Load Last Good Container Images:**
   ```bash
   docker load -i iws-backend-vX.Y.Z.tar.gz
   docker load -i iws-frontend-vX.Y.Z.tar.gz
   ```
3. **Redeploy Services:**
   ```bash
   docker compose up -d --no-build backend frontend
   ```
4. **Verify Post-Rollback Health:**
   ```bash
   python3 scripts/smoke-check.py --backend-url http://127.0.0.1:8000 --frontend-url http://127.0.0.1:5173
   ```
5. **Database Compatibility Note:** Ensure backward-compatible schema additions (no destructive column/field drops during FEAT-003/foundation) so application rollbacks do not corrupt MongoDB collections (`users`, `tasks`, `applications`, `reviews`, `audit_logs`, `idempotency_keys`).
6. **Incident Record:** Log the rollback SHA, failed version, root cause, and remediation owner per `docs/devsecops/INCIDENT_RESPONSE.md`.
