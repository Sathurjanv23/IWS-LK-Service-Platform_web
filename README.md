இதோ final `README.md` ✅
இதையே full replace பண்ணி paste பண்ணுங்க 🔥

````md
# IWS.LK Service Platform

A full-stack service marketplace platform built to connect **clients**, **workers**, and **admins** in Sri Lanka.

This system allows clients to post tasks, workers to apply for jobs, and admins to monitor activities with dashboards, notifications, chat, email OTP verification, and AI assistant support.

---

## 🚀 Features

### 🔐 Authentication
- JWT Login & Register
- Email OTP Verification
- Resend OTP
- Magic Link Login
- Login blocked until email verification
- Role-based access control (Client, Worker, Admin)

### 👤 Roles

#### Client
- Post tasks
- View own tasks
- Accept / Reject worker applications
- View top workers
- Receive notifications

#### Worker
- Browse open tasks
- Apply for jobs
- View applied jobs
- View assigned jobs
- Complete assigned jobs
- Receive job updates

#### Admin
- View all users
- View all tasks
- Dashboard analytics
- Receive system-wide notifications

---

## 📦 Core Modules

- Authentication System
- Email OTP Verification
- Magic Link Login
- Task Management
- Job Applications
- Notifications System
- User-to-User Chat
- AI Assistant
- Admin Dashboard

---

## 🤖 AI Assistant

- Helps users with:
  - Posting tasks
  - Applying for jobs
  - Dashboard usage
  - Profile updates
  - Notifications
- Works even if the OpenAI API is unavailable using a fallback response system.

---

## 🛠️ Tech Stack

### Frontend
- React
- Tailwind CSS
- React Router
- Vite

### Backend
- FastAPI
- Python
- JWT Authentication
- Pydantic Validation
- bcrypt Password Hashing
- SMTP Email Service

### Database
- MongoDB

### AI
- OpenAI API
- Fallback AI Assistant

---

## 📁 Project Structure

```bash
IWS-LK-Service-Platform_web/
│
├── backend/
│   ├── app/
│   │   ├── routes/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── utils/
│   │   ├── config.py
│   │   └── database.py
│   │
│   ├── main.py
│   ├── requirements.txt
│   └── .env
│
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   ├── context/
│   │   ├── pages/
│   │   ├── services/
│   │   ├── utils/
│   │   ├── App.jsx
│   │   ├── index.css
│   │   └── main.jsx
│   │
│   ├── package.json
│   └── vite.config.js
│
├── .gitignore
└── README.md
````

---

## ⚙️ Setup

### 1. Clone Repository

```bash
git clone https://github.com/Sathurjanv23/IWS-LK-Service-Platform_web.git
```

```bash
cd IWS-LK-Service-Platform_web
```

---

### 2. Backend Setup

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload
```

Backend runs on:

```txt
http://127.0.0.1:8000
```

Swagger API Docs:

```txt
http://127.0.0.1:8000/docs
```

---

### 3. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Frontend runs on:

```txt
http://localhost:5173
```

---

## 🔐 Environment Variables

Create a `.env` file inside the `backend` folder.

```env
MONGODB_URL=mongodb://localhost:27017
DATABASE_NAME=iws_db

SECRET_KEY=your_secret_key
ALGORITHM=HS256

FRONTEND_URL=http://localhost:5173

OPENAI_API_KEY=your_openai_api_key

MAIL_USERNAME=yourgmail@gmail.com
MAIL_PASSWORD=your_google_app_password
MAIL_FROM=yourgmail@gmail.com
```

> Do not push `.env` to GitHub.

---

## 🔗 API Endpoints

### Auth

* POST `/auth/register`
* POST `/auth/verify-otp`
* POST `/auth/resend-otp`
* POST `/auth/login`
* GET `/auth/me`
* POST `/auth/send-magic-link`
* POST `/auth/verify-magic-link`

### Client

* GET `/client/dashboard`
* POST `/client/tasks`
* GET `/client/tasks`
* GET `/client/tasks/{task_id}/applications`
* PUT `/client/applications/{application_id}/accept`
* PUT `/client/applications/{application_id}/reject`
* GET `/client/top-workers`

### Worker

* GET `/worker/dashboard`
* GET `/worker/tasks`
* POST `/worker/tasks/{task_id}/apply`
* GET `/worker/applications`
* GET `/worker/assigned-jobs`
* PUT `/worker/jobs/{task_id}/complete`

### Admin

* GET `/admin/dashboard`
* GET `/admin/users`
* GET `/admin/tasks`

### Notifications

* GET `/notifications`
* PUT `/notifications/{notification_id}/read`

### AI Assistant

* POST `/chat/`

### User-to-User Chat

* POST `/chat/send`
* GET `/chat/{task_id}`

---

## 🔔 Notifications

* Client receives alerts when workers apply for tasks
* Worker receives application status updates
* Admin receives system-wide activity notifications
* Chat messages trigger notifications

---

## 🔐 Security

* JWT Authentication
* Role-based authorization
* bcrypt password hashing
* Email OTP verification
* Login blocked until email is verified
* Magic link login with expiry
* Environment variables for sensitive data
* `.env`, `venv`, and `node_modules` ignored from Git

---

## 📈 Future Improvements

* Real-time notifications
* WebSocket chat
* Payment system
* Rating and review system
* Worker skill management
* AI smart task suggestions
* Admin user approval system
* Deployment with Render / Railway / Vercel

---

## 👨‍💻 Author

**Sathurjan**

---

## 📜 License

This project is licensed under the **MIT License**.

You are free to use, modify, and distribute this project.

---

## ⭐ Support

If you like this project:

* Star ⭐ the repository
* Share with others

````

Commit commands:

```bash
git add README.md
git commit -m "Update README with full project features"
git pull origin main --rebase
git push origin main
````
