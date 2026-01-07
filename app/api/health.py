"""
Health Check API Routes
Provides system health and status endpoints.
"""

from datetime import datetime
from typing import Dict, Any

from fastapi import APIRouter, Depends
from app.core.database import database
from app.core.config import settings

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("/")
async def health_check() -> Dict[str, Any]:
    """
    Basic health check endpoint.
    """
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": settings.app_name,
        "version": settings.app_version
    }


@router.get("/detailed")
async def detailed_health_check() -> Dict[str, Any]:
    """
    Detailed health check with component status.
    """
    # Check MongoDB connection
    mongo_status = "healthy"
    mongo_message = "Connected"
    try:
        await database.db.command("ping")
    except Exception as e:
        mongo_status = "unhealthy"
        mongo_message = str(e)
    
    # Check OpenAI API key configuration
    openai_status = "configured" if settings.openai_api_key else "not_configured"
    
    return {
        "status": "healthy" if mongo_status == "healthy" else "degraded",
        "timestamp": datetime.utcnow().isoformat(),
        "service": settings.app_name,
        "version": settings.app_version,
        "components": {
            "mongodb": {
                "status": mongo_status,
                "message": mongo_message
            },
            "openai": {
                "status": openai_status,
                "model": settings.openai_model
            },
            "rag": {
                "status": "ready",
                "embedding_model": settings.openai_embedding_model
            }
        },
        "configuration": {
            "debug": settings.debug,
            "cors_origins": settings.cors_origins
        }
    }
