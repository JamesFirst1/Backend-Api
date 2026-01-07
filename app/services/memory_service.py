"""
Memory Service
Handles memory storage, search, and management for the Heart Voice app.
"""

from datetime import datetime
from typing import List, Optional, Dict, Any
from bson import ObjectId

from app.core.database import database
from app.core.config import settings
from app.services.chatgpt_service import chatgpt_service


class MemoryService:
    """Service for memory management."""
    
    async def create_memory(
        self,
        user_id: str,
        image_url: str,
        description: Optional[str] = None,
        date: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Create a new memory.
        
        Args:
            user_id: User ID
            image_url: URL of the memory image
            description: Optional description
            date: Optional date string
            
        Returns:
            Created memory document
        """
        memories_collection = database.db.memories
        
        # Generate labels from description if provided
        labels = []
        if description:
            labels = await self._generate_labels(description)
        
        memory_doc = {
            "user_id": user_id,
            "imageUrl": image_url,
            "description": description,
            "labels": labels,
            "date": date or datetime.utcnow().strftime("%Y-%m-%d"),
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow()
        }
        
        result = await memories_collection.insert_one(memory_doc)
        memory_doc["_id"] = result.inserted_id
        
        return {
            "memoryId": str(result.inserted_id),
            "imageUrl": image_url,
            "description": description,
            "labels": labels,
            "date": memory_doc["date"],
            "created_at": memory_doc["created_at"]
        }
    
    async def get_memory(self, memory_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific memory by ID."""
        memories_collection = database.db.memories
        
        memory = await memories_collection.find_one({
            "_id": ObjectId(memory_id),
            "user_id": user_id
        })
        
        if not memory:
            return None
        
        return {
            "memoryId": str(memory["_id"]),
            "imageUrl": memory.get("imageUrl"),
            "description": memory.get("description"),
            "labels": memory.get("labels", []),
            "date": memory.get("date"),
            "created_at": memory.get("created_at")
        }
    
    async def search_memories(
        self,
        user_id: str,
        query: str,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Search memories by query (description or labels).
        
        Args:
            user_id: User ID
            query: Search query
            limit: Maximum number of results
            
        Returns:
            List of matching memories
        """
        memories_collection = database.db.memories
        
        # Search in description and labels
        search_filter = {
            "user_id": user_id,
            "$or": [
                {"description": {"$regex": query, "$options": "i"}},
                {"labels": {"$regex": query, "$options": "i"}}
            ]
        }
        
        cursor = memories_collection.find(search_filter).sort("created_at", -1).limit(limit)
        
        memories = []
        async for memory in cursor:
            memories.append({
                "memoryId": str(memory["_id"]),
                "imageUrl": memory.get("imageUrl"),
                "description": memory.get("description"),
                "labels": memory.get("labels", []),
                "date": memory.get("date"),
                "created_at": memory.get("created_at")
            })
        
        return memories
    
    async def update_memory(
        self,
        memory_id: str,
        user_id: str,
        updates: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """
        Update a memory.
        
        Args:
            memory_id: Memory ID
            user_id: User ID
            updates: Fields to update
            
        Returns:
            Updated memory or None if not found
        """
        memories_collection = database.db.memories
        
        # Build update document
        update_doc = {"updated_at": datetime.utcnow()}
        
        if "description" in updates:
            update_doc["description"] = updates["description"]
            # Regenerate labels if description changed
            update_doc["labels"] = await self._generate_labels(updates["description"])
        
        if "labels" in updates:
            update_doc["labels"] = updates["labels"]
        
        if "date" in updates:
            update_doc["date"] = updates["date"]
        
        result = await memories_collection.update_one(
            {"_id": ObjectId(memory_id), "user_id": user_id},
            {"$set": update_doc}
        )
        
        if result.matched_count == 0:
            return None
        
        return await self.get_memory(memory_id, user_id)
    
    async def delete_memory(self, memory_id: str, user_id: str) -> bool:
        """
        Delete a memory.
        
        Args:
            memory_id: Memory ID
            user_id: User ID
            
        Returns:
            True if deleted, False if not found
        """
        memories_collection = database.db.memories
        
        result = await memories_collection.delete_one({
            "_id": ObjectId(memory_id),
            "user_id": user_id
        })
        
        return result.deleted_count > 0
    
    async def list_memories(
        self,
        user_id: str,
        skip: int = 0,
        limit: int = 20
    ) -> List[Dict[str, Any]]:
        """
        List all memories for a user.
        
        Args:
            user_id: User ID
            skip: Number to skip
            limit: Maximum number of results
            
        Returns:
            List of memories
        """
        memories_collection = database.db.memories
        
        cursor = memories_collection.find(
            {"user_id": user_id}
        ).sort("created_at", -1).skip(skip).limit(limit)
        
        memories = []
        async for memory in cursor:
            memories.append({
                "memoryId": str(memory["_id"]),
                "imageUrl": memory.get("imageUrl"),
                "description": memory.get("description"),
                "labels": memory.get("labels", []),
                "date": memory.get("date"),
                "created_at": memory.get("created_at")
            })
        
        return memories
    
    async def _generate_labels(self, description: str) -> List[str]:
        """
        Generate labels from description using ChatGPT.
        
        Args:
            description: Memory description
            
        Returns:
            List of labels
        """
        if not description:
            return []
        
        try:
            messages = [
                {
                    "role": "system",
                    "content": "从以下记忆描述中提取3-5个关键词标签，用于搜索和分类。只返回标签，用逗号分隔，不要其他内容。标签应该简短（1-3个词）。"
                },
                {
                    "role": "user",
                    "content": description
                }
            ]
            
            response = await chatgpt_service.client.chat.completions.create(
                model=settings.openai_model,
                messages=messages,
                temperature=0.3,
                max_tokens=100
            )
            
            labels_text = response.choices[0].message.content.strip()
            labels = [label.strip() for label in labels_text.split(",") if label.strip()]
            return labels[:5]  # Maximum 5 labels
        
        except Exception as e:
            print(f"Error generating labels: {e}")
            return []


# Global memory service instance
memory_service = MemoryService()


async def get_memory_service() -> MemoryService:
    """Dependency to get memory service instance."""
    return memory_service
