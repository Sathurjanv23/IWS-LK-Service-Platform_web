# 08 | Enterprise architecture and product design

**Status:** Verified baseline & staged evolution blueprint (FEAT-001 Increment 008).

## 1. Current-State Architecture (Verified Modular Monolith)
```mermaid
flowchart LR
    SPA["React 19 + Vite 8 SPA\n(frontend/src/pages/*)"] -->|"REST JSON + Bearer JWT"| API["FastAPI 0.115 Monolith\n(backend/main.py + 12 routers)"]
    API -->|"PyMongo 4.12"| MDB[("MongoDB\n13 collections")]
    API -->|"joblib.load (confined)"| ML["In-Process ML Engine\n(5 synthetic .joblib models)"]
    API -->|"Local Disk (auth-gated)"| FS["backend/uploads/\n(profile-photos, private)"]
    API -.->|"Optional HTTP"| OLL["Ollama LLM (llama3)"]
    API -.->|"SMTP / Google OAuth"| EXT["External Mail & Google OAuth"]
```

## 2. Explicit Architecture Evolution Stages
1. **Existing Modular Monolith (Current Verified Baseline):** FastAPI single process (`backend/main.py`), 12 route modules, MongoDB, in-process scikit-learn `.joblib` inference, local `uploads/` with bearer + resource-level auth (Inc 005).
2. **Proposed Enterprise Modular Monolith (FEAT-002 – FEAT-016):** Clean Architecture layers inside the existing FastAPI service (domain/application/infrastructure/presentation), versioned `/api/v1` contracts, structured JSON logging, health/readiness probes, tenant isolation (`FEAT-006`), and ADRs before adding PostgreSQL, Redis, or S3 storage.
3. **Hybrid Microservices Migration (FEAT-017 – FEAT-024):** Extract async background jobs/notifications and ML inference behind versioned contracts + transactional outbox once traffic/ownership justify extraction (`MICROSERVICES_MIGRATION_PLAN.md`).
4. **Long-Term Independently Deployable Domain Services:** Separate Identity/Organization, Marketplace/Booking, Payment Ledger, Trust/Files, and AI/Analytics services only when load, compliance, and operational budgets warrant.

## Platform & Nonfunctional Targets (Provisional until Load Baseline)
- Local orchestration via Docker Compose; CI/CD via GitHub Actions (`.github/workflows/ci.yml`).
- Accessibility target: WCAG 2.2 AA; multilingual support: English, Tamil, Sinhala.
- Candidate SLOs (pending load test): 99.9% monthly availability, p95 read latency < 500 ms.
