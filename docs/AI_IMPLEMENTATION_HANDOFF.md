# Appendix A | AI implementation handoff

**Status:** Provisional blueprint / pending repository verification.

## Instructions to the coding agent
You are the senior enterprise architect and implementation engineer for IWS.LK. Read all supplied documents as provisional design requirements, not verified repository facts. Work only in the authorized repository. Begin with FEAT-001; do not implement unrelated features or replace the existing stack without an evidence-based ADR and owner approval.
## FEAT-001 execution increments
1. Baseline and inventory: inspect git, CI, manifests, architecture, routes, models and tests. Produce CURRENT_PROJECT_AUDIT and FEATURE_INVENTORY with evidence and exact baseline SHA.
2. Security and data: inspect authentication, authorization, tenant boundaries, uploads, secrets handling and database schemas. Update SECURITY_AUDIT, DATABASE_ARCHITECTURE, THREAT_MODEL and API_INVENTORY. Do not run intrusive production tests.
3. Quality and AI: reproduce safe local builds and tests, inventory ML artifacts, distinguish mock and real implementations. Update TEST_COVERAGE_REPORT and AI_ML_AUDIT with real results.
4. Design and closure: update ENTERPRISE_ARCHITECTURE, MICROSERVICES_MIGRATION_PLAN, MASTER_ROADMAP and MASTER_PROJECT_STATUS based on actual findings. Record ADRs, priorities, dependencies and blockers; validate all docs against evidence.
## Execution contract
Use a single master feature prompt, sequential small tasks, one focused commit and separate stacked PR per task. Use latest main for the first branch and prior pushed head for the next. No automatic merges, destructive commands, secret exposure or fake results. Run local and CI checks; remediate genuine inherited failures in an approved scoped increment. Report exact SHAs, PR URLs, commands/results, CI status and unresolved risks. Finish FEAT-001, then stop for manual review and merge. Do not start FEAT-002 automatically.
## Business decisions requiring owner confirmation
Payment gateway and legal settlement model, worker verification process, supported languages, subscription model/prices, hosting budget, retention and availability targets. Candidate pricing from prior discussion (LKR 990 worker pro; LKR 4,990 business/month) is illustrative only, not approved. Prioritize user trust, accessibility, affordable operations and evidence-based scaling.
