"""
Chat API Routes - Heart Voice API Compliant
Handles chat interactions with ChatGPT and conversation management.
Implements intent-based response system according to API documentation.
"""

import time
import uuid
from datetime import datetime
from typing import List, Optional, Dict, Any

from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form, Request
from fastapi.responses import StreamingResponse
from bson import ObjectId
import json
import aiofiles
import os

from app.core.database import database
from app.core.security import get_current_active_user
from app.services import chatgpt_service
from app.services.conversation_ai_service import conversation_ai_service
from app.models import (
    ChatSendRequest,
    ChatMessageResponse,
    ChatMessageMeta,
    IntentType,
    # Legacy models for backward compatibility
    ChatRequest,
    ChatResponse,
    MessageResponse,
    ConversationCreate,
    ConversationUpdate,
    ConversationResponse,
    ConversationWithMessages
)

router = APIRouter(prefix="/chat", tags=["Chat"])


# ==================== API Doc Compliant Endpoints ====================

@router.post("/send", response_model=ChatMessageResponse)
async def send_chat_message(
    request: Request,
    text: Optional[str] = Form(None),
    imageUrl: Optional[str] = Form(None),
    audioUrl: Optional[str] = Form(None),  # User's audio URL
    memoryId: Optional[str] = Form(None),
    image: Optional[UploadFile] = File(None),
    current_user: dict = Depends(get_current_active_user)
):
    """
    Send a message and get AI response.
    Matches API documentation: POST /api/chat/send
    
    Supports both JSON and multipart/form-data:
    
    **JSON format** (application/json):
    ```json
    {
      "text": "我想保存一张照片",
      "imageUrl": "http://...",
      "memoryId": "xxx"
    }
    ```
    
    **Form data format** (multipart/form-data) - for uploading image directly:
    ```
    text: "这是描述" (optional)
    imageUrl: "http://..." (optional)
    memoryId: "xxx" (optional)
    image: [file] (optional)
    ```
    
    Response:
    - **msgId**: Unique message ID
    - **sender**: "ai"
    - **intent**: Intent type (chat, save_memory, search_memory, etc.)
    - **content**: AI response text
    - **meta**: Additional metadata
    - **timestamp**: Unix timestamp
    """
    # Handle JSON requests
    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type:
        body = await request.json()
        text = body.get("text")
        imageUrl = body.get("imageUrl")
        audioUrl = body.get("audioUrl")  # User's audio URL
        memoryId = body.get("memoryId")
        image = None
        print(f"[CHAT DEBUG] Received JSON - text: '{text}', imageUrl: '{imageUrl}', audioUrl: '{audioUrl}', memoryId: '{memoryId}'")
    else:
        print(f"[CHAT DEBUG] Received Form - text: '{text}', imageUrl: '{imageUrl}', audioUrl: '{audioUrl}', memoryId: '{memoryId}'")
    
    user_id = str(current_user["_id"])
    messages_collection = database.db.messages
    
    # Handle image file upload if provided
    final_image_url = imageUrl
    if image:
        # Validate file type
        allowed_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp'}
        file_ext = os.path.splitext(image.filename)[1].lower()
        
        if file_ext not in allowed_extensions:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid file type. Allowed: {', '.join(allowed_extensions)}"
            )
        
        # Generate unique filename
        timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        unique_id = uuid.uuid4().hex[:8]
        filename = f"{timestamp_str}_{unique_id}{file_ext}"
        
        # Save file
        upload_dir = "uploads/images"
        os.makedirs(upload_dir, exist_ok=True)
        file_path = os.path.join(upload_dir, filename)
        
        async with aiofiles.open(file_path, 'wb') as out_file:
            content = await image.read()
            await out_file.write(content)
        
        # Generate URL
        from app.core.config import settings
        final_image_url = f"http://localhost:{settings.port}/uploads/images/{filename}"

    # Get conversation state from session/cache
    conversation_state = await _get_conversation_state(user_id)
    print(f"[CHAT] Retrieved conversation_state for user {user_id}: {conversation_state}")
    
    # Get user context
    user_context = {
        "name": current_user.get("name", "朋友"),
        "avatar_url": current_user.get("avatar_url")
    }
    
    # Save user message to database
    user_message_doc = {
        "user_id": user_id,
        "role": "user",
        "content": text or "",
        "image_url": final_image_url,
        "audio_url": audioUrl,  # Save user's audio URL
        "memory_id": memoryId,
        "created_at": datetime.utcnow(),
        "timestamp": int(time.time()),
        "msg_id": f"user-{uuid.uuid4().hex[:8]}"
    }
    await messages_collection.insert_one(user_message_doc)
    
    # Process message with AI
    response = await conversation_ai_service.process_message(
        user_id=user_id,
        text=text or "",
        image_url=final_image_url,
        memory_id=memoryId,
        user_context=user_context,
        conversation_state=conversation_state
    )
    
    # Generate TTS audio for AI response
    audio_url = None
    try:
        ai_text = response["content"]
        if ai_text and len(ai_text.strip()) > 0:
            # Generate TTS audio to bytes
            timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
            unique_id = uuid.uuid4().hex[:8]
            filename = f"tts_{timestamp_str}_{unique_id}.mp3"
            
            # Generate audio to temp file
            temp_audio_path = f"temp_{unique_id}.mp3"
            await chatgpt_service.text_to_speech(
                text=ai_text,
                voice="shimmer",  # British female voice, warm and empathetic
                output_path=temp_audio_path
            )
            
            # Read audio file
            async with aiofiles.open(temp_audio_path, 'rb') as f:
                audio_content = await f.read()
            
            # Delete temp file
            os.remove(temp_audio_path)
            
            # Store in GridFS
            print(f"[TTS] Storing audio in GridFS: {filename}")
            file_id = await database.fs.upload_from_stream(
                filename,
                audio_content,
                metadata={
                    "content_type": "audio/mpeg",
                    "user_id": user_id,
                    "created_at": datetime.utcnow(),
                    "type": "tts"
                }
            )
            
            # Generate URL - use request base URL to support ngrok/proxy
            base_url = str(request.base_url).rstrip('/')
            audio_url = f"{base_url}/api/v1/upload/audio/{file_id}"
            print(f"[TTS] Stored in GridFS with ID: {file_id}, URL: {audio_url}")
    except Exception as e:
        print(f"[TTS] Error generating audio: {e}")
        import traceback
        print(f"[TTS] Traceback: {traceback.format_exc()}")
        # Continue even if TTS fails
    
    # Save AI response to database
    ai_message_doc = {
        "user_id": user_id,
        "role": "assistant",
        "content": response["content"],
        "intent": response["intent"],
        "meta": response.get("meta", {}),
        "audio_url": audio_url,
        "created_at": datetime.utcnow(),
        "timestamp": response["timestamp"],
        "msg_id": response["msgId"]
    }
    await messages_collection.insert_one(ai_message_doc)
    
    # Add audio URL to response meta
    if audio_url:
        if "meta" not in response:
            response["meta"] = {}
        response["meta"]["audioUrl"] = audio_url
    
    # Save conversation state if exists
    if "_state" in response:
        print(f"[CHAT] Saving conversation_state: {response['_state']}")
        await _save_conversation_state(user_id, response["_state"])
        del response["_state"]
    else:
        print(f"[CHAT] Clearing conversation_state (no _state in response)")
        await _save_conversation_state(user_id, {})
    
    return ChatMessageResponse(
        msgId=response["msgId"],
        sender="ai",
        intent=response["intent"],
        content=response["content"],
        meta=ChatMessageMeta(**response.get("meta", {})),
        timestamp=response["timestamp"],
        type=response.get("type", "text")
    )


@router.post("/send-with-file", response_model=ChatMessageResponse)
async def send_chat_message_with_file(
    text: Optional[str] = Form(None),
    memoryId: Optional[str] = Form(None),
    image: Optional[UploadFile] = File(None),
    current_user: dict = Depends(get_current_active_user)
):
    """
    Send a message with optional image file attachment.
    
    This endpoint combines image upload and chat in one request.
    Frontend can upload the image file directly without calling /upload/image separately.
    
    Form fields:
    - **text**: User message text (optional)
    - **memoryId**: Optional memory ID for context
    - **image**: Image file to upload (optional)
    
    Response: Same as /send endpoint
    """
    user_id = str(current_user["_id"])
    image_url = None
    
    # Handle image upload if provided
    if image:
        # Validate file type
        allowed_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp'}
        file_ext = os.path.splitext(image.filename)[1].lower()
        
        if file_ext not in allowed_extensions:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid file type. Allowed: {', '.join(allowed_extensions)}"
            )
        
        # Generate unique filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        unique_id = uuid.uuid4().hex[:8]
        filename = f"{timestamp}_{unique_id}{file_ext}"
        
        # Save file
        upload_dir = "uploads/images"
        os.makedirs(upload_dir, exist_ok=True)
        file_path = os.path.join(upload_dir, filename)
        
        async with aiofiles.open(file_path, 'wb') as out_file:
            content = await image.read()
            await out_file.write(content)
        
        # Generate URL
        from app.core.config import settings
        image_url = f"http://localhost:{settings.port}/uploads/images/{filename}"
    
    # Process the chat message
    messages_collection = database.db.messages
    conversation_state = await _get_conversation_state(user_id)
    
    user_context = {
        "name": current_user.get("name", "朋友"),
        "avatar_url": current_user.get("avatar_url")
    }
    
    # Save user message
    user_message_doc = {
        "user_id": user_id,
        "role": "user",
        "content": text or "",
        "image_url": image_url,        "audio_url": audioUrl,  # Save user's audio URL        "memory_id": memoryId,
        "created_at": datetime.utcnow(),
        "timestamp": int(time.time()),
        "msg_id": f"user-{uuid.uuid4().hex[:8]}"
    }
    await messages_collection.insert_one(user_message_doc)
    
    # Process with AI
    response = await conversation_ai_service.process_message(
        user_id=user_id,
        text=text or "",
        image_url=image_url,
        memory_id=memoryId,
        user_context=user_context,
        conversation_state=conversation_state
    )
    
    # Save AI response
    ai_message_doc = {
        "user_id": user_id,
        "role": "assistant",
        "content": response["content"],
        "intent": response["intent"],
        "meta": response.get("meta", {}),
        "created_at": datetime.utcnow(),
        "timestamp": response["timestamp"],
        "msg_id": response["msgId"]
    }
    await messages_collection.insert_one(ai_message_doc)
    
    # Save conversation state
    if "_state" in response:
        await _save_conversation_state(user_id, response["_state"])
        del response["_state"]
    else:
        await _save_conversation_state(user_id, {})
    
    return ChatMessageResponse(
        msgId=response["msgId"],
        sender="ai",
        intent=response["intent"],
        content=response["content"],
        meta=ChatMessageMeta(**response.get("meta", {})),
        timestamp=response["timestamp"],
        type=response.get("type", "text")
    )


@router.get("/history", response_model=List[ChatMessageResponse])
async def get_chat_history(
    limit: int = 50,
    offset: int = 0,
    current_user: dict = Depends(get_current_active_user)
):
    """
    Get chat history for current user.
    Matches API documentation: GET /api/chat/history
    """
    user_id = str(current_user["_id"])
    messages_collection = database.db.messages
    
    cursor = messages_collection.find({
        "user_id": user_id
    }).sort("created_at", -1).skip(offset).limit(limit)
    
    messages = []
    async for msg in cursor:
        sender = "ai" if msg.get("role") == "assistant" else "user"
        
        # Build meta with audioUrl if exists
        meta_dict = msg.get("meta", {})
        if msg.get("audio_url"):
            meta_dict["audioUrl"] = msg["audio_url"]
        if msg.get("image_url"):
            meta_dict["imageUrl"] = msg["image_url"]
        
        messages.append(ChatMessageResponse(
            msgId=msg.get("msg_id", str(msg["_id"])),
            sender=sender,
            intent=msg.get("intent", "chat"),
            content=msg.get("content", ""),
            meta=ChatMessageMeta(**meta_dict),
            timestamp=msg.get("timestamp", int(msg["created_at"].timestamp())),
            type="text"
        ))
    
    messages.reverse()
    
    return messages


@router.delete("/history")
async def clear_chat_history(
    current_user: dict = Depends(get_current_active_user)
):
    """Clear chat history for current user."""
    user_id = str(current_user["_id"])
    messages_collection = database.db.messages
    
    result = await messages_collection.delete_many({"user_id": user_id})
    await _save_conversation_state(user_id, {})
    
    return {"success": True, "message": f"Deleted {result.deleted_count} messages"}


# ==================== Helper Functions ====================

async def _get_conversation_state(user_id: str) -> Dict[str, Any]:
    """Get conversation state for user."""
    states_collection = database.db.conversation_states
    state_doc = await states_collection.find_one({"user_id": user_id})
    if state_doc:
        return state_doc.get("state", {})
    return {}


async def _save_conversation_state(user_id: str, state: Dict[str, Any]):
    """Save conversation state for user."""
    states_collection = database.db.conversation_states
    await states_collection.update_one(
        {"user_id": user_id},
        {"$set": {"state": state, "updated_at": datetime.utcnow()}},
        upsert=True
    )


# ==================== Legacy Endpoints (Backward Compatibility) ====================


@router.post("/", response_model=ChatResponse)
async def send_message(
    request: ChatRequest,
    current_user: dict = Depends(get_current_active_user)
):
    """
    Send a message and get AI response.
    
    - **message**: User's message content
    - **conversation_id**: Existing conversation ID (optional, creates new if not provided)
    - **use_rag**: Whether to use RAG for context (default: True)
    - **stream**: Whether to stream response (default: False)
    """
    user_id = str(current_user["_id"])
    conversations_collection = database.db.conversations
    messages_collection = database.db.messages
    
    # Get or create conversation
    if request.conversation_id:
        # Verify conversation exists and belongs to user
        conversation = await conversations_collection.find_one({
            "_id": ObjectId(request.conversation_id),
            "user_id": user_id
        })
        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found"
            )
        conversation_id = request.conversation_id
    else:
        # Create new conversation
        conversation_doc = {
            "user_id": user_id,
            "title": "New Conversation",
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
            "message_count": 0,
            "is_archived": False
        }
        result = await conversations_collection.insert_one(conversation_doc)
        conversation_id = str(result.inserted_id)
    
    # Get conversation history
    history_cursor = messages_collection.find({
        "conversation_id": conversation_id
    }).sort("created_at", 1).limit(20)
    
    conversation_history = []
    async for msg in history_cursor:
        conversation_history.append({
            "role": msg["role"],
            "content": msg["content"]
        })
    
    # Save user message
    user_message_doc = {
        "conversation_id": conversation_id,
        "user_id": user_id,
        "role": "user",
        "content": request.message,
        "created_at": datetime.utcnow(),
        "metadata": {}
    }
    user_msg_result = await messages_collection.insert_one(user_message_doc)
    
    # Generate AI response
    response_data = await chatgpt_service.generate_response(
        user_message=request.message,
        conversation_history=conversation_history,
        user_id=user_id,
        use_rag=request.use_rag
    )
    
    # Save assistant message
    assistant_message_doc = {
        "conversation_id": conversation_id,
        "user_id": user_id,
        "role": "assistant",
        "content": response_data["content"],
        "created_at": datetime.utcnow(),
        "metadata": {
            "model": response_data["model"],
            "usage": response_data["usage"],
            "sources": response_data["sources"]
        }
    }
    assistant_msg_result = await messages_collection.insert_one(assistant_message_doc)
    
    # Update conversation
    update_data = {
        "updated_at": datetime.utcnow(),
        "$inc": {"message_count": 2}
    }
    
    # Generate title if this is first message
    conversation = await conversations_collection.find_one({"_id": ObjectId(conversation_id)})
    if conversation.get("message_count", 0) == 0:
        title = await chatgpt_service.generate_title(request.message)
        update_data["title"] = title
    
    await conversations_collection.update_one(
        {"_id": ObjectId(conversation_id)},
        {"$set": {"updated_at": datetime.utcnow(), "title": update_data.get("title", conversation.get("title"))}}
    )
    await conversations_collection.update_one(
        {"_id": ObjectId(conversation_id)},
        {"$inc": {"message_count": 2}}
    )
    
    return ChatResponse(
        message=response_data["content"],
        conversation_id=conversation_id,
        message_id=str(assistant_msg_result.inserted_id),
        sources=response_data["sources"],
        created_at=datetime.utcnow()
    )


@router.post("/stream")
async def send_message_stream(
    request: ChatRequest,
    current_user: dict = Depends(get_current_active_user)
):
    """
    Send a message and get streaming AI response.
    
    Returns a Server-Sent Events stream.
    """
    user_id = str(current_user["_id"])
    conversations_collection = database.db.conversations
    messages_collection = database.db.messages
    
    # Get or create conversation
    if request.conversation_id:
        conversation = await conversations_collection.find_one({
            "_id": ObjectId(request.conversation_id),
            "user_id": user_id
        })
        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found"
            )
        conversation_id = request.conversation_id
    else:
        conversation_doc = {
            "user_id": user_id,
            "title": "New Conversation",
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
            "message_count": 0,
            "is_archived": False
        }
        result = await conversations_collection.insert_one(conversation_doc)
        conversation_id = str(result.inserted_id)
    
    # Get conversation history
    history_cursor = messages_collection.find({
        "conversation_id": conversation_id
    }).sort("created_at", 1).limit(20)
    
    conversation_history = []
    async for msg in history_cursor:
        conversation_history.append({
            "role": msg["role"],
            "content": msg["content"]
        })
    
    # Save user message
    user_message_doc = {
        "conversation_id": conversation_id,
        "user_id": user_id,
        "role": "user",
        "content": request.message,
        "created_at": datetime.utcnow(),
        "metadata": {}
    }
    await messages_collection.insert_one(user_message_doc)
    
    async def generate():
        full_response = ""
        async for chunk in chatgpt_service.generate_response_stream(
            user_message=request.message,
            conversation_history=conversation_history,
            user_id=user_id,
            use_rag=request.use_rag
        ):
            full_response += chunk
            yield f"data: {json.dumps({'content': chunk})}\n\n"
        
        # Save complete response
        assistant_message_doc = {
            "conversation_id": conversation_id,
            "user_id": user_id,
            "role": "assistant",
            "content": full_response,
            "created_at": datetime.utcnow(),
            "metadata": {}
        }
        await messages_collection.insert_one(assistant_message_doc)
        
        # Update conversation
        await conversations_collection.update_one(
            {"_id": ObjectId(conversation_id)},
            {
                "$set": {"updated_at": datetime.utcnow()},
                "$inc": {"message_count": 2}
            }
        )
        
        yield f"data: {json.dumps({'done': True, 'conversation_id': conversation_id})}\n\n"
    
    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        }
    )


# ==================== Conversation Management ====================

@router.get("/conversations", response_model=List[ConversationResponse])
async def list_conversations(
    skip: int = 0,
    limit: int = 20,
    include_archived: bool = False,
    current_user: dict = Depends(get_current_active_user)
):
    """
    List user's conversations.
    
    - **skip**: Number of conversations to skip
    - **limit**: Maximum number of conversations to return
    - **include_archived**: Include archived conversations
    """
    user_id = str(current_user["_id"])
    conversations_collection = database.db.conversations
    
    query = {"user_id": user_id}
    if not include_archived:
        query["is_archived"] = False
    
    cursor = conversations_collection.find(query).sort("updated_at", -1).skip(skip).limit(limit)
    
    conversations = []
    async for conv in cursor:
        conversations.append(ConversationResponse(
            id=str(conv["_id"]),
            user_id=conv["user_id"],
            title=conv.get("title", "New Conversation"),
            created_at=conv["created_at"],
            updated_at=conv["updated_at"],
            message_count=conv.get("message_count", 0),
            is_archived=conv.get("is_archived", False)
        ))
    
    return conversations


@router.get("/conversations/{conversation_id}", response_model=ConversationWithMessages)
async def get_conversation(
    conversation_id: str,
    current_user: dict = Depends(get_current_active_user)
):
    """
    Get a specific conversation with its messages.
    """
    user_id = str(current_user["_id"])
    conversations_collection = database.db.conversations
    messages_collection = database.db.messages
    
    # Get conversation
    conversation = await conversations_collection.find_one({
        "_id": ObjectId(conversation_id),
        "user_id": user_id
    })
    
    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found"
        )
    
    # Get messages
    cursor = messages_collection.find({
        "conversation_id": conversation_id
    }).sort("created_at", 1)
    
    messages = []
    async for msg in cursor:
        messages.append(MessageResponse(
            id=str(msg["_id"]),
            conversation_id=msg["conversation_id"],
            role=msg["role"],
            content=msg["content"],
            created_at=msg["created_at"],
            metadata=msg.get("metadata", {})
        ))
    
    return ConversationWithMessages(
        id=str(conversation["_id"]),
        user_id=conversation["user_id"],
        title=conversation.get("title", "New Conversation"),
        created_at=conversation["created_at"],
        updated_at=conversation["updated_at"],
        message_count=conversation.get("message_count", 0),
        is_archived=conversation.get("is_archived", False),
        messages=messages
    )


@router.put("/conversations/{conversation_id}", response_model=ConversationResponse)
async def update_conversation(
    conversation_id: str,
    update_data: ConversationUpdate,
    current_user: dict = Depends(get_current_active_user)
):
    """
    Update a conversation's title.
    """
    user_id = str(current_user["_id"])
    conversations_collection = database.db.conversations
    
    # Verify conversation exists
    conversation = await conversations_collection.find_one({
        "_id": ObjectId(conversation_id),
        "user_id": user_id
    })
    
    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found"
        )
    
    # Update
    update_doc = {"updated_at": datetime.utcnow()}
    if update_data.title:
        update_doc["title"] = update_data.title
    
    await conversations_collection.update_one(
        {"_id": ObjectId(conversation_id)},
        {"$set": update_doc}
    )
    
    # Get updated conversation
    updated = await conversations_collection.find_one({"_id": ObjectId(conversation_id)})
    
    return ConversationResponse(
        id=str(updated["_id"]),
        user_id=updated["user_id"],
        title=updated.get("title", "New Conversation"),
        created_at=updated["created_at"],
        updated_at=updated["updated_at"],
        message_count=updated.get("message_count", 0),
        is_archived=updated.get("is_archived", False)
    )


@router.delete("/conversations/{conversation_id}")
async def delete_conversation(
    conversation_id: str,
    current_user: dict = Depends(get_current_active_user)
):
    """
    Delete a conversation and all its messages.
    """
    user_id = str(current_user["_id"])
    conversations_collection = database.db.conversations
    messages_collection = database.db.messages
    
    # Verify conversation exists
    conversation = await conversations_collection.find_one({
        "_id": ObjectId(conversation_id),
        "user_id": user_id
    })
    
    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found"
        )
    
    # Delete messages
    await messages_collection.delete_many({"conversation_id": conversation_id})
    
    # Delete conversation
    await conversations_collection.delete_one({"_id": ObjectId(conversation_id)})
    
    return {"message": "Conversation deleted successfully"}


@router.post("/conversations/{conversation_id}/archive")
async def archive_conversation(
    conversation_id: str,
    current_user: dict = Depends(get_current_active_user)
):
    """
    Archive a conversation.
    """
    user_id = str(current_user["_id"])
    conversations_collection = database.db.conversations
    
    result = await conversations_collection.update_one(
        {"_id": ObjectId(conversation_id), "user_id": user_id},
        {"$set": {"is_archived": True, "updated_at": datetime.utcnow()}}
    )
    
    if result.matched_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found"
        )
    
    return {"message": "Conversation archived successfully"}
