"""
RAG (Retrieval-Augmented Generation) Service
Handles vector storage, embedding generation, and semantic search.
"""

import os
from typing import List, Dict, Any, Optional
from datetime import datetime

from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_openai import OpenAIEmbeddings
from langchain_community.vectorstores import Chroma
from langchain.schema import Document as LangchainDocument

from app.core.config import settings
from app.core.database import database


class RAGService:
    """Service for RAG operations including embedding and retrieval."""
    
    def __init__(self):
        self._embeddings: Optional[OpenAIEmbeddings] = None
        self._vectorstore: Optional[Chroma] = None
        self._text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
            length_function=len,
            separators=["\n\n", "\n", "。", ".", " ", ""]
        )
    
    @property
    def embeddings(self) -> OpenAIEmbeddings:
        """Get or create OpenAI embeddings instance."""
        if self._embeddings is None:
            self._embeddings = OpenAIEmbeddings(
                openai_api_key=settings.openai_api_key,
                model=settings.openai_embedding_model
            )
        return self._embeddings
    
    @property
    def vectorstore(self) -> Chroma:
        """Get or create Chroma vectorstore instance."""
        if self._vectorstore is None:
            # Ensure directory exists
            os.makedirs(settings.chroma_persist_directory, exist_ok=True)
            
            self._vectorstore = Chroma(
                collection_name="heart_voice_documents",
                embedding_function=self.embeddings,
                persist_directory=settings.chroma_persist_directory
            )
        return self._vectorstore
    
    def split_text(self, text: str) -> List[str]:
        """Split text into chunks for embedding."""
        return self._text_splitter.split_text(text)
    
    async def add_document(
        self, 
        content: str, 
        metadata: Dict[str, Any],
        user_id: str,
        doc_id: str
    ) -> List[str]:
        """
        Add a document to the vector store.
        
        Args:
            content: Document content
            metadata: Document metadata
            user_id: Owner user ID
            doc_id: Document ID in MongoDB
            
        Returns:
            List of chunk IDs
        """
        # Split content into chunks
        chunks = self.split_text(content)
        
        # Create Langchain documents with metadata
        documents = []
        for i, chunk in enumerate(chunks):
            doc_metadata = {
                **metadata,
                "user_id": user_id,
                "doc_id": doc_id,
                "chunk_index": i,
                "total_chunks": len(chunks),
                "created_at": datetime.utcnow().isoformat()
            }
            documents.append(LangchainDocument(
                page_content=chunk,
                metadata=doc_metadata
            ))
        
        # Add to vector store
        chunk_ids = self.vectorstore.add_documents(documents)
        
        return chunk_ids
    
    async def search(
        self, 
        query: str, 
        user_id: Optional[str] = None,
        top_k: int = 5,
        filter_metadata: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Search for similar documents.
        
        Args:
            query: Search query
            user_id: Filter by user ID
            top_k: Number of results to return
            filter_metadata: Additional metadata filters
            
        Returns:
            List of search results with content and metadata
        """
        # Build filter
        where_filter = {}
        if user_id:
            where_filter["user_id"] = user_id
        if filter_metadata:
            where_filter.update(filter_metadata)
        
        # Perform similarity search
        if where_filter:
            results = self.vectorstore.similarity_search_with_score(
                query,
                k=top_k,
                filter=where_filter
            )
        else:
            results = self.vectorstore.similarity_search_with_score(
                query,
                k=top_k
            )
        
        # Format results
        formatted_results = []
        for doc, score in results:
            formatted_results.append({
                "content": doc.page_content,
                "metadata": doc.metadata,
                "similarity_score": float(score)
            })
        
        return formatted_results
    
    async def delete_document(self, doc_id: str) -> bool:
        """
        Delete a document and its chunks from the vector store.
        
        Args:
            doc_id: Document ID to delete
            
        Returns:
            True if successful
        """
        try:
            # Delete by metadata filter
            self.vectorstore.delete(
                filter={"doc_id": doc_id}
            )
            return True
        except Exception as e:
            print(f"Error deleting document: {e}")
            return False
    
    async def get_embedding(self, text: str) -> List[float]:
        """
        Get embedding vector for text.
        
        Args:
            text: Text to embed
            
        Returns:
            Embedding vector
        """
        embedding = self.embeddings.embed_query(text)
        return embedding
    
    async def get_context_for_query(
        self, 
        query: str, 
        user_id: str,
        max_tokens: int = 2000
    ) -> str:
        """
        Get relevant context for a query to augment LLM response.
        
        Args:
            query: User query
            user_id: User ID for filtering
            max_tokens: Maximum tokens for context
            
        Returns:
            Formatted context string
        """
        # Search for relevant documents
        results = await self.search(
            query=query,
            user_id=user_id,
            top_k=5
        )
        
        if not results:
            return ""
        
        # Build context string
        context_parts = []
        total_length = 0
        
        for result in results:
            content = result["content"]
            # Rough token estimation (4 chars per token)
            estimated_tokens = len(content) // 4
            
            if total_length + estimated_tokens > max_tokens:
                break
            
            context_parts.append(f"---\n{content}")
            total_length += estimated_tokens
        
        if context_parts:
            context = "相关上下文信息:\n" + "\n".join(context_parts)
            return context
        
        return ""


# Global RAG service instance
rag_service = RAGService()


async def get_rag_service() -> RAGService:
    """Dependency to get RAG service instance."""
    return rag_service
