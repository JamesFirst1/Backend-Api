"""
Memory API Routes - Heart Voice API Compliant
Handles memory (photo) management operations.
"""

from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status, Query
from bson import ObjectId

from app.core.database import database
from app.core.security import get_current_active_user
from app.services.memory_service import memory_service
from app.models import (
    MemoryCreate,
    MemoryUpdate,
    MemoryResponse
)

router = APIRouter(prefix="/memory", tags=["Memory"])


@router.post("/", response_model=MemoryResponse, status_code=status.HTTP_201_CREATED)
async def create_memory(
    memory_data: MemoryCreate,
    current_user: dict = Depends(get_current_active_user)
):
    """
    Create a new memory.
    
    Request body:
    - **imageUrl**: URL of the uploaded image (required)
    - **description**: Optional description
    - **date**: Optional date string
    
    Response:
    - Memory object with generated labels
    """
    user_id = str(current_user["_id"])
    
    memory = await memory_service.create_memory(
        user_id=user_id,
        image_url=memory_data.imageUrl,
        description=memory_data.description,
        date=memory_data.date
    )
    
    return MemoryResponse(
        memoryId=memory["memoryId"],
        imageUrl=memory["imageUrl"],
        description=memory.get("description"),
        labels=memory.get("labels", []),
        date=memory.get("date"),
        created_at=memory.get("created_at")
    )


@router.get("/", response_model=List[MemoryResponse])
async def list_memories(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_active_user)
):
    """
    List all memories for current user.
    
    Query params:
    - **skip**: Number of memories to skip
    - **limit**: Maximum number of memories to return
    """
    user_id = str(current_user["_id"])
    
    memories = await memory_service.list_memories(
        user_id=user_id,
        skip=skip,
        limit=limit
    )
    
    return [
        MemoryResponse(
            memoryId=m["memoryId"],
            imageUrl=m["imageUrl"],
            description=m.get("description"),
            labels=m.get("labels", []),
            date=m.get("date"),
            created_at=m.get("created_at")
        )
        for m in memories
    ]


@router.get("/search", response_model=List[MemoryResponse])
async def search_memories(
    q: str = Query(..., min_length=1, description="Search query"),
    limit: int = Query(10, ge=1, le=50),
    current_user: dict = Depends(get_current_active_user)
):
    """
    Search memories by description or labels.
    
    Query params:
    - **q**: Search query
    - **limit**: Maximum number of results
    """
    user_id = str(current_user["_id"])
    
    memories = await memory_service.search_memories(
        user_id=user_id,
        query=q,
        limit=limit
    )
    
    return [
        MemoryResponse(
            memoryId=m["memoryId"],
            imageUrl=m["imageUrl"],
            description=m.get("description"),
            labels=m.get("labels", []),
            date=m.get("date"),
            created_at=m.get("created_at")
        )
        for m in memories
    ]


@router.get("/{memory_id}", response_model=MemoryResponse)
async def get_memory(
    memory_id: str,
    current_user: dict = Depends(get_current_active_user)
):
    """
    Get a specific memory by ID.
    """
    user_id = str(current_user["_id"])
    
    memory = await memory_service.get_memory(memory_id, user_id)
    
    if not memory:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Memory not found"
        )
    
    return MemoryResponse(
        memoryId=memory["memoryId"],
        imageUrl=memory["imageUrl"],
        description=memory.get("description"),
        labels=memory.get("labels", []),
        date=memory.get("date"),
        created_at=memory.get("created_at")
    )


@router.put("/{memory_id}", response_model=MemoryResponse)
async def update_memory(
    memory_id: str,
    memory_update: MemoryUpdate,
    current_user: dict = Depends(get_current_active_user)
):
    """
    Update a memory.
    
    Request body:
    - **description**: New description
    - **labels**: New labels
    - **date**: New date
    """
    user_id = str(current_user["_id"])
    
    # Build updates dict
    updates = {}
    if memory_update.description is not None:
        updates["description"] = memory_update.description
    if memory_update.labels is not None:
        updates["labels"] = memory_update.labels
    if memory_update.date is not None:
        updates["date"] = memory_update.date
    
    if not updates:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No updates provided"
        )
    
    memory = await memory_service.update_memory(
        memory_id=memory_id,
        user_id=user_id,
        updates=updates
    )
    
    if not memory:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Memory not found"
        )
    
    return MemoryResponse(
        memoryId=memory["memoryId"],
        imageUrl=memory["imageUrl"],
        description=memory.get("description"),
        labels=memory.get("labels", []),
        date=memory.get("date"),
        created_at=memory.get("created_at")
    )


@router.delete("/{memory_id}")
async def delete_memory(
    memory_id: str,
    current_user: dict = Depends(get_current_active_user)
):
    """
    Delete a memory.
    """
    user_id = str(current_user["_id"])
    
    success = await memory_service.delete_memory(memory_id, user_id)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Memory not found"
        )
    
    return {"success": True, "message": "Memory deleted"}
