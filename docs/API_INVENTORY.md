# 05 | API inventory and contract standard

**Status:** Provisional blueprint / pending repository verification.

## Proposed endpoints (not confirmed existing routes)
Use versioned REST APIs, e.g. /api/v1. Generate OpenAPI from implementation and compare documented endpoints with runtime routes. Explicitly map request/response schemas and authorization policies.
| Method / proposed route | Access or responsibility |
| --- | --- |
| POST /auth/register; POST /auth/login | Public, throttled |
| POST /auth/refresh; POST /auth/logout | Session holder |
| GET /workers; GET /workers/{id} | Public approved profile fields only |
| PATCH /workers/me | Worker owner |
| POST /jobs; GET /jobs/{id} | Client create; authorized visibility |
| POST /jobs/{id}/applications | Eligible worker |
| POST /jobs/{id}/acceptance | Authorized client; atomic transition |
| POST /bookings; POST /bookings/{id}/cancel | Authorized participant; conflict checks |
| POST /payments/intents; POST /payments/webhooks/{provider} | Payer / verified provider signature |
| GET /organizations/{id}/members | Scoped organization permission |
| POST /conversations/{id}/messages | Conversation participant |
| POST /disputes; POST /admin/verifications/{id}/decision | Participant / scoped reviewer |
| GET /health/live; GET /health/ready | Minimal health data; protected detailed diagnostics |
## Contract requirements
Structured validation errors (problem details), request IDs, pagination, stable ordering, documented rate limits, idempotency on critical mutations, versioned events, explicit timestamp and currency semantics. Return minimal data fields; avoid mass assignment. Do not trust client-supplied role, amount, ownership or tenant identifiers.
## Verification checklist
Inventory method/path, controller, schema, auth/permission, ownership, tenant, status codes, rate limit, idempotency, tests and deprecated routes. Test OpenAPI compatibility, invalid input, unauthorized access and duplicate requests. Use contract tests between services and documented API change policy.
