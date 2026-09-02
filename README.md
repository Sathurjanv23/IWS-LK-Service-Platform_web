ஆம் 👍 உன் project-க்கு **GitHub-ல் நேரடியாக `README.md` ஆக paste பண்ணக்கூடிய final version** கீழே.
நான் formatting-ஐ சரி பண்ணி, claims-ஐ technically honest-ஆ வைத்து, tables, architecture, setup, OTP, API, AI/ML, security, roadmap எல்லாம் clean-ஆ சேர்த்திருக்கிறேன்.

````markdown
# IWS.LK — AI-Powered Workforce Intelligence & Trusted Services Platform

<div align="center">

### A multilingual, AI-assisted service marketplace built for Sri Lanka

Connect clients with trusted local workers, manage the complete job lifecycle, and use data-driven intelligence for matching, pricing, trust, demand, and career growth.

[Demo Workflow](#demo-workflow) · [Features](#platform-capabilities) · [Architecture](#system-architecture) · [Setup](#local-development-setup) · [Roadmap](#roadmap)

</div>

---

## Project Status

> **IWS.LK is under active development.**
>
> The current build provides the foundation for authentication, role-based access, marketplace workflows, dashboards, task management, notifications, administrator operations, and MongoDB-backed services. Some workflows are still being validated and integrated, including complete OTP email delivery, notification consistency, full job-state enforcement, payments, and advanced AI/ML capabilities.

The project intentionally distinguishes between implemented functionality and future product vision.

### Status Definitions

| Status | Meaning |
|---|---|
| **Available** | Implemented and available in the current application |
| **In Progress** | Partially implemented, being integrated, or undergoing validation |
| **Planned** | Part of the product roadmap and not presented as complete |

---

## Table of Contents

- [Overview](#overview)
- [Problem Statement](#problem-statement)
- [Proposed Solution](#proposed-solution)
- [Platform Capabilities](#platform-capabilities)
- [User Roles](#user-roles)
- [End-to-End Job Lifecycle](#end-to-end-job-lifecycle)
- [AI and Machine Learning Layer](#ai-and-machine-learning-layer)
- [System Architecture](#system-architecture)
- [Technology Stack](#technology-stack)
- [Repository Structure](#repository-structure)
- [Local Development Setup](#local-development-setup)
- [Environment Configuration](#environment-configuration)
- [Google OAuth Configuration](#google-oauth-configuration)
- [Administrator Setup](#administrator-setup)
- [API Overview](#api-overview)
- [Testing and Quality](#testing-and-quality)
- [Security Design](#security-design)
- [Responsible AI](#responsible-ai)
- [ML Evaluation Strategy](#ml-evaluation-strategy)
- [Multilingual Experience](#multilingual-experience)
- [Demo Workflow](#demo-workflow)
- [Deployment Checklist](#deployment-checklist)
- [Roadmap](#roadmap)
- [Known Limitations](#known-limitations)
- [What This Project Demonstrates](#what-this-project-demonstrates)
- [Contributing](#contributing)
- [License](#license)
- [Author](#author)

---

# Overview

**IWS.LK** is a full-stack service marketplace and workforce intelligence platform designed specifically for the Sri Lankan context.

The platform aims to help clients discover and hire trusted local workers while providing workers with:

- digital professional profiles;
- access to relevant local opportunities;
- structured job tracking;
- trusted work history;
- transparent pricing guidance;
- location-aware job discovery;
- career and skill-development insights.

IWS.LK combines a transactional marketplace with an intelligence layer designed around:

- multilingual interaction;
- secure authentication;
- role-based workflows;
- location-aware services;
- explainable worker recommendations;
- fair-price estimation;
- trust and fraud analysis;
- workforce demand intelligence;
- skill-gap recommendations.

The goal is not simply to provide another job-listing platform.

IWS.LK is designed to answer four important questions:

> **Who should I hire?**  
> **Why is this worker recommended?**  
> **What is a reasonable price?**  
> **How can the platform make the service experience safer and more transparent?**

---

# Problem Statement

Sri Lanka has a large informal and independent workforce. However, both clients and workers face recurring challenges.

### Challenges for Clients

- Difficulty finding reliable workers nearby.
- Limited visibility into worker skills and experience.
- Inconsistent service pricing.
- Lack of structured job tracking.
- Limited mechanisms for verifying job start and completion.
- Language barriers during task creation and communication.
- Difficulty comparing workers beyond basic profiles.
- Limited trust and safety signals.

### Challenges for Workers

- Difficulty discovering suitable local opportunities.
- Limited digital representation of skills and experience.
- Lack of structured work history.
- Limited visibility into local service demand.
- Difficulty identifying valuable skills to learn next.
- Limited access to data-driven career guidance.

### Limitations of Traditional Listing Platforms

Traditional service directories mainly provide:

```text
Search → Contact → Offline Communication
````

IWS.LK aims to extend this into:

```text
Discover
   ↓
Understand
   ↓
Match
   ↓
Assign
   ↓
Verify
   ↓
Track
   ↓
Complete
   ↓
Review
   ↓
Learn
```

---

# Proposed Solution

IWS.LK provides a connected workflow for the complete local-service journey.

### Basic Workflow

```text
Client creates task
        ↓
Task validation
        ↓
Category / Skill / Urgency detection
        ↓
Location analysis
        ↓
Fair-price guidance
        ↓
Worker discovery / recommendation
        ↓
Worker application
        ↓
Client selects worker
        ↓
Job assignment
        ↓
Start verification
        ↓
Job execution
        ↓
Completion confirmation
        ↓
Invoice / Review
        ↓
Trust and workforce intelligence
```

The platform is designed to support English, Tamil, and Sinhala interactions.

---

# Platform Capabilities

## Core Marketplace

| Capability           | Description                              | Status               |
| -------------------- | ---------------------------------------- | -------------------- |
| Account Registration | Role-aware user registration             | Available            |
| Login                | Secure user authentication               | Available            |
| Email Verification   | Six-digit OTP-based email verification   | In Progress          |
| JWT Authentication   | Protected API access using signed tokens | Available            |
| Password Security    | Password hashing using bcrypt            | Available            |
| Client Dashboard     | Client tasks, applications, and activity | In Progress          |
| Worker Dashboard     | Worker jobs, applications, and activity  | In Progress          |
| Task Posting         | Clients can create service requests      | Available            |
| Task Discovery       | Workers can discover suitable tasks      | Available / Evolving |
| Worker Applications  | Workers can apply for tasks              | Available / Evolving |
| Profile Management   | User and worker profile management       | Available / Evolving |
| Notifications        | Marketplace-related user notifications   | In Progress          |
| Administrator Portal | Protected administration foundation      | Available / Evolving |
| Job State Machine    | Structured job lifecycle                 | In Progress          |
| Start OTP            | Verification before job execution        | In Progress          |
| Completion OTP       | Verification of job completion           | In Progress          |
| Evidence Uploads     | Before/after job evidence                | Planned              |
| Digital Invoices     | Structured invoice generation            | In Progress          |
| Reviews              | Post-job feedback                        | In Progress          |
| Dispute Handling     | Job issue and dispute workflow           | In Progress          |
| Sandbox Payments     | Development payment lifecycle            | Planned              |

---

## Intelligence and Workforce Growth

| Capability                      | Purpose                                        | Status      |
| ------------------------------- | ---------------------------------------------- | ----------- |
| Multilingual Task Understanding | Detect category, urgency, skills, and language | In Progress |
| Worker Matching                 | Rank suitable workers                          | In Progress |
| Match Explanation               | Explain why a worker was recommended           | In Progress |
| Fair-Price Estimation           | Suggest an LKR price range                     | In Progress |
| Trust Analysis                  | Provide interpretable trust signals            | In Progress |
| Fraud Detection                 | Detect unusual activity                        | In Progress |
| Review Sentiment                | Analyse service feedback                       | Planned     |
| Demand Forecasting              | Estimate future service demand                 | Planned     |
| Skill-Gap Recommendations       | Recommend valuable skills                      | Planned     |
| Career Recommendations          | Suggest worker growth opportunities            | Planned     |
| Voice Task Creation             | Convert speech into structured tasks           | Planned     |
| Image Task Understanding        | Use images as task context                     | Planned     |
| Emergency Service Mode          | Rapid high-trust worker matching               | Planned     |

---

# User Roles

## Client

Clients can:

* create service requests;
* describe tasks in multiple languages;
* receive price guidance;
* discover suitable workers;
* review applications;
* select workers;
* monitor job progress;
* confirm job completion;
* view invoices;
* submit reviews;
* raise disputes.

---

## Worker

Workers can:

* create professional profiles;
* define skills and service areas;
* discover relevant tasks;
* apply for jobs;
* track applications;
* manage assigned work;
* maintain a work history;
* receive notifications;
* improve their profiles;
* eventually receive skill-gap and career recommendations.

---

## Business

Businesses are designed to support:

* multiple service requirements;
* recurring work;
* multiple workers;
* workforce coordination;
* operational reporting.

Business functionality will expand as the platform evolves.

---

## Administrator

Administrators can eventually manage:

* users;
* tasks;
* categories;
* disputes;
* reports;
* moderation;
* trust/risk flags;
* marketplace activity;
* platform operations.

Supported administrator roles:

```text
SUPER_ADMIN
ADMIN
SUPPORT_ADMIN
```

Administrator access is protected through backend role checks.

---

# End-to-End Job Lifecycle

The planned job lifecycle is:

```text
Draft
  ↓
Open
  ↓
Assigned
  ↓
In Progress
  ↓
Awaiting Confirmation
  ↓
Completed
  ↓
Reviewed
```

Alternative transitions include:

```text
Open → Cancelled
Assigned → Disputed
In Progress → Disputed
```

### Lifecycle Diagram

```mermaid
stateDiagram-v2
    [*] --> Draft

    Draft --> Open: Client publishes

    Open --> Assigned: Client accepts worker

    Assigned --> InProgress: Start OTP verified

    InProgress --> AwaitingConfirmation: Worker submits completion

    AwaitingConfirmation --> Completed: Client confirms / OTP verified

    Completed --> Reviewed: Review submitted

    Open --> Cancelled: Client cancels

    Assigned --> Disputed: Issue reported

    InProgress --> Disputed: Issue reported
```

### Security Principle

The frontend must never be considered the final authority for:

* user roles;
* permissions;
* job status;
* assignment ownership;
* completion state.

All critical transitions must be validated by the backend.

---

# AI and Machine Learning Layer

IWS.LK follows a practical ML-first strategy.

Instead of immediately depending on large complex models, the platform starts with:

* explainable models;
* measurable baselines;
* structured features;
* rule-assisted intelligence;
* confidence scores;
* human-review mechanisms.

As verified marketplace data grows, the models can be improved.

---

## 1. Multilingual Task Understanding

### Purpose

Convert free-form task descriptions into structured marketplace information.

Example:

```text
Input:
"எனக்கு யாழ்ப்பாணத்தில் வீட்டில் wiring வேலை செய்ய வேண்டும்"
```

Potential output:

```json
{
  "language": "ta",
  "category": "Electrical Services",
  "urgency": "normal",
  "required_skills": [
    "wiring"
  ],
  "location": "Jaffna"
}
```

### Proposed Techniques

* word TF-IDF;
* character TF-IDF;
* linear classification;
* multilingual keyword extraction;
* entity extraction;
* rule-assisted location detection;
* confidence scoring.

### Outputs

* category;
* subcategory;
* urgency;
* required skills;
* detected language;
* location;
* prediction confidence.

---

# 2. Explainable Worker Matching

### Purpose

Rank workers according to task requirements while explaining the recommendation.

Potential signals include:

* skill compatibility;
* district compatibility;
* distance;
* availability;
* completed jobs;
* experience;
* rating;
* trust score;
* response behaviour;
* completion behaviour;
* price compatibility;
* workload.

Example response:

```text
Match Score: 92%

Why recommended?

✓ Strong skill match
✓ Serves your district
✓ High completion reliability
✓ Good customer rating
✓ Available for the requested period
```

The platform should avoid presenting a recommendation as an unexplained black-box decision.

---

# 3. Fair-Price Estimation

### Purpose

Provide a realistic price range in Sri Lankan Rupees.

Instead of:

```text
Price = LKR 6,000
```

the system should eventually provide:

```text
Estimated Range:
LKR 4,500 – 7,500

Recommended:
LKR 6,000

Confidence:
High

Factors:
- Service category
- District
- Urgency
- Task scope
- Estimated duration
- Material requirements
```

Potential model features:

* category;
* subcategory;
* district;
* task scope;
* urgency;
* estimated duration;
* materials;
* historical completed-job prices.

The output is guidance, not a guaranteed market price.

---

# 4. Trust and Fraud Analysis

### Purpose

Improve marketplace safety.

Potential signals:

* verified profile;
* completed jobs;
* review history;
* cancellation patterns;
* disputes;
* repeated accounts;
* unusual application behaviour;
* session/device patterns;
* payment anomalies.

The design combines:

```text
Deterministic Rules
        +
Anomaly Detection
        +
Human Review
```

Risk scores should not automatically determine suspension or rejection without appropriate review.

---

# 5. Review Sentiment Analysis

Future review intelligence will analyse feedback for:

* overall sentiment;
* service quality;
* punctuality;
* communication;
* professionalism;
* pricing;
* reliability.

Example:

```text
Review:
"Worker arrived on time and completed the electrical work very professionally."

Detected:

Sentiment: Positive
Topics:
- punctuality
- quality
- professionalism
```

---

# 6. Geographic Demand Forecasting

The platform can aggregate privacy-aware marketplace activity by:

* district;
* town;
* category;
* time period.

This can reveal:

* high-demand services;
* low-supply categories;
* seasonal demand;
* regional skill gaps;
* workforce-development opportunities.

---

# 7. Skill-Gap and Career Recommendations

Worker profiles can eventually be compared against local demand.

Example:

```text
Current Skills:
- Basic Electrical Repair
- House Wiring

Local Demand:
- Solar Installation
- CCTV Installation
- Electrical Maintenance

Recommendation:
Consider developing Solar Installation skills.
```

Recommendations should remain advisory rather than guaranteeing income or employment.

---

# System Architecture

```mermaid
flowchart TD

    UI[React + Vite Web App]

    API[FastAPI REST API]

    AUTH[Authentication & RBAC]

    MARKET[Marketplace Services]

    AI[AI / ML Services]

    DB[(MongoDB Atlas)]

    MAIL[SMTP / OAuth Providers]

    STORAGE[Evidence / File Storage]

    UI --> API

    API --> AUTH
    API --> MARKET
    API --> AI

    AUTH --> DB
    MARKET --> DB
    AI --> DB

    AUTH --> MAIL
    MARKET --> STORAGE
```

---

# Request Flow

```mermaid
sequenceDiagram

    participant User
    participant React
    participant FastAPI
    participant ML
    participant MongoDB

    User->>React: Submit action

    React->>FastAPI: Authenticated API request

    FastAPI->>FastAPI: Validate payload

    FastAPI->>FastAPI: Validate role

    FastAPI->>ML: Request prediction

    ML-->>FastAPI: Score / recommendation

    FastAPI->>MongoDB: Persist authorised change

    MongoDB-->>FastAPI: Updated record

    FastAPI-->>React: Structured response

    React-->>User: Display result
```

---

# Technology Stack

| Layer               | Technology        |
| ------------------- | ----------------- |
| Frontend            | React             |
| Build Tool          | Vite              |
| Styling             | Tailwind CSS      |
| Icons               | Lucide Icons      |
| Backend             | Python 3.12       |
| API Framework       | FastAPI           |
| ASGI Server         | Uvicorn           |
| Validation          | Pydantic          |
| Database            | MongoDB Atlas     |
| Authentication      | JWT               |
| Password Hashing    | bcrypt            |
| Email Verification  | SMTP + OTP        |
| OAuth               | Google OAuth      |
| Machine Learning    | scikit-learn      |
| Data Processing     | pandas            |
| Numerical Computing | NumPy             |
| API Documentation   | OpenAPI / Swagger |
| Backend Testing     | pytest            |
| Version Control     | Git / GitHub      |

---

# Repository Structure

The project structure may evolve as additional modules are implemented.

```text
IWS-LK-Service-Platform_web/
│
├── backend/
│   │
│   ├── app/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── routes/
│   │   ├── services/
│   │   │
│   │   └── ml/
│   │       ├── data_generator.py
│   │       ├── task_classifier.py
│   │       ├── worker_ranker.py
│   │       ├── price_estimator.py
│   │       ├── trust_fraud_engine.py
│   │       ├── demand_forecaster.py
│   │       ├── review_sentiment.py
│   │       └── career_recommender.py
│   │
│   ├── scripts/
│   │   └── create_admin.py
│   │
│   ├── tests/
│   │
│   ├── main.py
│   ├── requirements.txt
│   └── .env.example
│
├── frontend/
│   │
│   ├── src/
│   │   ├── components/
│   │   ├── context/
│   │   ├── pages/
│   │   ├── services/
│   │   │   └── api.js
│   │   ├── App.jsx
│   │   └── main.jsx
│   │
│   ├── public/
│   ├── package.json
│   └── .env.example
│
├── docs/
│   └── screenshots/
│
├── .gitignore
├── LICENSE
└── README.md
```

---

# Local Development Setup

## Prerequisites

Install:

* Python 3.12+
* Node.js 18+
* npm
* Git
* MongoDB Atlas or compatible MongoDB instance
* SMTP credentials for email verification
* Google OAuth credentials if Google Login is enabled

---

# 1. Clone the Repository

```bash
git clone https://github.com/YOUR_GITHUB_USERNAME/IWS-LK-Service-Platform.git

cd IWS-LK-Service-Platform
```

Replace the placeholder repository URL with the actual repository.

---

# 2. Backend Setup — Windows PowerShell

```powershell
cd backend

py -3.12 -m venv venv

.\venv\Scripts\Activate.ps1

python -m pip install --upgrade pip

pip install -r requirements.txt
```

Start FastAPI:

```powershell
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

---

# 3. Backend Setup — macOS/Linux

```bash
cd backend

python3.12 -m venv venv

source venv/bin/activate

python -m pip install --upgrade pip

pip install -r requirements.txt
```

Start FastAPI:

```bash
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

---

# Backend URLs

API:

```text
http://127.0.0.1:8000
```

Swagger:

```text
http://127.0.0.1:8000/docs
```

ReDoc:

```text
http://127.0.0.1:8000/redoc
```

---

# 4. Frontend Setup

Open a second terminal.

```bash
cd frontend

npm install

npm run dev
```

Frontend:

```text
http://localhost:5173
```

---

# Backend + Frontend Architecture

During local development:

```text
React / Vite
localhost:5173
       │
       │ REST API
       ▼
FastAPI
127.0.0.1:8000
       │
       ▼
MongoDB Atlas
```

---

# Connection Troubleshooting

If the browser shows:

```text
ERR_CONNECTION_REFUSED
```

for:

```text
127.0.0.1:8000
```

check:

1. Backend virtual environment is activated.
2. FastAPI dependencies are installed.
3. Uvicorn is running.
4. Port `8000` is available.
5. Frontend API URL is correct.
6. CORS allows the frontend origin.
7. MongoDB connection is available.

---

# Environment Configuration

Create local `.env` files using the `.env.example` templates.

Do not commit real `.env` files.

---

## Backend `.env`

Example:

```env
APP_ENV=development
APP_NAME=IWS.LK

FRONTEND_URL=http://localhost:5173

MONGODB_URI=mongodb+srv://YOUR_USERNAME:YOUR_PASSWORD@YOUR_CLUSTER/
DATABASE_NAME=iws_lk

JWT_SECRET_KEY=GENERATE_A_LONG_RANDOM_SECRET
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60

SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=YOUR_SMTP_EMAIL
SMTP_PASSWORD=YOUR_GMAIL_APP_PASSWORD
SMTP_FROM_EMAIL=YOUR_SMTP_EMAIL
SMTP_FROM_NAME=IWS.LK

GOOGLE_CLIENT_ID=YOUR_GOOGLE_CLIENT_ID
GOOGLE_CLIENT_SECRET=YOUR_GOOGLE_CLIENT_SECRET
GOOGLE_REDIRECT_URI=http://127.0.0.1:8000/auth/google/callback
```

---

# Frontend `.env`

```env
VITE_API_BASE_URL=http://127.0.0.1:8000

VITE_GOOGLE_CLIENT_ID=YOUR_GOOGLE_CLIENT_ID
```

---

# Secret Management

Never commit:

```text
.env
```

or credentials containing:

* MongoDB passwords;
* SMTP passwords;
* Gmail App Passwords;
* JWT secrets;
* Google OAuth client secrets;
* API keys.

Use:

```text
.env.example
```

for safe placeholders.

---

# Email OTP Configuration

IWS.LK uses six-digit OTP verification for email verification.

The intended flow is:

```text
Registration
     ↓
Generate OTP
     ↓
Store OTP securely
     ↓
Send OTP through SMTP
     ↓
User receives email
     ↓
Enter OTP
     ↓
Backend validates OTP
     ↓
Email verified
```

### Gmail SMTP

When Gmail is used, the SMTP password should be a **Google App Password**, not the normal Gmail account password.

Example:

```env
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=your-email@gmail.com
SMTP_PASSWORD=your-app-password
SMTP_FROM_EMAIL=your-email@gmail.com
SMTP_FROM_NAME=IWS.LK
```

The SMTP credentials must remain on the backend.

---

# OTP Security

OTP implementation is designed around:

* six-digit codes;
* short expiration periods;
* single-use verification;
* invalidation of previous OTPs;
* failed-attempt limits;
* resend cooldown;
* backend-side validation;
* secure credential handling.

The frontend must never be treated as the authority for OTP validity.

---

# Google OAuth Configuration

If Google Login is enabled, create a Web Application OAuth client in Google Cloud.

## Authorised JavaScript Origins

```text
http://localhost:5173
http://127.0.0.1:5173
```

## Authorised Redirect URIs

```text
http://127.0.0.1:8000/auth/google/callback
http://localhost:8000/auth/google/callback
```

The redirect URI must exactly match the backend callback configuration.

For production, configure separate HTTPS origins and redirect URLs.

---

# Administrator Setup

Administrator registration should not be publicly available.

Administrators should be created through a protected bootstrap process.

From the backend directory:

### Windows

```powershell
.\venv\Scripts\python.exe scripts/create_admin.py
```

### macOS/Linux

```bash
./venv/bin/python scripts/create_admin.py
```

The bootstrap process can create:

```text
SUPER_ADMIN
ADMIN
SUPPORT_ADMIN
```

Administrator login:

```text
http://localhost:5173/admin/login
```

---

# Recommended Production Administrator Controls

Before production:

* restrict `SUPER_ADMIN` creation;
* require backend role validation;
* rate-limit administrator login;
* maintain audit logs;
* enable MFA;
* restrict privileged operations;
* use least-privilege database access.

---

# API Overview

FastAPI automatically exposes OpenAPI documentation.

Swagger:

```text
http://127.0.0.1:8000/docs
```

The generated OpenAPI documentation should be treated as the source of truth for currently implemented endpoints.

---

## Core Endpoint Groups

| Endpoint Group   | Responsibility                                                  |
| ---------------- | --------------------------------------------------------------- |
| `/auth`          | Registration, login, OTP verification, password recovery, OAuth |
| `/users`         | User profile and account operations                             |
| `/tasks`         | Task creation, discovery, and lifecycle                         |
| `/applications`  | Worker applications and client decisions                        |
| `/workers`       | Worker profiles, availability, and recommendations              |
| `/clients`       | Client-related operations and dashboard data                    |
| `/notifications` | Notifications and read state                                    |
| `/messages`      | Job-related communication                                       |
| `/reviews`       | Reviews and feedback                                            |
| `/admin`         | Protected administrator operations                              |
| `/ai`            | AI/ML inference services                                        |

Endpoint availability may change as development continues.

---

# API Design Principles

The API should enforce:

* authentication;
* authorization;
* payload validation;
* role-based permissions;
* resource ownership;
* job-state validation;
* rate limits for sensitive operations;
* consistent response schemas;
* meaningful HTTP status codes.

The frontend should never bypass backend authorization.

---

# Testing and Quality

## Backend Tests

```bash
cd backend

pytest -q
```

Recommended backend test coverage:

* registration;
* login;
* email verification;
* OTP generation;
* OTP expiry;
* OTP attempt limits;
* JWT validation;
* role-based access;
* task creation;
* task validation;
* worker applications;
* assignment permissions;
* job-state transitions;
* notifications;
* reviews;
* invoices;
* administrator permissions;
* AI endpoint validation.

---

# Frontend Quality Checks

```bash
cd frontend

npm run lint

npm run build
```

If frontend tests are configured:

```bash
npm run test
```

---

# End-to-End Acceptance Test

A complete acceptance flow should eventually verify:

```text
1. Register client
        ↓
2. Verify email
        ↓
3. Login
        ↓
4. Open client dashboard
        ↓
5. Create task
        ↓
6. AI task understanding
        ↓
7. Worker discovers task
        ↓
8. Worker applies
        ↓
9. Client selects worker
        ↓
10. Start OTP
        ↓
11. Job execution
        ↓
12. Completion confirmation
        ↓
13. Invoice
        ↓
14. Review
        ↓
15. Notification
        ↓
16. Trust / intelligence update
```

---

# Security Design

## Authentication

The platform uses:

* bcrypt password hashing;
* JWT access tokens;
* token expiry;
* email verification;
* OTP-based verification;
* Google OAuth integration.

---

## Authorisation

Role-based access should be enforced on the backend.

Example roles:

```text
CLIENT
WORKER
BUSINESS
ADMIN
SUPER_ADMIN
SUPPORT_ADMIN
```

A user should only access resources they are authorised to access.

---

# API and Data Protection

The system should:

* validate every request;
* enforce resource ownership;
* reject invalid job-state transitions;
* protect authentication endpoints with rate limits;
* protect OTP endpoints from abuse;
* restrict upload file types;
* restrict upload sizes;
* avoid exposing precise worker/client locations unnecessarily;
* redact secrets from logs;
* use least-privilege database credentials;
* configure explicit CORS origins;
* use HTTPS in production.

---

# Responsible AI

AI features are designed as decision-support tools rather than unquestionable automated authorities.

The platform should:

* provide explanations for important recommendations;
* display confidence where appropriate;
* avoid protected attributes in worker ranking;
* allow correction of inaccurate profile information;
* provide human review for high-risk decisions;
* monitor model performance across languages;
* monitor regional performance;
* version datasets and models;
* document model limitations;
* avoid claiming guaranteed outcomes.

---

# ML Evaluation Strategy

No accuracy or performance claim should be published until it is generated through reproducible evaluation.

| Model                  | Primary Metrics                  | Additional Checks                 |
| ---------------------- | -------------------------------- | --------------------------------- |
| Task Classification    | Macro F1, Precision, Recall      | English / Tamil / Sinhala / Mixed |
| Entity Extraction      | Precision, Recall, F1            | Location and skill errors         |
| Worker Ranking         | Precision@K, Recall@K, NDCG@K    | Regional fairness                 |
| Price Estimation       | MAE, RMSE, Median Absolute Error | Interval coverage                 |
| Fraud Detection        | Precision, Recall, PR-AUC        | False-positive rate               |
| Sentiment Analysis     | Macro F1                         | Language and topic performance    |
| Demand Forecasting     | MAE, RMSE, MAPE                  | Seasonal backtesting              |
| Career Recommendations | Relevance / Acceptance Rate      | Opportunity fairness              |

---

# ML Pipeline Principles

```text
Raw Data
   ↓
Validation
   ↓
Cleaning
   ↓
Feature Engineering
   ↓
Train / Validation / Test Split
   ↓
Baseline Model
   ↓
Candidate Model
   ↓
Evaluation
   ↓
Error Analysis
   ↓
Model Versioning
   ↓
Deployment
   ↓
Monitoring
```

Important principles:

1. Prevent user/task data leakage.
2. Maintain versioned datasets.
3. Keep baseline models.
4. Evaluate across languages.
5. Evaluate across districts.
6. Track confidence.
7. Analyse failure cases.
8. Monitor model drift.
9. Keep human review for sensitive decisions.

Synthetic data may be useful for development, but it must not be used to make unsupported real-world performance claims.

---

# Multilingual Experience

IWS.LK is designed for:

```text
English — EN
Tamil   — TA
Sinhala — SI
```

The frontend should use shared translation keys rather than hard-coded text.

Every screen should provide translations for:

* navigation;
* headings;
* form labels;
* placeholders;
* validation messages;
* buttons;
* status labels;
* notifications;
* success messages;
* error messages;
* empty states;
* loading states;
* AI explanations.

Avoid displaying raw internal keys such as:

```text
availableJobs
completedTasks
welcomeBack
```

to users.

---

# Location-Aware Services

The platform is designed around Sri Lankan geographic context.

Potential location signals include:

* province;
* district;
* town;
* service area;
* approximate distance.

Location information should be handled carefully.

Precise addresses should not be exposed unnecessarily before assignment or confirmation.

---

# Demo Workflow

For a portfolio demonstration, the recommended story is:

## 1. Client Login

Demonstrate:

* secure login;
* JWT authentication;
* client dashboard.

---

## 2. Multilingual Task Creation

Create a realistic task using:

* English;
* Tamil;
* Sinhala.

---

## 3. AI Assistance

Demonstrate:

```text
Category
Urgency
Required Skills
Location
Price Guidance
Confidence
```

---

## 4. Worker Discovery

Show:

```text
Worker
Match Percentage
Skills
Experience
Rating
Trust Information
Recommendation Reasons
```

---

## 5. Worker Application

Switch to worker role and apply for the task.

---

## 6. Client Selection

Client reviews applicants and selects a worker.

---

## 7. Verified Job Lifecycle

Demonstrate:

```text
Assigned
   ↓
Start OTP
   ↓
In Progress
   ↓
Completion
   ↓
Confirmation
```

---

## 8. Trust Loop

Show:

```text
Invoice
   ↓
Review
   ↓
Notification
   ↓
Trust / Performance Update
```

---

## 9. Workforce Intelligence

Demonstrate future-facing features such as:

* demand insights;
* skill-gap recommendations;
* career recommendations.

---

# Recommended Screenshots

Store screenshots under:

```text
docs/screenshots/
```

Suggested screenshots:

| File                   | Screen                    |
| ---------------------- | ------------------------- |
| `login.png`            | Main authentication       |
| `client-dashboard.png` | Client dashboard          |
| `worker-dashboard.png` | Worker dashboard          |
| `task-discovery.png`   | Task discovery            |
| `post-task-ai.png`     | AI-assisted task creation |
| `job-lifecycle.png`    | Job lifecycle             |
| `worker-profile.png`   | Worker profile            |
| `admin-dashboard.png`  | Administrator dashboard   |

Only include screenshots from the actual working build.

---

# Deployment Checklist

Before public deployment:

### Application

* [ ] Replace placeholder repository links.
* [ ] Configure production frontend URL.
* [ ] Configure production backend URL.
* [ ] Configure HTTPS.
* [ ] Configure production CORS.
* [ ] Configure environment secrets.
* [ ] Disable development debug output.

### Database

* [ ] Configure production MongoDB.
* [ ] Use least-privilege credentials.
* [ ] Create required indexes.
* [ ] Configure backups.
* [ ] Avoid exposing database credentials.

### Authentication

* [ ] Rotate development secrets.
* [ ] Configure production JWT secret.
* [ ] Configure Google OAuth production URLs.
* [ ] Enable appropriate session/token protections.
* [ ] Enable MFA for administrators.

### Email

* [ ] Configure production SMTP.
* [ ] Verify sender identity.
* [ ] Test OTP delivery.
* [ ] Configure resend limits.
* [ ] Configure OTP expiration.
* [ ] Never expose SMTP credentials.

### Security

* [ ] Rate-limit login.
* [ ] Rate-limit OTP.
* [ ] Rate-limit password recovery.
* [ ] Restrict file uploads.
* [ ] Validate all API inputs.
* [ ] Audit privileged actions.
* [ ] Redact sensitive logs.

### AI/ML

* [ ] Version datasets.
* [ ] Evaluate models.
* [ ] Document limitations.
* [ ] Monitor drift.
* [ ] Evaluate language performance.
* [ ] Evaluate regional performance.
* [ ] Keep human review for high-risk decisions.

---

# Roadmap

## Phase 0 — Stability and Correctness

### Foundation

* React + Vite frontend
* FastAPI backend
* MongoDB Atlas integration
* JWT authentication
* Password hashing
* Email OTP foundation
* Client dashboard foundation
* Worker dashboard foundation
* Administrator foundation

### Stability

* Complete OTP email delivery validation
* Complete notification API consistency
* Resolve dashboard API contracts
* Centralised 401/session handling
* Strengthen validation
* Remove browser-console errors
* Improve API error handling
* Complete translation-key cleanup

---

# Phase 1 — Complete Marketplace Engine

* Complete job state machine
* Worker application workflow
* Worker selection
* Start OTP
* Completion OTP
* Before/after evidence
* Job-linked messaging
* Notifications
* Digital invoices
* Reviews
* Disputes
* Moderation
* Sandbox payments
* Complete English/Tamil/Sinhala translations

---

# Phase 2 — Core AI Models

* Multilingual task classification
* Entity extraction
* Explainable worker matching
* Fair-price regression
* Trust-score breakdown
* Fraud anomaly detection
* Versioned training datasets
* Model evaluation reports
* Schema-validated inference APIs

---

# Phase 3 — Advanced Workforce Intelligence

* Voice-assisted task creation
* Image-assisted task creation
* Review sentiment analysis
* Review topic mining
* District demand forecasting
* Service demand heatmaps
* Skill-gap recommendations
* Career recommendations
* Emergency service mode
* Production payment integration
* Advanced monitoring
* Privacy and safety controls

---

# Known Limitations

IWS.LK is still under active development.

Current limitations may include:

* AI model quality depends on available Sri Lankan service data.
* Synthetic data cannot prove real-world model performance.
* Multilingual NLP requires additional language-specific evaluation.
* Fair-price estimates are guidance rather than guaranteed prices.
* Trust scores should not replace human judgement.
* Fraud detection requires sufficient behavioural data.
* Location features require additional privacy controls.
* Payment workflows require further security and compliance review.
* Emergency-response functionality requires operational safeguards.
* Some marketplace workflows are still being integrated.
* API contracts may evolve while the system is under development.

---

# What This Project Demonstrates

IWS.LK demonstrates practical engineering across multiple areas.

## Full-Stack Engineering

* React;
* Vite;
* Tailwind CSS;
* FastAPI;
* MongoDB;
* REST APIs;
* OpenAPI.

## Authentication and Security

* JWT;
* bcrypt;
* email OTP;
* SMTP;
* Google OAuth;
* role-based access control;
* secure environment configuration.

## Marketplace Engineering

* multi-role workflows;
* task management;
* worker applications;
* job lifecycle;
* notifications;
* reviews;
* invoices;
* disputes.

## Artificial Intelligence

* NLP;
* multilingual classification;
* worker recommendation;
* explainable ranking;
* price estimation;
* anomaly detection;
* sentiment analysis;
* demand forecasting;
* career recommendations.

## Responsible AI

* explainability;
* confidence scoring;
* human review;
* fairness considerations;
* data minimisation;
* model evaluation;
* regional and language analysis.

## Product Engineering

The project is designed as a complete product rather than a collection of disconnected ML notebooks.

The intelligence layer is intended to operate inside a transactional system with:

```text
Users
Permissions
Tasks
Applications
Jobs
Payments
Notifications
Reviews
Trust
Analytics
AI
```

---

# Contributing

Contributions, issues, and feature suggestions are welcome.

### 1. Fork the repository

```bash
git fork
```

### 2. Create a feature branch

```bash
git checkout -b feature/your-feature
```

### 3. Make focused changes

Add tests where appropriate.

### 4. Run quality checks

Backend:

```bash
pytest -q
```

Frontend:

```bash
npm run lint
npm run build
```

### 5. Commit changes

```bash
git commit -m "feat: add your feature"
```

### 6. Push your branch

```bash
git push origin feature/your-feature
```

### 7. Open a Pull Request

Do not include:

* secrets;
* production credentials;
* personal information;
* private user data;
* unlicensed datasets.

---

# License

No public license is currently assumed.

Add a `LICENSE` file before publishing the repository publicly and update this section with the selected license.

Until a license is added, all rights remain with the project owner.

---

# Author

## Januka Karunakaran

**IWS.LK — AI-Powered Workforce Intelligence & Trusted Services Platform**

GitHub:

```text
https://github.com/YOUR_GITHUB_USERNAME
```

LinkedIn:

```text
https://www.linkedin.com/in/YOUR_LINKEDIN_USERNAME
```

Portfolio:

```text
https://YOUR_PORTFOLIO_URL
```

Replace all placeholder URLs with verified public profile links before publishing.

---

<div align="center">

## Built for Sri Lanka. Designed for Trust. Enhanced by Responsible AI.

**IWS.LK**

A smarter, safer, and more transparent digital ecosystem for local services and workforce growth.

</div>
```

