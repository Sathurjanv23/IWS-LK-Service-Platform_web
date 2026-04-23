from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routes.auth_routes import router as auth_router
from app.routes.task_routes import router as task_router
from app.routes.chat_routes import router as chat_router

app = FastAPI(title="IWS.LK Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(task_router)
app.include_router(chat_router)


@app.get("/")
def root():
    return {"message": "IWS.LK backend is running"}