from pydantic import BaseModel, Field
from typing import Optional, List, Literal, Any, Dict
from datetime import datetime
from enum import Enum
from bson import ObjectId


class PyObjectId(str):
    """Custom type for MongoDB ObjectId."""
    
    @classmethod
    def __get_validators__(cls):
        yield cls.validate
    
    @classmethod
    def validate(cls, v, info=None):
        if isinstance(v, ObjectId):
            return str(v)
        if isinstance(v, str) and ObjectId.is_valid(v):
            return v
        raise ValueError("Invalid ObjectId")


# ==================== Intent Types ====================

class IntentType(str, Enum):
    """All supported intent types for API responses."""
    CHAT = "chat"
    SAVE_MEMORY = "save_memory"
    ADD_DESCRIPTION = "add_description"
    MEMORY_SAVED = "memory_saved"
    SEARCH_MEMORY = "search_memory"
    CONFIRM_DELETE = "confirm_delete"
    MEMORY_DELETED = "memory_deleted"
    EDIT_MEMORY = "edit_memory"
    ASK_NEW_VALUE = "ask_new_value"
    MEMORY_UPDATED = "memory_updated"
    UPDATE_NAME = "update_name"
    NAME_CHANGED = "name_changed"
    UPDATE_AVATAR = "update_avatar"
    AVATAR_UPDATED = "avatar_updated"
    UPDATE_PASSWORD = "update_password"
    CONFIRM_PASSWORD = "confirm_password"
    PASSWORD_UPDATED = "password_updated"


# ==================== User Models ====================

class UserBase(BaseModel):
    """Base user model."""
    username: str = Field(..., min_length=3, max_length=50)
    name: str = Field(..., min_length=1, max_length=100)
    gender: Literal["male", "female", "other"] = "other"
    age: int = Field(..., ge=1, le=150)


class UserCreate(UserBase):
    """User creation model."""
    password: str = Field(..., min_length=6)


class UserLogin(BaseModel):
    """User login model."""
    username: str
    password: str


class UserUpdate(BaseModel):
    """User update model."""
    name: Optional[str] = None
    gender: Optional[Literal["male", "female", "other"]] = None
    age: Optional[int] = Field(default=None, ge=1, le=150)
    avatar_url: Optional[str] = None
    preferences: Optional[dict] = None


class UserInDB(UserBase):
    """User model as stored in database."""
    id: Optional[str] = Field(alias="_id")
    hashed_password: str
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    avatar_url: Optional[str] = None
    preferences: dict = Field(default_factory=dict)
    
    class Config:
        populate_by_name = True


class UserResponse(BaseModel):
    """User response in standard format."""
    id: str
    username: str
    name: str
    gender: str
    age: int
    is_active: bool = True
    avatar_url: Optional[str] = None
    created_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class AuthResponse(BaseModel):
    """Authentication response - matches API doc exactly."""
    success: bool = True
    userId: str
    token: str


# ==================== Token Models ====================

class Token(BaseModel):
    """JWT token response model."""
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class TokenData(BaseModel):
    """Token payload data."""
    user_id: Optional[str] = None
    username: Optional[str] = None


# ==================== Message Models ====================

class MessageBase(BaseModel):
    """Base message model."""
    content: str = Field(..., min_length=1)
    role: str = Field(..., pattern="^(user|assistant|system)$")


class MessageCreate(BaseModel):
    """Message creation model (user input)."""
    content: str = Field(..., min_length=1)


class MessageInDB(MessageBase):
    """Message model as stored in database."""
    id: Optional[str] = Field(alias="_id")
    conversation_id: str
    user_id: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    metadata: dict = Field(default_factory=dict)
    
    class Config:
        populate_by_name = True


class MessageResponse(MessageBase):
    """Message response model."""
    id: str
    conversation_id: str
    created_at: datetime
    metadata: dict = Field(default_factory=dict)


# ==================== Conversation Models ====================

class ConversationBase(BaseModel):
    """Base conversation model."""
    title: Optional[str] = "New Conversation"


class ConversationCreate(ConversationBase):
    """Conversation creation model."""
    pass


class ConversationUpdate(BaseModel):
    """Conversation update model."""
    title: Optional[str] = None


class ConversationInDB(ConversationBase):
    """Conversation model as stored in database."""
    id: Optional[str] = Field(alias="_id")
    user_id: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    message_count: int = 0
    is_archived: bool = False
    
    class Config:
        populate_by_name = True


class ConversationResponse(ConversationBase):
    """Conversation response model."""
    id: str
    user_id: str
    created_at: datetime
    updated_at: datetime
    message_count: int
    is_archived: bool


class ConversationWithMessages(ConversationResponse):
    """Conversation with messages response model."""
    messages: List[MessageResponse] = []


# ==================== Document Models (for RAG) ====================

class DocumentBase(BaseModel):
    """Base document model for RAG."""
    title: str
    content: str
    source: Optional[str] = None
    doc_type: str = "text"  # text, pdf, url, etc.


class DocumentCreate(DocumentBase):
    """Document creation model."""
    metadata: dict = Field(default_factory=dict)


class DocumentInDB(DocumentBase):
    """Document model as stored in database."""
    id: Optional[str] = Field(alias="_id")
    user_id: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    chunk_ids: List[str] = Field(default_factory=list)
    metadata: dict = Field(default_factory=dict)
    
    class Config:
        populate_by_name = True


class DocumentResponse(DocumentBase):
    """Document response model."""
    id: str
    user_id: str
    created_at: datetime
    metadata: dict


# ==================== Chat Models (API Doc Compliant) ====================

class ChatSendRequest(BaseModel):
    """
    Chat send request - matches API doc exactly.
    POST /api/chat/send
    """
    text: str = Field(default="", description="User message text, can be empty when imageUrl is provided")
    imageUrl: Optional[str] = Field(None, description="Optional image URL")
    memoryId: Optional[str] = Field(None, description="Optional memory ID for context")
    extra: Optional[Dict[str, Any]] = Field(None, description="Optional extra data")


class ChatMessageMeta(BaseModel):
    """Meta information in chat response."""
    memoryId: Optional[str] = None
    imageUrl: Optional[str] = None
    description: Optional[str] = None
    labels: Optional[List[str]] = None
    date: Optional[str] = None
    currentName: Optional[str] = None
    newName: Optional[str] = None
    avatarUrl: Optional[str] = None
    needImage: Optional[bool] = None
    options: Optional[List[str]] = None
    fields: Optional[List[str]] = None
    field: Optional[str] = None
    oldValue: Optional[str] = None
    newValue: Optional[str] = None
    actionType: Optional[str] = None
    
    class Config:
        extra = "allow"


class ChatMessageResponse(BaseModel):
    """
    Chat message response - matches API doc exactly.
    This is the standard response format for all chat operations.
    """
    msgId: str = Field(..., description="Message ID")
    sender: Literal["ai", "user"] = Field("ai", description="Message sender")
    intent: str = Field("chat", description="Intent type")
    content: str = Field(..., description="Response content")
    meta: ChatMessageMeta = Field(default_factory=ChatMessageMeta)
    timestamp: int = Field(..., description="Unix timestamp")
    type: Optional[str] = Field("text", description="Message type")


class ChatHistoryData(BaseModel):
    """Data wrapper for chat history."""
    messages: List[ChatMessageResponse] = []


class ChatHistoryResponse(BaseModel):
    """Chat history response - matches API doc."""
    status: str = "success"
    data: ChatHistoryData


# ==================== Memory Models ====================

class MemoryBase(BaseModel):
    """Base memory model."""
    imageUrl: str = Field(..., description="Image URL")
    description: Optional[str] = Field(None, description="Memory description")
    labels: List[str] = Field(default_factory=list, description="Auto-generated labels")
    date: Optional[str] = Field(None, description="Memory date")


class MemoryCreate(BaseModel):
    """Memory creation model."""
    imageUrl: str
    description: Optional[str] = None
    date: Optional[str] = None


class MemoryUpdate(BaseModel):
    """Memory update model."""
    description: Optional[str] = None
    labels: Optional[List[str]] = None
    date: Optional[str] = None


class MemoryInDB(MemoryBase):
    """Memory model as stored in database."""
    id: Optional[str] = Field(alias="_id")
    user_id: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        populate_by_name = True


class MemoryResponse(MemoryBase):
    """Memory response model."""
    memoryId: str
    created_at: Optional[datetime] = None


# ==================== Upload Models ====================

class UploadResponse(BaseModel):
    """File upload response - matches API doc exactly."""
    success: bool = True
    url: str


# ==================== Speech Models ====================

class SpeechToTextResponse(BaseModel):
    """Speech to text response."""
    success: bool = True
    text: str
    language: Optional[str] = None


# ==================== Legacy Chat Models (backward compatibility) ====================

class ChatRequest(BaseModel):
    """Legacy chat request model - for backward compatibility."""
    message: str = Field(..., min_length=1)
    conversation_id: Optional[str] = None
    use_rag: bool = True
    stream: bool = False


class ChatResponse(BaseModel):
    """Legacy chat response model - for backward compatibility."""
    message: str
    conversation_id: str
    message_id: str
    sources: List[dict] = Field(default_factory=list)
    created_at: datetime


# ==================== RAG Models ====================

class RAGQueryRequest(BaseModel):
    """RAG query request model."""
    query: str = Field(..., min_length=1)
    top_k: int = Field(default=5, ge=1, le=20)
    filter_metadata: Optional[dict] = None


class RAGQueryResponse(BaseModel):
    """RAG query response model."""
    results: List[dict]
    query: str


class EmbeddingRequest(BaseModel):
    """Embedding creation request."""
    text: str = Field(..., min_length=1)


class EmbeddingResponse(BaseModel):
    """Embedding response."""
    embedding: List[float]
    model: str
    dimensions: int
