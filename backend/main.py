from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.config import APP_NAME, APP_VERSION
from backend.database import init_db, database_is_available
from backend.routes import hazards, analytics, risk, video


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title=APP_NAME,
    version=APP_VERSION,
    description="Backend API for Aster6 Road Intelligence Platform",
    lifespan=lifespan
)

# Development configuration. Restrict origins before public deployment.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5500", "http://localhost:5500"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Content-Type", "Authorization"]
)

app.include_router(hazards.router)
app.include_router(analytics.router)
app.include_router(risk.router)
app.include_router(video.router)


@app.get("/")
def root():
    return {
        "application": APP_NAME,
        "version": APP_VERSION,
        "message": "Aster6 backend is running."
    }


@app.get("/health")
def health():
    available = database_is_available()

    return {
        "status": "healthy" if available else "unhealthy",
        "database": "connected" if available else "unavailable",
        "version": APP_VERSION
    }
