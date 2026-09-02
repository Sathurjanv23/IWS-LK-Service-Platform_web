IWS.LK — AI-Powered Workforce Intelligence & Trusted Services Platform

<div align="center">

A multilingual, AI-assisted service marketplace built for Sri Lanka

Connect clients with trusted local workers, manage the complete job lifecycle, and use data-driven intelligence for matching, pricing, trust, demand, and career growth.








Demo · Features · Architecture · Setup · Roadmap

</div>

Project Status

IWS.LK is under active development. The core marketplace, authentication, dashboards, task management, and administrator foundations are available. Advanced AI/ML, payment, emergency-response, and multimodal capabilities are being integrated in phases.

The status labels in this README are intentionally transparent:

Available — present in the current application or verified baseline.

In progress — partially implemented or currently being integrated.

Planned — part of the product roadmap and not presented as complete.

This distinction keeps the portfolio technically honest while showing the complete product vision.

Table of Contents

Overview

Problem Statement

Proposed Solution

Platform Capabilities

User Roles

End-to-End Job Lifecycle

AI and Machine Learning Layer

System Architecture

Technology Stack

Repository Structure

Local Development Setup

Environment Configuration

Google OAuth Configuration

Administrator Setup

API Overview

Testing and Quality

Security Design

ML Evaluation Strategy

Demo Workflow

Deployment Checklist

Roadmap

Known Limitations

What This Project Demonstrates

Contributing

License

Author

Overview

IWS.LK is a full-stack service marketplace and workforce intelligence platform designed for Sri Lanka. It helps clients discover and hire local workers while giving workers a trusted digital profile, access to relevant opportunities, transparent job tracking, and data-driven career guidance.

The platform combines:

a multilingual client and worker experience in English, Tamil, and Sinhala;

role-based workflows for clients, workers, businesses, and administrators;

secure identity, email verification, and job confirmation mechanisms;

location-aware task discovery across Sri Lankan districts and towns;

explainable AI for task understanding, worker recommendations, pricing, and trust;

workforce analytics for local demand, skill gaps, and income growth opportunities.

The goal is not only to list jobs. IWS.LK is designed to build a safer and more intelligent local-service ecosystem where users can understand who to hire, why they are recommended, what a fair price is, and how a job progresses from request to verified completion.

Problem Statement

Sri Lanka has a large informal and independent workforce, but clients and workers often face the same recurring difficulties:

clients struggle to find reliable workers nearby;

worker skills and service history are difficult to verify;

pricing is inconsistent and may be unfair to either party;

language differences create friction during task creation and communication;

informal jobs lack structured progress tracking, completion proof, and invoices;

skilled workers have limited access to demand insights and career guidance;

urgent service requests need faster, safer worker matching.

Traditional listing platforms mainly provide search and contact details. IWS.LK aims to add trust, workflow control, multilingual access, explainable recommendations, and workforce intelligence.

Proposed Solution

IWS.LK provides one connected workflow for the entire service journey:

A client describes a task in English, Tamil, or Sinhala.

The platform validates the task and identifies category, skills, urgency, and location.

A fair-price range is suggested using historical and contextual signals.

Suitable workers discover the task or are ranked for the client.

The client reviews applications and selects a worker.

Both parties follow a controlled job lifecycle with OTP verification.

Evidence, messages, notifications, invoices, and reviews remain linked to the job.

Trust signals improve future recommendations and platform safety.

Aggregated demand data supports worker skill development and career planning.

Platform Capabilities

Core Marketplace

Capability

Description

Status

Account registration and login

Role-aware account access for platform users

Available

Email verification

Six-digit OTP verification delivered through SMTP

Available

JWT authentication

Protected API access using signed access tokens

Available

Password security

Password hashing with bcrypt

Available

Client dashboard

Task, application, and completion summaries

Available

Worker dashboard

Available, applied, assigned, and completed job summaries

Available

Task posting and discovery

Create tasks and browse work by category and location

Available

Worker applications

Workers apply and clients review candidates

Available / evolving

Profile management

Identity, district, town, role, and worker information

Available / evolving

Notifications

User alerts linked to marketplace activity

Available / evolving

Administrator portal

Separate administrator authentication and management foundation

Available / evolving

Full job state machine

Draft → Open → Assigned → In Progress → Completed

In progress

Job start and completion OTP

Physical-presence confirmation for critical transitions

In progress

Before/after evidence

Photos and supporting proof attached to a job

Planned

Digital invoices

Itemised job records and downloadable invoices

In progress

Reviews and dispute handling

Post-job feedback, moderation, and resolution workflow

In progress

Sandbox payments

Safe payment lifecycle for development and demonstrations

Planned

Intelligence and Growth

Capability

Outcome

Status

Multilingual task understanding

Detect category, subcategory, urgency, and required skills

In progress

Explainable worker matching

Rank candidates and show the reasons behind each match

In progress

Fair-price estimation

Suggest an LKR price range instead of one unexplained value

In progress

Trust and fraud analysis

Present a 0–100 trust breakdown and flag unusual behaviour

In progress

Review sentiment analysis

Extract sentiment and service topics from feedback

Planned

Demand forecasting

Estimate district- and category-level service demand

Planned

Skill-gap recommendations

Suggest skills that could improve worker opportunities

Planned

Voice-assisted task creation

Convert multilingual speech into a structured task

Planned

Image-assisted task creation

Use an image as additional task context

Planned

Emergency service mode

Rapidly match urgent requests with nearby high-trust workers

Planned

User Roles

Client

create and manage service requests;

receive price guidance and worker recommendations;

review worker applications and trust information;

assign a worker and monitor the job timeline;

confirm job start and completion;

view invoices, submit reviews, and raise disputes.

Worker

create a service profile with skills and service areas;

discover relevant local tasks;

apply for work and track application status;

manage assigned and completed jobs;

build a trusted work history and performance record;

receive demand, skill-gap, and career-growth insights.

Business

publish or manage multiple service requirements;

coordinate recurring work and multiple workers;

track workforce activity and operational history;

access business-oriented reporting as the platform evolves.

Administrator

manage users, tasks, categories, disputes, and reports;

review risk flags and moderation queues;

monitor marketplace activity and system health;

access privileged functions through separate role checks;

use SUPER_ADMIN, ADMIN, or SUPPORT_ADMIN permissions.

End-to-End Job Lifecycle

stateDiagram-v2
    [*] --> Draft
    Draft --> Open: Client publishes
    Open --> Assigned: Client accepts worker
    Assigned --> InProgress: Start OTP verified
    InProgress --> AwaitingConfirmation: Worker submits completion
    AwaitingConfirmation --> Completed: Client confirms / OTP verified
    Open --> Cancelled: Client cancels
    Assigned --> Disputed: Issue reported
    InProgress --> Disputed: Issue reported
    Completed --> Reviewed: Review submitted

Important transitions are designed to be validated by the backend. The frontend must never be treated as the source of authority for role permissions or job status.

AI and Machine Learning Layer

IWS.LK follows a practical ML-first approach: begin with explainable, testable models that work with limited local data, then improve them as verified marketplace data grows.

1. Multilingual Task Understanding

Purpose: Convert free-form English, Tamil, Sinhala, or mixed-language task descriptions into structured marketplace data.

Proposed approach:

word and character TF-IDF features;

calibrated linear classifier for category and urgency;

multilingual keyword and entity extraction;

rule-assisted detection for locations, dates, prices, and skills;

confidence score with a manual fallback for uncertain predictions.

Outputs: category, subcategory, urgency, required skills, detected language, extracted location, and prediction confidence.

2. Explainable Worker Matching

Purpose: Rank suitable workers while showing clients why each person was recommended.

Candidate signals:

skill compatibility;

district and distance compatibility;

current availability;

experience and completed-job history;

rating and trust score;

response and completion behaviour;

price compatibility;

workload and fairness constraints.

The API should return both a match percentage and human-readable reasons such as: “Strong skill match, serves your district, and has reliable completion history.”

3. Fair-Price Estimation

Purpose: Provide transparent price guidance in Sri Lankan Rupees.

Candidate signals: category, subcategory, district, task scope, urgency, estimated duration, material needs, and historical completed-job prices.

The model returns a recommended range, expected midpoint, confidence, and important price factors. A range is safer and more realistic than presenting a single value as guaranteed.

4. Trust Score and Fraud Detection

Purpose: Improve marketplace safety without turning an ML score into an unexplained final judgement.

Candidate signals: verified profile data, completed jobs, reviews, cancellation patterns, disputes, repeated accounts, unusual application activity, device/session patterns, and payment anomalies.

The design combines deterministic rules with anomaly detection. High-risk decisions must remain reviewable by an authorised administrator.

5. Review Sentiment and Topic Mining

Analyses feedback for sentiment and service topics such as:

quality;

punctuality;

pricing;

communication;

professionalism.

This provides more meaningful insight than a star rating alone.

6. Geographic Demand Forecasting

Aggregates privacy-aware task activity by district, town, category, and time period to identify:

growing service categories;

seasonal changes;

high-demand and low-supply areas;

potential training and workforce-development opportunities.

7. Skill-Gap and Career Recommendations

Compares a worker's current profile with local demand to recommend realistic next steps, for example:

an adjacent high-demand skill;

a certification or portfolio improvement;

a nearby district with stronger demand;

profile changes that may improve matching quality.

AI outputs are recommendations, not guarantees. Predictions should display confidence or contributing factors and allow human review where appropriate.

System Architecture

flowchart TD
    UI[React + Vite Web App] --> API[FastAPI REST API]
    API --> AUTH[Authentication and RBAC]
    API --> MARKET[Marketplace Services]
    API --> AI[AI and ML Services]
    AUTH --> DB[(MongoDB Atlas)]
    MARKET --> DB
    AI --> DB
    AUTH --> MAIL[SMTP and OAuth Providers]
    MARKET --> STORE[Evidence and Invoice Storage]

Request Flow

sequenceDiagram
    participant User
    participant React
    participant FastAPI
    participant MongoDB
    participant ML

    User->>React: Submit task or action
    React->>FastAPI: Authenticated API request
    FastAPI->>FastAPI: Validate role and payload
    FastAPI->>ML: Request prediction if required
    ML-->>FastAPI: Score, range, or recommendation
    FastAPI->>MongoDB: Persist authorised change
    MongoDB-->>FastAPI: Updated record
    FastAPI-->>React: Structured response
    React-->>User: Status and explanation

Technology Stack

Layer

Technologies

Frontend

React, Vite, Tailwind CSS, Lucide Icons, JavaScript/JSX

Backend

Python 3.12, FastAPI, Uvicorn, Pydantic

Database

MongoDB Atlas

Authentication

JWT with python-jose, bcrypt, email OTP, Google OAuth integration

Email

Gmail SMTP or another configured SMTP provider

Machine Learning

scikit-learn 1.6.1, pandas 2.2.3, NumPy 1.26.4

API Style

REST with OpenAPI documentation

Testing

pytest and project-configured frontend test/lint tools

Development

Git, GitHub, VS Code

Repository Structure

The exact structure may evolve as modules are completed.

IWS-LK-Service-Platform_web/
├── backend/
│   ├── app/
│   │   ├── ml/
│   │   │   ├── data_generator.py
│   │   │   ├── task_classifier.py
│   │   │   ├── worker_ranker.py
│   │   │   ├── price_estimator.py
│   │   │   ├── trust_fraud_engine.py
│   │   │   ├── demand_forecaster.py
│   │   │   ├── review_sentiment.py
│   │   │   └── career_recommender.py
│   │   ├── routes/
│   │   │   ├── ai_routes.py
│   │   │   ├── auth_routes.py
│   │   │   ├── client_routes.py
│   │   │   ├── task_routes.py
│   │   │   └── worker_routes.py
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   └── core/
│   ├── scripts/
│   │   └── create_admin.py
│   ├── tests/
│   ├── main.py
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── context/
│   │   │   └── LanguageContext.jsx
│   │   ├── pages/
│   │   ├── services/
│   │   │   └── api.js
│   │   ├── App.jsx
│   │   └── main.jsx
│   ├── public/
│   ├── package.json
│   └── .env.example
├── docs/
│   └── screenshots/
├── .gitignore
├── LICENSE
└── README.md

Do not commit virtual environments, trained-model caches, uploaded user evidence, or secret .env files.

Local Development Setup

Prerequisites

Python 3.12+

Node.js 18+ and npm

MongoDB Atlas account or a compatible MongoDB instance

SMTP credentials for email delivery

Google Cloud OAuth credentials if Google Login is enabled

Git

1. Clone the Repository

git clone https://github.com/YOUR_GITHUB_USERNAME/IWS-LK-Service-Platform.git
cd IWS-LK-Service-Platform

Replace the example URL with the real repository URL.

2. Start the Backend — Windows PowerShell

cd backend
py -3.12 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000

3. Start the Backend — macOS/Linux

cd backend
python3.12 -m venv venv
source venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000

Backend URLs:

API: http://127.0.0.1:8000

Swagger UI: http://127.0.0.1:8000/docs

ReDoc: http://127.0.0.1:8000/redoc

4. Start the Frontend

Open a second terminal:

cd frontend
npm install
npm run dev

Frontend URL:

http://localhost:5173

Connection Troubleshooting

If the browser shows ERR_CONNECTION_REFUSED for 127.0.0.1:8000, the frontend is running but FastAPI is not reachable. Confirm that:

the backend virtual environment is active;

dependencies were installed without errors;

Uvicorn is running on port 8000;

VITE_API_BASE_URL matches the backend address;

the configured frontend origins are allowed by backend CORS settings.

Environment Configuration

Create local .env files from committed .env.example templates. Variable names must match the implementation in the repository.

Backend Example — backend/.env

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
SMTP_PASSWORD=YOUR_APP_PASSWORD
SMTP_FROM_EMAIL=YOUR_SMTP_EMAIL

GOOGLE_CLIENT_ID=YOUR_GOOGLE_CLIENT_ID
GOOGLE_CLIENT_SECRET=YOUR_GOOGLE_CLIENT_SECRET
GOOGLE_REDIRECT_URI=http://127.0.0.1:8000/auth/google/callback

Frontend Example — frontend/.env

VITE_API_BASE_URL=http://127.0.0.1:8000
VITE_GOOGLE_CLIENT_ID=YOUR_GOOGLE_CLIENT_ID

Secret Handling Rules

Never commit .env files.

Never place passwords, JWT secrets, SMTP app passwords, database credentials, or OAuth client secrets in the README.

Keep only safe placeholder values in .env.example.

Rotate any credential accidentally committed to Git history.

Use different credentials and redirect URLs for development and production.

Google OAuth Configuration

Create a Web application OAuth client in Google Cloud.

Recommended local development values:

Authorised JavaScript Origins

http://localhost:5173
http://127.0.0.1:5173

Authorised Redirect URIs

http://127.0.0.1:8000/auth/google/callback
http://localhost:8000/auth/google/callback

The redirect URI must exactly match the callback route used by the backend, including scheme, host, port, and path. Add the final HTTPS frontend and backend domains separately when deploying.

Administrator Setup

Administrators must be created through a protected bootstrap process. There should be no public administrator registration form.

From the backend directory on Windows:

.\venv\Scripts\python.exe scripts\create_admin.py

On macOS/Linux:

./venv/bin/python scripts/create_admin.py

The script prompts for:

first and last name;

administrator email;

role: SUPER_ADMIN, ADMIN, or SUPPORT_ADMIN;

a strong password entered without displaying it.

Administrator login:

http://localhost:5173/admin/login

Recommended Production Controls

allow the first SUPER_ADMIN only through a one-time bootstrap command;

restrict creation of additional administrators to a SUPER_ADMIN;

require backend role checks on every administrator endpoint;

rate-limit administrator login attempts;

enable audit logging for privileged actions;

require MFA before a public production launch.

API Overview

FastAPI automatically exposes interactive OpenAPI documentation at /docs while the backend is running.

Core Endpoint Groups

Group

Example responsibility

/auth

registration, login, verification, password recovery, OAuth

/users

authenticated user profile and account settings

/tasks

task creation, discovery, lifecycle actions, evidence

/applications

worker applications and client decisions

/workers

worker profiles, availability, recommendations, trust data

/clients

client dashboard, bookmarks, invoices, emergency requests

/notifications

user notification list and read state

/messages

job-linked communication

/reviews

ratings, reviews, and sentiment workflow

/admin

protected administration and moderation operations

/ai

ML inference and workforce-intelligence endpoints

Proposed AI Endpoints

POST /ai/task-understanding
POST /ai/worker-recommendations
POST /ai/price-estimate
POST /ai/risk-score
GET  /ai/demand-forecast
GET  /ai/skill-recommendations
POST /ai/sentiment-analysis
POST /ai/emergency-match

Endpoint availability depends on the active implementation phase. Treat generated OpenAPI documentation as the source of truth for the current build.

Example AI Response Shape

{
  "prediction": {
    "category": "Electrical Services",
    "urgency": "high",
    "confidence": 0.91
  },
  "required_skills": ["wiring", "fault diagnosis"],
  "price_guidance_lkr": {
    "minimum": 4500,
    "recommended": 6000,
    "maximum": 7500
  },
  "explanation": [
    "Urgent same-day request",
    "Electrical fault diagnosis required",
    "Price adjusted for the selected district"
  ]
}

This is an illustrative contract. Keep the README example synchronised with the actual API schema.

Testing and Quality

Backend

cd backend
pytest -q

Recommended coverage:

authentication and email verification;

JWT expiry and role-based access control;

task payload and location validation;

permitted and rejected job-state transitions;

OTP generation, expiry, attempt limits, and one-time use;

application and assignment permissions;

AI endpoint input validation and output schema;

invoice, review, dispute, and notification permissions;

administrator access boundaries.

Frontend

Use the scripts configured in frontend/package.json:

cd frontend
npm run lint
npm run build

If automated frontend tests are configured:

npm run test

End-to-End Acceptance Flow

Register and verify a client account.

Register and verify a worker account.

Create a task using English, Tamil, or Sinhala input.

Validate category, urgency, location, and price guidance.

Apply as a worker and accept the application as the client.

Verify the start OTP and move the task to IN_PROGRESS.

Submit completion evidence and confirm completion.

Generate or view the invoice.

Submit a review and verify the sentiment workflow.

Confirm that dashboards and notifications show consistent state.

Security Design

Authentication and Authorisation

bcrypt password hashing;

signed JWT access tokens with expiry;

verified-email requirements for sensitive actions;

one-time and time-limited OTP values;

role checks enforced by the API;

separate administrator entry point;

auditable privileged operations.

API and Data Protection

validate all request payloads with typed schemas;

reject invalid task-state transitions server-side;

apply rate limits to login, OTP, password reset, and AI endpoints;

restrict uploads by file type and size;

avoid exposing exact worker or client locations before assignment;

redact secrets and personal data from logs;

create least-privilege database and deployment accounts;

configure CORS with explicit trusted origins;

use HTTPS and secure cookies or hardened token storage in production.

Responsible AI

show factors or explanations for important scores;

monitor language and district-level performance differences;

avoid using protected personal traits for ranking;

allow correction of inaccurate profile data;

keep human review for fraud, suspension, and dispute decisions;

version datasets and models for reproducibility;

collect user data only with a clear operational purpose.

ML Evaluation Strategy

No accuracy value should be published until it is produced by a reproducible evaluation on a versioned hold-out dataset.

Model

Primary Metrics

Additional Checks

Task classification

Macro F1, per-class precision and recall

Results by English, Tamil, Sinhala, and mixed input

Entity extraction

Entity-level precision, recall, F1

Location and skill error analysis

Worker ranking

Precision@K, Recall@K, NDCG@K

Explanation validity and regional fairness

Price estimation

MAE, RMSE, median absolute error

Interval coverage and district/category slices

Trust/fraud detection

Precision, recall, PR-AUC, false-positive rate

Manual-review burden and drift

Review sentiment

Macro F1 and confusion matrix

Results by language and topic

Demand forecasting

MAE, RMSE, MAPE where appropriate

Seasonal and district-level backtesting

Career recommendations

Offline relevance and acceptance rate

Opportunity fairness and outcome tracking

ML Pipeline Principles

Validate raw records and remove unsafe or corrupted examples.

Split data to prevent the same user or task leaking across train and test sets.

Keep a simple rules or frequency baseline.

Train the candidate model using versioned configuration.

Evaluate by class, language, district, and time period.

Save the model together with feature definitions and metadata.

Load the model once during application startup.

Monitor confidence, failure cases, and drift after deployment.

Synthetic Sri Lankan examples may help bootstrap development, but final performance claims must use representative, consented, and carefully reviewed data.

Multilingual Experience

The frontend language system is designed around shared translation keys rather than hard-coded page text.

Supported interface languages:

English (EN)

Tamil — தமிழ் (TA)

Sinhala — සිංහල (SI)

Every new screen should include translations for:

navigation and headings;

form labels, placeholders, and validation;

status names and action buttons;

empty, loading, success, and error states;

notifications and confirmation messages;

AI explanations and price guidance.

Avoid displaying raw internal keys such as availableJobs, completedTasks, or welcomeBack in the user interface. Translation keys should always resolve to readable text.

Demo Workflow

For a portfolio demonstration, use a short story that shows both engineering depth and real-world value:

Client login — show secure authentication and the client dashboard.

Multilingual task creation — enter a realistic service request in Tamil or Sinhala.

AI assistance — display the detected category, urgency, skills, and fair-price range.

Worker discovery — show recommended workers with match percentage and explanation.

Worker application — switch roles and apply for the task.

Client selection — accept the worker and create the assignment.

Verified job lifecycle — demonstrate start OTP, progress state, and completion confirmation.

Trust loop — show invoice, review, trust-score update, and notification history.

Workforce intelligence — show demand or skill-gap insights as the forward-looking feature.

Recommended Screenshots

Add current screenshots to docs/screenshots/ and include only pages that work in the recorded build:

Suggested file

Screen

login.png

Main authentication page

client-dashboard.png

Client statistics and recent tasks

worker-dashboard.png

Worker job and application overview

task-discovery.png

Search, category, and district filters

post-task-ai.png

AI-assisted task composer

job-lifecycle.png

Assigned or in-progress job workflow

worker-profile.png

Skills, performance, and trust information

admin-dashboard.png

Protected administration portal

After adding the files, place a compact screenshot gallery near the top of this README.

Deployment Checklist

Before a public demo or production deployment:

replace all placeholder links and repository names;

confirm backend and frontend production URLs;

restrict CORS to approved HTTPS domains;

move secrets to the deployment provider's secret manager;

rotate all development passwords and OAuth secrets;

configure production Google OAuth origins and callbacks;

create MongoDB indexes and least-privilege credentials;

disable development debug output;

enable structured logs, health checks, and error monitoring;

add rate limiting and upload constraints;

run backend tests, frontend linting, and production build;

verify all three interface languages;

seed only non-sensitive demonstration data;

publish model metrics only after reproducible evaluation;

add a privacy policy, terms, support channel, and data-retention policy.

Roadmap

Phase 0 — Stability and Correctness

React and FastAPI application foundation

MongoDB integration

JWT and password-hashing foundation

Email OTP foundation

Client and worker dashboard foundation

Administrator bootstrap foundation

complete UI label and translation-key cleanup

complete centralised 401/session handling

strengthen task, location, and status validation

eliminate browser-console errors and warning noise

Phase 1 — Complete Marketplace Engine

enforce the complete job state machine

complete worker application and selection flows

add start and completion OTP verification

add before/after evidence uploads

complete notifications and job-linked messaging

add invoices, reviews, disputes, and moderation

integrate sandbox payments

complete English, Tamil, and Sinhala dictionaries

Phase 2 — Core AI Models

multilingual task classification and entity extraction

hybrid explainable worker matching

dynamic fair-price regression with confidence range

trust-score breakdown and fraud anomaly detection

versioned training data and evaluation reports

monitored and schema-validated AI inference endpoints

Phase 3 — Advanced Workforce Intelligence

voice- and image-assisted task composer

review sentiment and topic mining

district/category demand forecasting and heatmap

worker skill-gap and career recommendations

emergency service mode with high-trust matching

production payments, observability, privacy, and safety controls

Known Limitations

AI model quality depends on the size, representativeness, and cleanliness of available Sri Lankan service data.

Synthetic data is useful for prototyping but cannot prove real-world model performance.

Tamil, Sinhala, English, and mixed-language text require separate error analysis.

Fair-price guidance can support negotiation but cannot guarantee a final market price.

Trust and fraud scores must support human judgement, not automatically replace it.

Location features require privacy controls and must not expose precise addresses too early.

Payment, emergency, and high-risk workflows need additional legal, operational, and security review before production use.

What This Project Demonstrates

For engineering teams and recruiters, IWS.LK demonstrates practical experience across:

full-stack architecture with React, FastAPI, and MongoDB;

REST API design, validation, and OpenAPI documentation;

JWT authentication, email verification, OAuth, and role-based access;

stateful marketplace and multi-role workflow design;

multilingual user-interface architecture;

explainable recommendation and pricing systems;

applied ML model design and evaluation planning;

data privacy, responsible AI, fraud-risk, and trust considerations;

testing, deployment readiness, and product-oriented problem solving;

designing technology for a specific local economic and language context.

This is not presented as a collection of disconnected ML notebooks. The intelligence layer is designed to operate inside a real transactional product with users, permissions, state transitions, auditability, and measurable outcomes.

Contributing

Contributions, issues, and feature suggestions are welcome.

Fork the repository.

Create a branch: git checkout -b feature/your-feature.

Make focused changes and add tests where appropriate.

Run the backend tests and frontend quality checks.

Commit with a clear message.

Push the branch and open a pull request.

Please do not include secrets, production data, personal information, or unlicensed datasets in contributions.

License

No public license is assumed by this README. Add a LICENSE file before publishing and update this section with the selected licence. Until then, all rights remain with the project owner.

Author

Januka Karunakaran

GitHub: https://github.com/YOUR_GITHUB_USERNAME

LinkedIn: https://www.linkedin.com/in/YOUR_LINKEDIN_USERNAME

Portfolio: https://YOUR_PORTFOLIO_URL

Replace the placeholder links with verified public profile URLs before publishing.

<div align="center">

Built for Sri Lanka. Designed for trust. Enhanced by responsible AI.

If this project is useful, consider starring the repository and sharing feedback.

</div>
