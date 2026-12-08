# 02 | Feature inventory and product scope

**Status:** Provisional blueprint / pending repository verification.

## Product vision
Build IWS.LK as a secure, multilingual marketplace connecting clients, skilled workers and organizations across Sri Lanka. Support English, Tamil and Sinhala with accessible, mobile-friendly interfaces. B2C service bookings and B2B workforce management are proposed product directions, not verified current capabilities.
## Proposed capability inventory
| Domain | Target capabilities |
| --- | --- |
| Identity | Registration, OTP, OAuth/OIDC, MFA, recovery, sessions, RBAC |
| Worker | Skills, qualifications, portfolio, identity verification, availability, rates, earnings |
| Marketplace | Categories, search, filters, location, favourites, recurring and urgent requests |
| Jobs | Posting, applications, shortlisting, quotations, contracts, progress, completion, cancellation |
| Booking | Slot holds, conflicts, scheduling, reminders, check-in/out, rescheduling |
| Finance | Payment authorization, settlement, ledger, payouts, invoices, refunds, reconciliation |
| Communication | Private chat, attachments, presence, read receipts, notification preferences |
| Organizations | Tenancy, branches, teams, approvals, bulk jobs, contracts, billing |
| Trust | Reviews, moderation, verification, complaints, disputes, appeals, fraud signals |
| Admin | Operational dashboards, reports, user management, audit and system configuration |
| AI and analytics | Matching, multilingual NLP, pricing, forecasting, trust signals, skill recommendations |
| Mobile and commerce | Mobile app, premium plans, entitlements, accessibility and localization |
## Inventory rules
For each capability record feature ID, owner, UI route, API endpoint, data model, test evidence, status, dependency, security classification and next action. Current status for every row is pending repository verification. A UI screen or mocked response alone does not prove completion.
## Core lifecycle
Draft > Published > Applications > Selection/Contract > Confirmed Booking > In Progress > Completion Submitted > Client Approved > Settlement > Closed. Model cancellation, expiration and dispute as explicit alternate transitions; authorize every transition on the server.
