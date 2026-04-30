# 🚀 IWS.LK Service Platform

A full-stack service marketplace platform built to connect **Clients**, **Workers**, and **Admins** in Sri Lanka 🇱🇰

This system allows:
- Clients → Post tasks 📝
- Workers → Apply for jobs 💼
- Admins → Monitor system 📊

Includes authentication, chat, notifications, AI assistant, and more.

---

## 🔥 Features

### 🔐 Authentication
- JWT Login & Register
- Email OTP Verification
- Resend OTP
- Magic Link Login
- Role-based access (Client / Worker / Admin)

---

## 👥 User Roles

### 👤 Client
- Post tasks
- View own tasks
- Accept / Reject applications
- View top workers
- Receive notifications

### 🧑‍🔧 Worker
- Browse tasks
- Apply for jobs
- View applied jobs
- View assigned jobs
- Mark jobs as completed

### 🛡️ Admin
- View all users
- View all tasks
- Dashboard analytics
- System notifications

---

## 🧠 Core Modules
- Authentication System
- Email OTP Verification
- Magic Link Login
- Task Management
- Job Applications
- Notifications System
- User-to-User Chat
- AI Assistant 🤖
- Admin Dashboard

---

## 🤖 AI Assistant
- Helps users:
  - Posting tasks
  - Applying jobs
  - Using dashboard
- Works even without OpenAI (fallback mode)

---

## 🛠️ Tech Stack

### 🎨 Frontend
- React
- Tailwind CSS
- Vite

### ⚙️ Backend
- FastAPI
- Python
- JWT Authentication
- bcrypt
- SMTP Email

### 🗄️ Database
- MongoDB

---

## 📁 Project Structure

```bash
IWS-LK-Service-Platform_web/
│
├── backend/
│   ├── main.py
│   ├── requirements.txt
│   └── .env
│
├── frontend/
│   ├── src/
│   ├── public/
│   ├── package.json
│   └── vite.config.js
│
├── .gitignore
└── README.md
````

---

## ⚙️ Setup Guide

### 1️⃣ Clone Repo

```bash
git clone https://github.com/Sathurjanv23/IWS-LK-Service-Platform_web.git
cd IWS-LK-Service-Platform_web
```

---

### 2️⃣ Backend Setup

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload
```

🔗 Backend:

```
http://127.0.0.1:8000
```

📄 Swagger:

```
http://127.0.0.1:8000/docs
```

---

### 3️⃣ Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

🌐 Frontend:

```
http://localhost:5173
```

---

## 🔐 Environment Variables

Create `.env` inside backend:

```env
MONGODB_URL=mongodb://localhost:27017
DATABASE_NAME=iws_db

SECRET_KEY=your_secret_key
ALGORITHM=HS256

FRONTEND_URL=http://localhost:5173

MAIL_USERNAME=yourgmail@gmail.com
MAIL_PASSWORD=your_app_password
MAIL_FROM=yourgmail@gmail.com
```

❌ Never push `.env` to GitHub

---

## 🔗 API Endpoints

### Auth

* POST `/auth/register`
* POST `/auth/login`
* POST `/auth/verify-otp`
* POST `/auth/resend-otp`
* GET `/auth/me`

### Client

* GET `/client/dashboard`
* POST `/client/tasks`
* GET `/client/tasks`

### Worker

* GET `/worker/tasks`
* POST `/worker/tasks/{id}/apply`

### Admin

* GET `/admin/dashboard`

---

## 🔔 Notifications

* Task updates
* Application status
* Chat alerts

---

## 🔐 Security

* JWT Authentication
* Role-based authorization
* bcrypt password hashing
* OTP verification
* Magic link login

---

## 🚀 Future Improvements

* Real-time chat (WebSocket)
* Payment integration 💳
* Ratings ⭐
* AI smart suggestions

---

## 👨‍💻 Author

**Sathurjan**

---

## ⭐ Support

If you like this project:

* ⭐ Star the repo
* Share with friends

---

## 📜 License

MIT License

````

---

## 🚀 Final Git Commands

```bash
git add README.md
git commit -m "Final clean README"
git push origin main
````



If you want next level 😎
👉 naan unakku **GitHub profile README + portfolio site** um build panni kudukren 🚀
