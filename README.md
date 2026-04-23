சரி 💙
இப்போ நான் உனக்கு **README + License mention சேர்த்து full final README.md** ready பண்ணி தர்றேன் 🔥
👉 நீ direct copy paste பண்ணலாம் (GitHub ready)

---

# ✅ FINAL `README.md`

````md
# IWS.LK Service Platform

A full-stack service marketplace platform built to connect **clients**, **workers**, and **admins** in Sri Lanka.

This system allows clients to post tasks, workers to apply for jobs, and admins to monitor everything with dashboards and notifications.

---

## 🚀 Features

### 🔐 Authentication
- JWT Login & Register
- Magic Link Login
- Role-based access (Client, Worker, Admin)

### 👤 Roles

#### Client
- Post tasks
- View tasks
- Accept / Reject applications
- View top workers

#### Worker
- Browse tasks
- Apply for jobs
- View applied jobs
- Complete assigned jobs

#### Admin
- View all users
- View all tasks
- Dashboard analytics
- Receive notifications

---

## 📦 Core Modules

- Task Management
- Job Applications
- Notifications System
- User-to-User Chat
- AI Assistant 🤖
- Admin Dashboard

---

## 🤖 AI Assistant

- Helps users with:
  - Posting tasks
  - Applying jobs
  - Dashboard usage
  - Profile updates
- Works even if AI API fails (fallback system)

---

## 🛠️ Tech Stack

### Frontend
- React
- Tailwind CSS
- React Router

### Backend
- FastAPI (Python)
- JWT Authentication
- Pydantic Validation

### Database
- MongoDB

### AI
- OpenAI API / Fallback AI

---

## 📁 Project Structure

```bash
IWS-LK-Service-Platform/
│
├── backend/
│   └── main.py
│
├── frontend/
│   └── src/
│       ├── pages/
│       ├── components/
│       ├── services/
│       └── App.jsx
│
└── README.md
````

---

## ⚙️ Setup

### 1. Clone

```bash
git clone https://github.com/your-username/IWS-LK-Service-Platform.git
```

---

### 2. Backend

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload
```

---

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

---

## 🔐 Environment Variables

```env
MONGODB_URL=mongodb://localhost:27017
DATABASE_NAME=iwslk_db

SECRET_KEY=your_secret_key
ALGORITHM=HS256

OPENAI_API_KEY=your_api_key

FRONTEND_URL=http://localhost:5173
```

---

## 🔗 API Endpoints

### Auth

* POST `/auth/register`
* POST `/auth/login`
* GET `/auth/me`

### Tasks

* POST `/client/tasks`
* GET `/client/tasks`
* GET `/worker/tasks`

### Applications

* POST `/worker/tasks/{id}/apply`
* PUT `/client/applications/{id}/accept`

### Notifications

* GET `/notifications`
* PUT `/notifications/{id}/read`

### Chat

* POST `/chat/`
* POST `/chat/send`

---

## 🔔 Notifications

* Client → worker apply alerts
* Worker → job updates
* Admin → all system events

---

## 🔐 Security

* JWT Authentication
* Role-based authorization
* Password hashing (bcrypt)
* Token validation

---

## 📈 Future Improvements

* Real-time notifications
* WebSocket chat
* Payment system
* Rating system
* AI smart suggestions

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

---

# 🔥 Next step (IMPORTANT)

👉 GitHub la:

1. `README.md` open பண்ணு  
2. paste பண்ணு  
3. commit:

```bash
git add README.md
git commit -m "Add professional README with MIT license"
git push
````

---


