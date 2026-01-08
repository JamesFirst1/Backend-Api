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
        
        # Remove common words and extract meaningful keywords
        common_words = ['我', '想', '要', '的', '了', '是', '在', '有', '和', '与', '或', '看', '找', '搜索', '查找', '回顾', '帮我', '给我', '删除', '记忆', '照片']
        
        # Remove common words from query
        keywords = []
        temp_query = query
        for common in common_words:
            temp_query = temp_query.replace(common, ' ')
        
        # Split and clean
        parts = temp_query.split()
        for part in parts:
            part = part.strip()
            if len(part) >= 2:
                keywords.append(part)
        
        # If no keywords extracted, try to find any 2+ char substring
        if not keywords:
            import re
            # Extract all Chinese character sequences
            chinese_parts = re.findall(r'[\u4e00-\u9fff]{2,}', query)
            for part in chinese_parts:
                # Remove common words
                for common in common_words:
                    part = part.replace(common, '')
                if len(part) >= 2:
                    keywords.append(part)
        
        # If still no keywords, use original query
        if not keywords:
            keywords = [query]
        
        # Build search conditions
        or_conditions = []
        for keyword in keywords:
            or_conditions.append({"description": {"$regex": keyword, "$options": "i"}})
            or_conditions.append({"labels": {"$in": [keyword]}})
            or_conditions.append({"labels": {"$regex": keyword, "$options": "i"}})
        
        search_filter = {
            "user_id": user_id,
            "$or": or_conditions
        }
        
        print(f"[MEMORY SEARCH] Query: '{query}', Keywords: {keywords}, Filter: {search_filter}")
        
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
        
        print(f"[MEMORY SEARCH] Found {len(memories)} memories")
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
                    "content": "Extract 3-5 keyword tags from the following memory description for search and categorization. Return only the tags, separated by commas, with no other content. Tags should be brief (1-3 words) and in English."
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
