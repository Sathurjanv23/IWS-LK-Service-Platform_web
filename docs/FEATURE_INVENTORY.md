# 02 | Feature inventory and product scope

**Status:** Verified post-FEAT-002 inventory.

## Verified Capability Inventory
Classifications: `VERIFIED_IMPLEMENTED`, `PARTIALLY_IMPLEMENTED`, `NOT_IMPLEMENTED`, `BLOCKED`, `NOT_VERIFIED`.

| Domain / Capability | Classification | Repository Evidence | Gaps / Next Target |
| --- | --- | --- | --- |
| Enterprise Architecture Foundation (DI, `/api/v1`, RFC-9457, Logging, Events, Idempotency, Health, Docker, AST rules) | `VERIFIED_IMPLEMENTED` | `backend/app/{core,shared,bootstrap,api/v1,modules,infrastructure}/`, `frontend/src/{config,services/httpClient.js,features}/`, `docker-compose.yml`, `tests/architecture/` | Local Docker Hub pull timed out; full DevSecOps in FEAT-003 |
| Identity: Register, Email OTP, Login, Magic Link, Reset Password | `VERIFIED_IMPLEMENTED` | `backend/app/routes/auth_routes.py`, `backend/tests/test_auth_flow.py`, `frontend/src/pages/{Login,Register,VerifyOtp,MagicLogin,ForgotPassword,ResetPassword}.jsx` | Short-lived JWT default `60m` set in Inc 006; refresh rotation & MFA deferred to FEAT-004 |
| Identity: Google OAuth | `PARTIALLY_IMPLEMENTED` | `backend/app/routes/auth_routes.py:378-480`, `test_google_oauth_url` | Callback/live provider not verified end-to-end; **exposed CI secret requires rotation (BLOCKED for prod)** |
| Authorization: Role checks (`CLIENT`, `WORKER`, `ADMIN`) | `VERIFIED_IMPLEMENTED` | `backend/app/utils/auth.py:108-117`, `backend/tests/test_profile_photo_and_roles.py`, `test_admin_auth.py` | Fine-grained permission matrix & tenant isolation deferred to FEAT-005/006 |
| Worker Profile, Skills, Portfolio, Certificates, Availability | `VERIFIED_IMPLEMENTED` | `backend/app/routes/worker_routes.py`, `frontend/src/pages/{WorkerDashboard,Profile}.jsx` | Certificate & portfolio upload currently metadata/URL-based; binary doc verification in FEAT-007 |
| Secure Profile Photo & Private File Authorization | `VERIFIED_IMPLEMENTED` | `backend/main.py:85-160`, `backend/app/routes/user_routes.py:58-173`, `backend/tests/test_file_access_security.py`, `frontend/src/pages/Profile.jsx` | S3 object storage & AV scanning deferred to FEAT-007/009 |
| Tasks & Applications Marketplace | `VERIFIED_IMPLEMENTED` | `backend/app/routes/{task_routes,application_routes,client_routes}.py`, `frontend/src/pages/{TasksPage,PostTask,MyJobs,ClientDashboard}.jsx`, `test_available_tasks.py`, `test_profile_and_myjobs.py` | Unmocked DB tests require isolated MongoDB fixture (Inc 009) |
| Job Start/Complete OTP & Digital Invoices | `PARTIALLY_IMPLEMENTED` | `backend/app/routes/task_routes.py:451-570`, `backend/app/services/job_otp_service.py`, `test_ml_and_lifecycle.py` | Invoices exist without real payment settlement or ledger (FEAT-014) |
| Chat & Chatbot | `PARTIALLY_IMPLEMENTED` | `backend/app/routes/chat_routes.py`, `frontend/src/components/ChatBot.jsx` | Polling-based HTTP; WebSocket/SSE real-time chat in FEAT-012 |
| Notifications | `VERIFIED_IMPLEMENTED` | `backend/app/routes/notification_routes.py`, `frontend/src/components/Navbar.jsx` | Background outbox/DLQ/email/SMS preferences in FEAT-013 |
| Reviews & Ratings | `VERIFIED_IMPLEMENTED` | `backend/app/routes/review_routes.py`, `backend/app/database.py:69-73` | Moderation/appeals UI in FEAT-015 |
| Admin Dashboard, Invites & Audit Log | `VERIFIED_IMPLEMENTED` | `backend/app/routes/admin_routes.py`, `frontend/src/pages/AdminDashboard.jsx`, `AdminLogin.jsx`, `AdminAcceptInvite.jsx`, `test_admin_auth.py` | Enterprise reporting & scoped sub-admin RBAC in FEAT-016 |
| AI/ML Task NLP, Fair Pricing, Recommendations, Sentiment, Forecast | `PARTIALLY_IMPLEMENTED` | `backend/app/ml/{data_generator,train_models,inference}.py`, `backend/app/routes/{ai_routes,recommendation_routes}.py`, `test_ml_smoke.py` | Trained on synthetic data (`urgency_macro_f1: 0.2342`); production dataset/MLOps in FEAT-017–021 |
| Localization (EN / TA / SI) | `PARTIALLY_IMPLEMENTED` | `frontend/src/context/LanguageContext.jsx`, `frontend/src/utils/translations.js` | Key parity & WCAG 2.2 AA audit ongoing |
| Multi-Tenancy / Organizations | `NOT_IMPLEMENTED` | None | Assigned to FEAT-006 |
| Quotations, Contracts & Conflict-Free Slot Booking | `NOT_IMPLEMENTED` | None | Assigned to FEAT-010 & FEAT-011 |
| Payments, Escrow, Ledger & Subscriptions | `NOT_IMPLEMENTED` | None (only `invoices` collection metadata) | Assigned to FEAT-014 & FEAT-022 (requires legal/gateway confirmation) |
| Mobile Application & Microservices Extraction | `NOT_IMPLEMENTED` | None | Assigned to FEAT-023 & FEAT-024 |
