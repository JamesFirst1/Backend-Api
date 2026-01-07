"""
Heart Voice Backend API
Main application entry point.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
import time
import os

from app.core.config import settings
from app.core.database import database
from app.api import api_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.
    Handles startup and shutdown events.
    """
    # Startup
    print(f"Starting {settings.app_name} v{settings.app_version}")
    await database.connect()
    
    yield
    
    # Shutdown
    await database.disconnect()
    print(f"Shutdown {settings.app_name}")


# Create FastAPI application
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="""
    Heart Voice Backend API - AI-powered conversational assistant
    
    ## Features
    
    * 🔐 **Authentication** - User registration, login, and JWT-based auth
    * 💬 **Chat** - Conversational AI with ChatGPT integration
    * 📚 **RAG** - Retrieval-Augmented Generation for context-aware responses
    * 📄 **Documents** - Document management for knowledge base
    
    ## Getting Started
    
    1. Register a new user account
    2. Login to get your access token
    3. Use the token to access protected endpoints
    4. Start chatting with the AI assistant!
    """,
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)


# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Request timing middleware
@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    """Add processing time to response headers."""
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = str(process_time)
    return response


# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Handle uncaught exceptions."""
    return JSONResponse(
        status_code=500,
        content={
            "detail": "Internal server error",
            "message": str(exc) if settings.debug else "An unexpected error occurred"
        }
    )


# Include API routes
app.include_router(api_router)

# Mount static files for uploads
uploads_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "uploads")
os.makedirs(uploads_dir, exist_ok=True)
os.makedirs(os.path.join(uploads_dir, "images"), exist_ok=True)
app.mount("/api/uploads", StaticFiles(directory=uploads_dir), name="uploads")


# Root endpoint
@app.get("/", tags=["Root"])
async def root():
    """
    Root endpoint - API information.
    """
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "health": "/api/v1/health"
    }


# Test UI endpoint
@app.get("/test", tags=["Test"])
async def test_ui():
    """
    Serve the test UI HTML page.
    """
    test_ui_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "test_ui.html")
    if os.path.exists(test_ui_path):
        return FileResponse(test_ui_path)
    return JSONResponse(
        status_code=404,
        content={"detail": "Test UI file not found"}
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.debug
    )
