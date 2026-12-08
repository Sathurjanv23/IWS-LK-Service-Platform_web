# 12 | Threat model and privacy requirements

**Status:** Provisional blueprint / pending repository verification.

## Scope and assets
Proposed trust boundaries: untrusted browser/mobile; public gateway; authenticated services; message broker; data stores; object storage; external identity/payment/AI providers; admin operations and CI/CD. Sensitive assets include identity records, worker certificates, tenant data, chat, job addresses, payment ledger, credentials, model data and audit logs.
| Threat / STRIDE category | Mitigation and test |
| --- | --- |
| Account takeover / spoofing | MFA, session rotation, throttling, recovery controls; replay and revocation tests |
| Booking or payment manipulation / tampering | State machine, signed events, atomic reservation, ledger; concurrency tests |
| Denied action history / repudiation | Append-only audit trail, actor/time/request IDs; audit completeness tests |
| Cross-tenant leak / disclosure | Scoped access and storage, field minimization; BOLA and tenant tests |
| Resource exhaustion / denial of service | Quotas, timeouts, bounded uploads/queues; load and abuse tests |
| Admin privilege abuse / elevation | Least privilege, separation of duties, MFA, approvals; role escalation tests |
| Malicious file or dependency | Quarantine, scanner, signed artifacts, secret scanning; negative tests |
| AI misuse / unfair ranking | Input validation, consent, subgroup checks, human appeal, fallback |
## Privacy-by-design
Collect only necessary data, define purpose and retention, isolate sensitive identity documents, redact logs and restrict staff access. Provide accessible consent/notice, correction and deletion workflows subject to lawful retention obligations. Review applicable Sri Lankan personal data protection requirements and payment regulations with qualified counsel before production; do not assume compliance from design alone.
## Threat register and incident response
Record ID, boundary, asset, actor, scenario, likelihood, impact, existing evidence, mitigation, test, residual risk and accountable owner. Define incident detection, containment, credential rotation, evidence preservation, recovery, notification review and postmortem. Review at each feature and before production. Threat model is preliminary until actual data flows and code are inspected.
