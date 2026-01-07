"""
Documents API Routes
Handles document management for RAG functionality.
"""

from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from bson import ObjectId

from app.core.database import database
from app.core.security import get_current_active_user
from app.services import rag_service
from app.models import (
    DocumentCreate,
    DocumentResponse,
    RAGQueryRequest,
    RAGQueryResponse,
    EmbeddingRequest,
    EmbeddingResponse
)

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post("/", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def create_document(
    document: DocumentCreate,
    current_user: dict = Depends(get_current_active_user)
):
    """
    Create a new document for RAG.
    
    - **title**: Document title
    - **content**: Document content
    - **source**: Source URL or reference (optional)
    - **doc_type**: Document type (text, pdf, url)
    - **metadata**: Additional metadata
    """
    user_id = str(current_user["_id"])
    documents_collection = database.db.documents
    
    # Create document in MongoDB
    doc = {
        "user_id": user_id,
        "title": document.title,
        "content": document.content,
        "source": document.source,
        "doc_type": document.doc_type,
        "metadata": document.metadata,
        "created_at": datetime.utcnow(),
        "chunk_ids": []
    }
    
    result = await documents_collection.insert_one(doc)
    doc_id = str(result.inserted_id)
    
    # Add to vector store
    try:
        chunk_ids = await rag_service.add_document(
            content=document.content,
            metadata={
                "title": document.title,
                "source": document.source,
                "doc_type": document.doc_type,
                **document.metadata
            },
            user_id=user_id,
            doc_id=doc_id
        )
        
        # Update document with chunk IDs
        await documents_collection.update_one(
            {"_id": ObjectId(doc_id)},
            {"$set": {"chunk_ids": chunk_ids}}
        )
    except Exception as e:
        # Rollback MongoDB document if vector store fails
        await documents_collection.delete_one({"_id": ObjectId(doc_id)})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process document for RAG: {str(e)}"
        )
    
    return DocumentResponse(
        id=doc_id,
        user_id=user_id,
        title=document.title,
        content=document.content,
        source=document.source,
        doc_type=document.doc_type,
        created_at=doc["created_at"],
        metadata=document.metadata
    )


@router.get("/", response_model=List[DocumentResponse])
async def list_documents(
    skip: int = 0,
    limit: int = 20,
    doc_type: Optional[str] = None,
    current_user: dict = Depends(get_current_active_user)
):
    """
    List user's documents.
    
    - **skip**: Number of documents to skip
    - **limit**: Maximum number of documents to return
    - **doc_type**: Filter by document type
    """
    user_id = str(current_user["_id"])
    documents_collection = database.db.documents
    
    query = {"user_id": user_id}
    if doc_type:
        query["doc_type"] = doc_type
    
    cursor = documents_collection.find(query).sort("created_at", -1).skip(skip).limit(limit)
    
    documents = []
    async for doc in cursor:
        documents.append(DocumentResponse(
            id=str(doc["_id"]),
            user_id=doc["user_id"],
            title=doc["title"],
            content=doc["content"][:500] + "..." if len(doc["content"]) > 500 else doc["content"],
            source=doc.get("source"),
            doc_type=doc.get("doc_type", "text"),
            created_at=doc["created_at"],
            metadata=doc.get("metadata", {})
        ))
    
    return documents


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: str,
    current_user: dict = Depends(get_current_active_user)
):
    """
    Get a specific document.
    """
    user_id = str(current_user["_id"])
    documents_collection = database.db.documents
    
    doc = await documents_collection.find_one({
        "_id": ObjectId(document_id),
        "user_id": user_id
    })
    
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )
    
    return DocumentResponse(
        id=str(doc["_id"]),
        user_id=doc["user_id"],
        title=doc["title"],
        content=doc["content"],
        source=doc.get("source"),
        doc_type=doc.get("doc_type", "text"),
        created_at=doc["created_at"],
        metadata=doc.get("metadata", {})
    )


@router.delete("/{document_id}")
async def delete_document(
    document_id: str,
    current_user: dict = Depends(get_current_active_user)
):
    """
    Delete a document and its embeddings.
    """
    user_id = str(current_user["_id"])
    documents_collection = database.db.documents
    
    # Verify document exists
    doc = await documents_collection.find_one({
        "_id": ObjectId(document_id),
        "user_id": user_id
    })
    
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )
    
    # Delete from vector store
    await rag_service.delete_document(document_id)
    
    # Delete from MongoDB
    await documents_collection.delete_one({"_id": ObjectId(document_id)})
    
    return {"message": "Document deleted successfully"}


@router.post("/search", response_model=RAGQueryResponse)
async def search_documents(
    query: RAGQueryRequest,
    current_user: dict = Depends(get_current_active_user)
):
    """
    Search documents using semantic similarity.
    
    - **query**: Search query
    - **top_k**: Number of results to return (default: 5)
    - **filter_metadata**: Additional metadata filters
    """
    user_id = str(current_user["_id"])
    
    results = await rag_service.search(
        query=query.query,
        user_id=user_id,
        top_k=query.top_k,
        filter_metadata=query.filter_metadata
    )
    
    return RAGQueryResponse(
        results=results,
        query=query.query
    )


@router.post("/embed", response_model=EmbeddingResponse)
async def get_embedding(
    request: EmbeddingRequest,
    current_user: dict = Depends(get_current_active_user)
):
    """
    Get embedding vector for text.
    
    - **text**: Text to embed
    """
    from app.core.config import settings
    
    embedding = await rag_service.get_embedding(request.text)
    
    return EmbeddingResponse(
        embedding=embedding,
        model=settings.openai_embedding_model,
        dimensions=len(embedding)
    )


@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    title: Optional[str] = None,
    current_user: dict = Depends(get_current_active_user)
):
    """
    Upload a text file as a document.
    
    Supported formats: .txt, .md
    """
    user_id = str(current_user["_id"])
    documents_collection = database.db.documents
    
    # Validate file type
    allowed_extensions = [".txt", ".md"]
    file_ext = "." + file.filename.split(".")[-1].lower() if "." in file.filename else ""
    
    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File type not supported. Allowed: {allowed_extensions}"
        )
    
    # Read file content
    content = await file.read()
    try:
        text_content = content.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not decode file. Please ensure it's UTF-8 encoded."
        )
    
    # Create document
    doc_title = title or file.filename
    
    doc = {
        "user_id": user_id,
        "title": doc_title,
        "content": text_content,
        "source": file.filename,
        "doc_type": "file",
        "metadata": {
            "filename": file.filename,
            "content_type": file.content_type,
            "size": len(content)
        },
        "created_at": datetime.utcnow(),
        "chunk_ids": []
    }
    
    result = await documents_collection.insert_one(doc)
    doc_id = str(result.inserted_id)
    
    # Add to vector store
    try:
        chunk_ids = await rag_service.add_document(
            content=text_content,
            metadata={
                "title": doc_title,
                "source": file.filename,
                "doc_type": "file"
            },
            user_id=user_id,
            doc_id=doc_id
        )
        
        await documents_collection.update_one(
            {"_id": ObjectId(doc_id)},
            {"$set": {"chunk_ids": chunk_ids}}
        )
    except Exception as e:
        await documents_collection.delete_one({"_id": ObjectId(doc_id)})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process document for RAG: {str(e)}"
        )
    
    return DocumentResponse(
        id=doc_id,
        user_id=user_id,
        title=doc_title,
        content=text_content[:500] + "..." if len(text_content) > 500 else text_content,
        source=file.filename,
        doc_type="file",
        created_at=doc["created_at"],
        metadata=doc["metadata"]
    )
