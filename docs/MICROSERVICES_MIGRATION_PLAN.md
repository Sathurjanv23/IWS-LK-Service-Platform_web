# 09 | Microservices migration and deployment plan

**Status:** Post-FEAT-002 Grounded Blueprint (Stage B Modularization Verified).

## Principle
Use Strangler Fig incremental extraction from the **FEAT-002 Clean-Architecture Modular Monolith** (`app/modules/*`, `app/bootstrap/`, `app/api/v1/`), NOT a big-bang rewrite. Each extraction requires independent deployability, bounded data ownership, API Gateway routing, mTLS/OIDC service auth, distributed tracing, and a tested rollback path.

```mermaid
flowchart LR
    Client["Web / Mobile Clients"] --> GW["API Gateway / BFF"]
    GW -->|"/api/v1/*"| Mono["IWS.LK Modular Monolith\n(FastAPI + MongoDB)"]
    Mono -.->|"Transactional Outbox (FEAT-013)"| Broker["Message Broker (RabbitMQ/Kafka)"]
    Broker --> Notif["1st Candidate: Notification & Jobs Worker"]
    GW -.->|"Strangler Cutover (FEAT-017+)"| AI["2nd Candidate: AI/ML Inference Service"]
    GW -.->|"Strangler Cutover (FEAT-014+)"| Pay["Future: Payment Ledger (PostgreSQL)"]
```

## Service Extraction Evaluation (12 Target Domains)
| Candidate Service | Responsibility | Current Location | Owned Data | Contracts / Events | Consistency & Scaling | Readiness & Prerequisites |
| --- | --- | --- | --- | --- | --- | --- |
| **Notification Service** (**1st Extraction**) | Email/SMS/push & retries | `modules/notifications/`, `otp_auth_service.py` | `notifications` | Async consumer (`jobs.*`, `identity.*`) | Eventual; DLQ & inbox dedup | **High** (FEAT-013 outbox + worker queue) |
| **AI/ML Inference Service** (**2nd Extraction**) | NLP, pricing, matching, trust scoring | `app/ml/`, `ai_routes.py` | `ai_predictions`, `.joblib` registry | `POST /api/v1/ai/*` | Stateless CPU burst; circuit breaker + fallback | **High** (FEAT-017 model registry & drift checks) |
| Identity Service | Auth, OTP, OAuth, MFA, sessions | `modules/identity/`, `auth_routes.py` | `users`, `tokens` | `/api/v1/auth/*`, `UserRegistered` | Strong read-your-writes; Redis revocation | Planned (FEAT-004) |
| Worker Service | Profiles, skills, verification | `modules/workers/`, `worker_routes.py` | Worker subdocs | `/api/v1/worker/*` | Read-heavy; search index | Planned (FEAT-007) |
| Marketplace Service | Search, filters, ranking | `modules/marketplace/`, `recommendation_routes.py` | Read projections | `/api/v1/tasks/available` | Eventual projections; cache | Planned (FEAT-008) |
| Job & Booking Service | Tasks, apps, contracts, slots | `modules/jobs/`, `task_routes.py` | `tasks`, `applications`, `job_otps` | `/api/v1/tasks/*`, `TaskCreated`, `TaskStatusChanged` | PostgreSQL ACID slots (FEAT-011) | Planned (FEAT-009/011) |
| Organization Service | B2B tenants, branches, roles | Not implemented | Future `organizations` | `/api/v1/organizations/*` | Tenant-scoped ACID | Planned (FEAT-006) |
| Payment Service | Escrow, ledger, payouts, webhooks | `invoices` metadata only | Future PostgreSQL ledger | `/api/v1/payments/*`, `PaymentSettled` | Strict ACID + Saga + idempotency | **Blocked** until FEAT-014 & legal review |
| Communication Service | Real-time participant chat | `chat_routes.py` | `messages` | WebSocket/SSE + `/api/v1/chat/*` | Ordered append; low latency | Planned (FEAT-012) |
| Trust & Safety Service | Reviews, disputes, fraud signals | `modules/trust/`, `review_routes.py` | `reviews` | `/api/v1/reviews/*` | Auditable + human review | Planned (FEAT-015/020) |
| File Service | Signed URLs, quarantine, AV scan | `main.py` `/uploads/*` | `files` + future S3 | `/uploads/private/{id}` | Immutable blobs + AV check | Planned (FEAT-007/009) |
| Analytics Service | Dashboards, KPIs, forecasts | `admin_routes.py` | Aggregated read models | Event consumer | Batch/stream OLAP | Planned (FEAT-022) |

## Infrastructure Adoption Criteria (Deferred Out of FEAT-002)
- **Redis:** Introduce in FEAT-004/013 for JWT revocation lists, distributed rate limits, and short-lived caching.
- **PostgreSQL:** Introduce in FEAT-011/014 for non-overlapping booking reservations and double-entry financial ledgers.
- **RabbitMQ / Kafka + Transactional Outbox:** Introduce in FEAT-013 for durable retries, dead-letter queues, and consumer deduplication.
- **Resilience Standards for Extracted Calls:** Bounded timeouts, jittered retries on idempotent reads, circuit breakers, bulkheads, OpenTelemetry tracing via `X-Correlation-ID`, and shadow/canary cutovers.
