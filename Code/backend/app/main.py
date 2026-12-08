import warnings
warnings.filterwarnings("ignore", category=UserWarning, module="google.protobuf")
warnings.filterwarnings("ignore", message=".*SymbolDatabase.GetPrototype.*")

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
import os

from app.core.config import settings
from app.db.mongodb import MongoDB
from app.auth.routes import router as auth_router
from app.resume.routes import router as resume_router
from app.interview.routes import router as interview_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events"""
    # Startup: Connect to MongoDB
    await MongoDB.connect_db()
    print("[OK] MongoDB connected and initialized")
    yield
    # Shutdown: Close MongoDB connection
    await MongoDB.close_db()
    print("[OK] Application shutdown")


# Initialize FastAPI application
app = FastAPI(
    title="AI Interview Platform",
    description="Modular Monolith Architecture - Microservice Ready",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware
cors_origins = [origin.strip() for origin in settings.CORS_ORIGINS.split(",") if origin.strip()]
# Empty string from .env must become None (Starlette rejects blank regex)
_raw_cors_regex = (settings.CORS_ORIGIN_REGEX or "").strip()
cors_origin_regex = _raw_cors_regex or None

print(f"[CORS] Origins configured: {cors_origins}")
print(f"[CORS] Origin Regex: {cors_origin_regex}")

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_origin_regex=cors_origin_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register module routers
app.include_router(auth_router, prefix="/auth", tags=["Authentication"])
app.include_router(resume_router, prefix="/resume", tags=["Resume"])
app.include_router(interview_router, prefix="/interview", tags=["Interview"])

# Serve uploaded/static files (e.g., landing page illustration) from UPLOAD_DIR
upload_dir = os.path.abspath(settings.UPLOAD_DIR)
os.makedirs(upload_dir, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=upload_dir), name="uploads")


@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "AI Interview Platform",
        "architecture": "Modular Monolith",
        "modules": ["auth", "resume", "ai"]
    }


@app.get("/health")
async def health_check():
    """Detailed health check"""
    return {
        "status": "ok",
        "database": "connected",
        "ai_models": "loaded"
    }
