"""
Authentication API Routes - Heart Voice API Compliant
Handles user registration, login, and profile management.
"""

from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from bson import ObjectId

from app.core.config import settings
from app.core.database import database
from app.core.security import (
    verify_password,
    get_password_hash,
    create_access_token,
    get_current_active_user
)
from app.models import (
    UserCreate,
    UserLogin,
    UserUpdate,
    UserResponse,
    AuthResponse,
    Token
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(user_data: UserCreate):
    """
    Register a new user.
    Matches API documentation: POST /api/auth/register
    
    Request body:
    - **username**: User's username (unique)
    - **password**: User's password (min 6 characters)
    - **name**: User's display name
    - **gender**: User's gender (male/female/other)
    - **age**: User's age
    
    Response:
    - **success**: true
    - **userId**: The new user's ID
    - **token**: JWT access token
    """
    users_collection = database.db.users
    
    # Check if username already exists
    existing_username = await users_collection.find_one({"username": user_data.username})
    if existing_username:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already taken"
        )
    
    # Create user document
    user_doc = {
        "username": user_data.username,
        "name": user_data.name,
        "gender": user_data.gender,
        "age": user_data.age,
        "hashed_password": get_password_hash(user_data.password),
        "is_active": True,
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
        "avatar_url": None,
        "preferences": {}
    }
    
    # Insert into database
    result = await users_collection.insert_one(user_doc)
    user_id = str(result.inserted_id)
    
    # Create access token
    access_token = create_access_token(
        data={
            "sub": user_id,
            "username": user_data.username
        }
    )
    
    # Return AuthResponse matching API doc
    return AuthResponse(
        success=True,
        userId=user_id,
        token=access_token
    )


@router.post("/login", response_model=AuthResponse)
async def login(credentials: UserLogin):
    """
    Login and receive JWT token.
    Matches API documentation: POST /api/auth/login
    
    Request body:
    - **username**: User's username
    - **password**: User's password
    
    Response:
    - **success**: true
    - **userId**: The user's ID
    - **token**: JWT access token
    """
    users_collection = database.db.users
    
    # Find user by username
    user = await users_collection.find_one({"username": credentials.username})
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Verify password
    if not verify_password(credentials.password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Check if user is active
    if not user.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User account is deactivated"
        )
    
    user_id = str(user["_id"])
    
    # Create access token
    access_token = create_access_token(
        data={
            "sub": user_id,
            "username": user["username"]
        }
    )
    
    # Return AuthResponse matching API doc
    return AuthResponse(
        success=True,
        userId=user_id,
        token=access_token
    )


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(current_user: dict = Depends(get_current_active_user)):
    """
    Get current authenticated user's information.
    """
    return UserResponse(
        id=str(current_user["_id"]),
        username=current_user["username"],
        name=current_user["name"],
        gender=current_user.get("gender", "other"),
        age=current_user.get("age", 0),
        is_active=current_user.get("is_active", True),
        created_at=current_user.get("created_at", datetime.utcnow()),
        avatar_url=current_user.get("avatar_url")
    )


@router.put("/me", response_model=UserResponse)
async def update_current_user(
    user_update: UserUpdate,
    current_user: dict = Depends(get_current_active_user)
):
    """
    Update current user's profile.
    
    - **name**: Updated display name
    - **gender**: Updated gender
    - **age**: Updated age
    - **avatar_url**: Updated avatar URL
    - **preferences**: Updated preferences
    """
    users_collection = database.db.users
    
    # Build update document
    update_doc = {"updated_at": datetime.utcnow()}
    
    if user_update.name is not None:
        update_doc["name"] = user_update.name
    if user_update.gender is not None:
        update_doc["gender"] = user_update.gender
    if user_update.age is not None:
        update_doc["age"] = user_update.age
    if user_update.avatar_url is not None:
        update_doc["avatar_url"] = user_update.avatar_url
    if user_update.preferences is not None:
        update_doc["preferences"] = user_update.preferences
    
    # Update user
    await users_collection.update_one(
        {"_id": ObjectId(current_user["id"])},
        {"$set": update_doc}
    )
    
    # Get updated user
    updated_user = await users_collection.find_one({"_id": ObjectId(current_user["id"])})
    
    return UserResponse(
        id=str(updated_user["_id"]),
        username=updated_user["username"],
        name=updated_user["name"],
        gender=updated_user.get("gender", "other"),
        age=updated_user.get("age", 0),
        is_active=updated_user.get("is_active", True),
        created_at=updated_user.get("created_at", datetime.utcnow()),
        avatar_url=updated_user.get("avatar_url")
    )


@router.post("/logout")
async def logout(current_user: dict = Depends(get_current_active_user)):
    """
    Logout current user.
    
    Note: JWT tokens are stateless, so this endpoint is mainly for client-side
    token invalidation and logging purposes.
    """
    return {"message": "Successfully logged out"}
