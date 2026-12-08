# Current Architecture State (Verified Baseline)

- **Backend:** Single-process FastAPI `0.115.12` application (`backend/main.py`) with 12 route modules (`backend/app/routes/*.py`), 5 Pydantic schema files, 3 service helpers, and in-process scikit-learn ML inference (`backend/app/ml/`).
- **Database:** Single MongoDB instance (`backend/app/database.py`) accessed via synchronous PyMongo `4.12.1` handles across 13 collections.
- **Frontend:** React `19.2.5` + Vite `8.0.9` + Tailwind CSS `4.2.4` SPA (`frontend/src/pages/*`, `services/api.js`, `context/LanguageContext.jsx`).
- **Known Architectural Coupling:** Route handlers directly query global MongoDB collection handles (`users_collection`, `tasks_collection`, etc.), configuration loads globally on import, and business logic sits inside route handlers.
