# IWS.LK — AI-Powered Workforce Intelligence & Trusted Services Platform

<div align="center">

### **Trusted Workers. Smarter Services. Better Opportunities.**

**A multilingual, AI-powered service marketplace and workforce intelligence platform built specifically for Sri Lanka.**

Connect clients with trusted local workers, manage the complete job lifecycle, and use AI-driven intelligence for worker matching, fair pricing, trust analysis, demand forecasting, and career development.

</div>

---

## 🚀 Project Status

> **IWS.LK is under active development.**

The current platform provides the foundation for authentication, role-based access control, marketplace workflows, dashboards, task management, notifications, administrator operations, and MongoDB-backed services.

Advanced capabilities such as complete OTP email delivery, intelligent notifications, full job-state enforcement, payment integration, and advanced AI/ML services are being progressively integrated.

The project clearly distinguishes between currently implemented functionality and future product vision.

### Status Definitions

| Status          | Meaning                                                       |
| --------------- | ------------------------------------------------------------- |
| **Available**   | Implemented and available in the current application          |
| **In Progress** | Partially implemented or currently being integrated/validated |
| **Planned**     | Future roadmap capability                                     |

---

# 📌 Overview

**IWS.LK** is a full-stack, AI-powered workforce intelligence and trusted services marketplace designed for the Sri Lankan market.

The platform enables clients to discover, compare, hire, and manage trusted local workers while giving workers a digital platform to showcase their skills, discover relevant opportunities, build verified work histories, and receive data-driven career insights.

Unlike traditional service directories that mainly provide a simple:

```text
Search → Contact → Offline Communication
```

IWS.LK introduces a complete digital workflow:

```text
Discover
   ↓
Post Task
   ↓
AI Requirement Understanding
   ↓
Smart Worker Matching
   ↓
Trust & Skill Analysis
   ↓
Fair Price Estimation
   ↓
Worker Selection
   ↓
Job Management
   ↓
Progress Tracking
   ↓
Completion Verification
   ↓
Review & Reputation
   ↓
AI Workforce Intelligence
```

The long-term goal is to create a trusted digital workforce ecosystem connecting **clients, skilled workers, businesses, and workforce intelligence** across Sri Lanka.

---

# 🎯 Problem Statement

Sri Lanka has a large population of independent, informal, freelance, and service-based workers. However, discovering trustworthy workers and accessing consistent employment opportunities remains difficult.

## Challenges for Clients

* Difficulty finding reliable workers nearby.
* Limited visibility into worker skills and experience.
* Inconsistent service pricing.
* Lack of structured job management.
* Limited mechanisms for verifying job progress and completion.
* Language barriers when describing service requirements.
* Difficulty comparing multiple workers objectively.
* Lack of reliable trust and safety indicators.
* Limited information about expected service prices.

## Challenges for Workers

* Difficulty discovering suitable local opportunities.
* Limited digital representation of skills and experience.
* Lack of verified digital work history.
* Difficulty building professional credibility.
* Limited visibility into local service demand.
* Difficulty identifying valuable skills to learn next.
* Limited access to data-driven career guidance.

## Limitations of Traditional Platforms

Traditional service directories generally follow:

```text
Search → Contact → Offline Communication
```

This creates several problems:

* No intelligent matching.
* No structured job lifecycle.
* Limited verification.
* No AI-powered price guidance.
* Weak trust mechanisms.
* Limited workforce analytics.
* No personalized career intelligence.

---

# 💡 Proposed Solution

IWS.LK transforms the traditional service marketplace into an **AI-assisted workforce ecosystem**.

The platform combines:

### 🧑‍🔧 Trusted Service Marketplace

Connect clients with suitable local workers based on skills, location, availability, experience, ratings, and trust signals.

### 🤖 AI-Powered Matching

Analyze client requirements and recommend the most suitable workers instead of relying only on keyword search.

### 💰 Fair Price Intelligence

Estimate reasonable service prices using historical jobs, location, service category, complexity, and market signals.

### 🛡️ Trust & Safety Intelligence

Use verification, ratings, work history, behavioral signals, and fraud-risk indicators to improve marketplace trust.

### 📊 Workforce Intelligence

Analyze demand, skills, locations, services, and market trends to understand Sri Lanka's evolving workforce.

### 🎓 Career Intelligence

Help workers identify skill gaps and recommend skills that can improve their future opportunities.

---

# 🌟 Platform Capabilities

## 1. 🔐 Secure Authentication

* Email/password authentication.
* Google OAuth.
* OTP verification.
* JWT-based authentication.
* Role-based authorization.
* Secure account management.
* Account verification and activation workflows.

---

## 2. 👥 Role-Based Platform

IWS.LK supports multiple platform roles.

### Client

Clients can:

* Create service requests.
* Describe requirements.
* Select preferred locations.
* Discover recommended workers.
* Compare worker profiles.
* Manage active jobs.
* Track job progress.
* Review completed services.

### Worker

Workers can:

* Create professional profiles.
* Add skills and experience.
* Set service categories.
* Discover suitable tasks.
* Apply/respond to jobs.
* Manage active jobs.
* Build verified work history.
* Receive ratings and reviews.
* Access career insights.

### Admin

Administrators can:

* Manage users.
* Verify workers.
* Monitor tasks.
* Manage categories.
* Monitor platform activity.
* Review reports.
* Manage trust and safety operations.
* Monitor system intelligence.

---

# 🧠 AI and Machine Learning Layer

AI is a core component of IWS.LK rather than simply an additional feature.

## AI Requirement Understanding

The system analyzes natural-language service requests to identify:

* Service category.
* Required skills.
* Task complexity.
* Location.
* Urgency.
* Estimated duration.
* Relevant worker attributes.

Example:

```text
"I need someone to repair my washing machine
near Kandy tomorrow."

        ↓ AI Analysis

Category: Appliance Repair
Location: Kandy
Urgency: Medium
Required Skill: Washing Machine Repair
Preferred Date: Tomorrow
```

---

# 🤝 Intelligent Worker Matching

Instead of showing workers only through basic search, IWS.LK can calculate a recommendation score based on multiple factors:

```text
Worker Recommendation Score
        =
Skill Match
+ Location Match
+ Availability
+ Experience
+ Rating
+ Reliability
+ Price Compatibility
+ Trust Signals
```

The platform should also provide an explanation for recommendations.

Example:

> **Recommended because:**
> 94% skill match, 3.2 km away, 4.8 rating, 47 completed jobs, and available on the requested date.

This makes AI recommendations more transparent and explainable.

---

# 💰 Fair Price Estimation

IWS.LK aims to provide clients and workers with realistic price guidance.

Potential factors include:

* Service category.
* Task complexity.
* Location.
* Historical job prices.
* Required skills.
* Estimated duration.
* Material requirements.
* Current demand.

Example:

```text
Estimated Service Price

LKR 4,500 – 6,500

Confidence: Medium

Factors:
• Service type
• Location
• Historical jobs
• Task complexity
```

The system should present estimates as **guidance rather than guaranteed prices**.

---

# 🛡️ Trust & Fraud Intelligence

Trust is a major part of the IWS.LK platform.

Potential trust signals include:

* Identity verification.
* Skill verification.
* Completed jobs.
* Customer ratings.
* Review history.
* Account age.
* Cancellation patterns.
* Suspicious activity.
* Complaint history.
* Platform behavior.

The system can generate a trust indicator such as:

```text
Trust Profile

Identity: Verified
Skills: Verified
Completed Jobs: 52
Rating: 4.8 / 5
Reliability: High
```

AI-assisted risk detection can help administrators identify suspicious behavior while keeping human review in the loop.

---

# 📍 Location-Aware Services

IWS.LK is designed for the Sri Lankan local-service environment.

Location intelligence can be used for:

* Nearby worker discovery.
* Distance estimation.
* Service availability.
* Location-based pricing.
* Local demand analysis.
* Regional workforce intelligence.

Example:

```text
Client Location
      ↓
Nearby Workers
      ↓
Skill Filtering
      ↓
Availability
      ↓
Trust Filtering
      ↓
AI Ranking
```

---

# 🔔 Notifications

The platform supports notifications for important marketplace events.

Examples:

* New task created.
* Worker application received.
* Worker selected.
* Job accepted.
* Job status changed.
* Task completed.
* Review requested.
* Administrative verification.
* Important account notifications.

---

# 🔄 End-to-End Job Lifecycle

IWS.LK manages the complete service lifecycle.

```text
1. Client Creates Task
          ↓
2. AI Understands Requirement
          ↓
3. Suitable Workers Identified
          ↓
4. Workers Respond / Apply
          ↓
5. Client Compares Workers
          ↓
6. Worker Selected
          ↓
7. Job Accepted
          ↓
8. Job Started
          ↓
9. Job In Progress
          ↓
10. Job Completed
          ↓
11. Completion Verified
          ↓
12. Review & Rating
          ↓
13. Work History Updated
          ↓
14. AI Intelligence Updated
```

This creates structured and measurable marketplace data.

---

# 📊 Workforce Intelligence

One of the most important differentiators of IWS.LK is its workforce intelligence layer.

The platform can analyze:

* Most requested services.
* High-demand locations.
* Worker availability.
* Skill shortages.
* Average service prices.
* Job completion rates.
* Emerging service categories.
* Seasonal demand.
* Worker performance.
* Skill trends.

Example:

```text
Workforce Insight

High-demand skill:
Air Conditioning Repair

High-demand region:
Western Province

Demand trend:
↑ Increasing

Recommendation:
Workers with electrical and
HVAC skills may have stronger
future opportunities.
```

---

# 🎓 AI Career & Skill Intelligence

IWS.LK can help workers understand what skills they should develop next.

The recommendation engine can consider:

```text
Current Skills
      +
Local Job Demand
      +
Market Trends
      +
Worker Experience
      ↓
Recommended Skills
```

Example:

> You are currently strong in electrical repair.
> Based on increasing demand in your region, learning **solar installation** and **smart-home systems** may improve your future opportunities.

---

# 🌐 Multilingual Experience

Sri Lanka has a multilingual population.

IWS.LK is designed to support:

* 🇱🇰 Sinhala
* 🇱🇰 Tamil
* 🇬🇧 English

Users should be able to create tasks and interact with the platform in their preferred language.

AI can assist with:

* Requirement understanding.
* Translation.
* Category identification.
* Worker matching.
* Notifications.
* Search interpretation.

The objective is to reduce language barriers between clients and workers.

---

# 🏗️ System Architecture

```text
                    IWS.LK PLATFORM

                         USERS
                           │
                           ▼
                ┌────────────────────┐
                │   Next.js Frontend │
                │                    │
                │ Client Dashboard   │
                │ Worker Dashboard   │
                │ Admin Dashboard    │
                └─────────┬──────────┘
                          │
                    REST API / WS
                          │
                          ▼
                ┌────────────────────┐
                │ Spring Boot Backend│
                │                    │
                │ Authentication     │
                │ Authorization      │
                │ Marketplace        │
                │ Tasks              │
                │ Notifications      │
                │ Admin Operations   │
                └─────────┬──────────┘
                          │
                 ┌────────┴────────┐
                 ▼                 ▼
        ┌────────────────┐  ┌─────────────────┐
        │    MongoDB     │  │ Python ML       │
        │                │  │ Service         │
        │ Users          │  │                 │
        │ Tasks          │  │ Matching        │
        │ Jobs           │  │ Pricing         │
        │ Reviews        │  │ Trust Analysis  │
        │ Notifications  │  │ Demand Forecast │
        └────────────────┘  │ Skill Recommend │
                            └─────────────────┘
```

---

# 🛠️ Technology Stack

## Frontend

* Next.js
* React
* TypeScript
* Tailwind CSS
* Responsive UI
* Modern dashboard architecture

## Backend

* Java
* Spring Boot
* Spring Security
* REST APIs
* JWT Authentication
* Google OAuth

## Database

* MongoDB
* MongoDB Atlas

## AI / ML

* Python
* Machine Learning
* Natural Language Processing
* Recommendation Systems
* Predictive Analytics

## Development Tools

* Git
* GitHub
* VS Code
* IntelliJ IDEA
* Postman

---

# 📁 Repository Structure

```text
IWS.LK/
│
├── frontend/
│   ├── app/
│   ├── components/
│   ├── lib/
│   ├── hooks/
│   └── public/
│
├── backend/
│   ├── src/
│   │   └── main/
│   │       └── java/
│   ├── pom.xml
│   └── application.properties
│
├── ml-service/
│   ├── app/
│   ├── models/
│   ├── requirements.txt
│   └── main.py
│
├── docs/
│
├── .gitignore
└── README.md
```

---

# ⚙️ Local Development Setup

## Prerequisites

Install:

* Node.js
* npm
* Java JDK
* Maven
* Python
* MongoDB / MongoDB Atlas
* Git

## Frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend:

```text
http://localhost:3000
```

## Backend

```bash
cd backend
mvn spring-boot:run
```

Backend:

```text
http://localhost:8080
```

## ML Service

```bash
cd ml-service
pip install -r requirements.txt
uvicorn app.main:app --reload
```

---

# 🔐 Environment Configuration

Sensitive configuration must never be committed to Git.

Example:

```env
MONGODB_URI=your_mongodb_connection_string
JWT_SECRET=your_secure_jwt_secret
GOOGLE_CLIENT_ID=your_google_client_id
GOOGLE_CLIENT_SECRET=your_google_client_secret
ML_SERVICE_URL=http://localhost:8000
```

Use environment variables or secure secret management in production.

---

# 🔑 Google OAuth Configuration

Google OAuth should be configured through Google Cloud Console.

The application should use:

```text
Google Login
     ↓
Google Authentication
     ↓
Backend Validation
     ↓
Existing User?
   ↙       ↘
 Yes       No
 ↓          ↓
JWT       Registration Flow
```

Security requirements:

* Never expose the Google Client Secret in the frontend.
* Validate Google identity on the backend.
* Never trust a client-provided role.
* Do not allow public admin registration.
* Do not place authentication tokens in URL query parameters.
* Existing account roles must not be overwritten automatically.

---

# 🛡️ Security Design

IWS.LK follows a backend-authoritative security model.

### Authentication

JWT-based authentication is used for protected application access.

### Authorization

Access is controlled using role-based authorization.

Example:

```text
CLIENT
WORKER
ADMIN
```

Sensitive administrative APIs must require administrator privileges.

### Security Principles

* Backend validates authorization.
* Passwords are securely hashed.
* Secrets are stored outside source control.
* API input is validated.
* User roles are not trusted from frontend requests.
* Authentication tokens are protected.
* Administrative operations are restricted.
* Account verification is enforced where required.

---

# 🤖 Responsible AI

AI recommendations should assist users rather than make irreversible decisions without oversight.

The platform should prioritize:

* Explainability.
* Transparency.
* Human review.
* Bias monitoring.
* Data minimization.
* Privacy.
* User control.
* Clear uncertainty communication.

For example, a worker should not be rejected solely because an AI model gives a low score without appropriate review and explanation.

---

# 📈 ML Evaluation Strategy

AI/ML components should be evaluated independently.

### Worker Matching

Potential metrics:

* Precision@K.
* Recall@K.
* NDCG.
* User acceptance rate.
* Successful job completion rate.

### Price Prediction

Potential metrics:

* MAE.
* RMSE.
* MAPE.

### Demand Forecasting

Potential metrics:

* MAE.
* RMSE.
* Forecast accuracy.

### Trust/Risk Detection

Potential metrics:

* Precision.
* Recall.
* F1-score.
* False-positive rate.

The goal is not simply to build models, but to measure whether they actually improve marketplace outcomes.

---

# 📱 Demo Workflow

A complete demonstration can follow this scenario:

```text
Client Login
     ↓
Create New Task
     ↓
Describe Requirement
     ↓
AI Analyzes Task
     ↓
Recommended Workers Displayed
     ↓
Client Reviews Worker Profiles
     ↓
Trust & Rating Information
     ↓
Fair Price Estimate
     ↓
Worker Selected
     ↓
Job Started
     ↓
Job Progress Updated
     ↓
Job Completed
     ↓
Client Provides Review
     ↓
Worker Work History Updated
     ↓
AI Workforce Data Updated
```

---

# 🚀 Deployment Checklist

Before production deployment:

* [ ] Configure production environment variables.
* [ ] Secure MongoDB credentials.
* [ ] Configure Google OAuth production URLs.
* [ ] Enable HTTPS.
* [ ] Configure CORS.
* [ ] Configure JWT security.
* [ ] Remove development/mock data.
* [ ] Validate role authorization.
* [ ] Enable logging and monitoring.
* [ ] Configure database backups.
* [ ] Test API endpoints.
* [ ] Test authentication flows.
* [ ] Test job lifecycle.
* [ ] Test multilingual workflows.
* [ ] Validate ML services.
* [ ] Perform security testing.

---

# 🗺️ Roadmap

## Phase 1 — Foundation

* Authentication.
* Role-based access.
* User profiles.
* Worker profiles.
* Task creation.
* Basic dashboards.
* MongoDB integration.

## Phase 2 — Marketplace

* Worker discovery.
* Task applications.
* Job lifecycle.
* Notifications.
* Reviews and ratings.
* Worker verification.

## Phase 3 — AI Intelligence

* AI requirement understanding.
* Intelligent worker matching.
* Fair price estimation.
* Trust scoring.
* Demand forecasting.
* Skill recommendations.

## Phase 4 — Advanced Platform

* Real-time communication.
* Online payments.
* Advanced analytics.
* Workforce heatmaps.
* Business accounts.
* Mobile application.
* Advanced fraud detection.
* Personalized career intelligence.

---

# ⚠️ Known Limitations

IWS.LK is currently under active development.

Some advanced capabilities may remain incomplete or under validation, including:

* Complete OTP email delivery.
* Full notification consistency.
* Advanced AI/ML models.
* Payment processing.
* Advanced fraud detection.
* Production-scale workforce forecasting.
* Complete automated skill verification.

These limitations are intentionally documented so that implemented features are not confused with future product vision.

---

# 🏆 What This Project Demonstrates

IWS.LK demonstrates the integration of:

* Full-stack web development.
* Secure authentication.
* Role-based authorization.
* Marketplace architecture.
* REST API development.
* Database design.
* AI/ML integration.
* Recommendation systems.
* Predictive analytics.
* Multilingual systems.
* Location-aware services.
* Trust and safety mechanisms.
* Workforce intelligence.
* Modern dashboard design.
* Responsible AI principles.

---

# 🌍 Vision

IWS.LK aims to become more than a service marketplace.

The long-term vision is to build a **trusted digital workforce infrastructure for Sri Lanka**, where people can discover reliable services, workers can build professional digital identities, and AI can help understand the country's changing workforce.

The platform connects three important elements:

```text
                 TRUST
                   ▲
                   │
                   │
      SERVICES ◄───┼───► INTELLIGENCE
                   │
                   ▼
                OPPORTUNITY
```

### For Clients

**Find the right worker with confidence.**

### For Workers

**Find better opportunities and build a stronger professional identity.**

### For the Ecosystem

**Use real-world workforce data to understand demand, skills, pricing, and future opportunities.**

---

# 🤝 Contributing

Contributions are welcome.

For major changes, please open an issue first to discuss the proposed changes.

Pull requests should include appropriate testing and documentation where applicable.

---

# 📄 License

This project is currently developed as an academic/product development project.

License details can be added based on the project's final distribution requirements.

---

# 👨‍💻 Author

**Sathurjan**

Information Technology Undergraduate

University of Moratuwa

---

<div align="center">

## **IWS.LK**

### **Trusted Workers. Smarter Services. Better Opportunities.**

**Connecting Sri Lanka with Trusted Skills, Smarter Services, and AI-Powered Workforce Intelligence.**

</div>
