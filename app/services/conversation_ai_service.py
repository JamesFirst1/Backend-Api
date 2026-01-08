"""
Conversation AI Service
Handles intelligent conversation with intent detection and response generation.
Integrates ChatGPT for natural language understanding and response generation.
"""

import time
import uuid
from datetime import datetime
from typing import Dict, Any, Optional, List

from app.core.database import database
from app.core.config import settings
from app.services.chatgpt_service import chatgpt_service
from app.services.memory_service import memory_service
from app.services.rag_service import rag_service
from app.models.schemas import IntentType, ChatMessageMeta


class ConversationAIService:
    """Service for intelligent conversation handling with intent detection."""
    
    def __init__(self):
        # Intent detection prompt
        self.intent_detection_prompt = """You are an intent classifier. Analyze user messages and return intent in JSON format.

Possible intent types:
- save_memory: User wants to save/record a memory or photo
  Trigger words: "save photo", "save memory", "record", "store", "want to save", "help me record"
  
- search_memory: User wants to find/search/review saved memories
  Trigger words: "find photo", "search", "look for", "review", "show me", "help me find", "any memories of", "want to see"
  
- delete_memory: User wants to delete a memory
  Trigger words: "delete", "remove", "get rid of"
  
- edit_memory: User wants to modify a memory
  Trigger words: "edit", "modify", "change", "update memory"
  
- update_name: User wants to change their name or nickname
  Trigger words: "change name", "call me", "my name is", "update nickname"
  
- update_avatar: User wants to change avatar
  Trigger words: "change avatar", "update avatar", "modify avatar"
  
- update_password: User wants to change password
  Trigger words: "change password", "update password", "modify password"
  
- chat: All other normal conversations

Analyze the user message and return JSON: {\"intent\": \"intent_type\", \"confidence\": 0.9}
Return ONLY JSON, no other content."""

        # Response generation prompts for different intents
        self.response_prompts = {
            IntentType.CHAT: """You are Heart Voice's AI assistant, a warm and empathetic conversational companion.
Respond to users in a kind and caring tone. Keep responses concise yet meaningful.""",
            
            IntentType.SAVE_MEMORY: """User wants to save a memory. Gently guide them to upload a photo.
Tell them they can upload a photo they'd like to save as a memory.""",
            
            IntentType.ADD_DESCRIPTION: """User has uploaded a photo. Gently ask them to describe this memory.
Tell them they can describe the memory in a few words.""",
            
            IntentType.SEARCH_MEMORY: """User wants to search memories. Respond based on search results.
If memories are found, describe them; if not, gently inform the user.""",
            
            IntentType.CONFIRM_DELETE: """User wants to delete a memory. Confirm if they really want to delete it.
Ask whether they want to delete just the photo or the entire memory.""",
            
            IntentType.EDIT_MEMORY: """User wants to edit a memory. Ask which part they'd like to modify: title, description, or date.""",
            
            IntentType.UPDATE_NAME: """User wants to change their name. Tell them their current name and ask for the new one.""",
            
            IntentType.UPDATE_AVATAR: """User wants to change avatar. Guide them to upload a new avatar image.""",
            
            IntentType.UPDATE_PASSWORD: """User wants to change password. Guide them to enter a new password."""
        }
    
    async def process_message(
        self,
        user_id: str,
        text: str,
        image_url: Optional[str] = None,
        memory_id: Optional[str] = None,
        user_context: Optional[Dict[str, Any]] = None,
        conversation_state: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Process a user message and generate appropriate response.
        
        Args:
            user_id: User ID
            text: User message text
            image_url: Optional image URL
            memory_id: Optional memory ID for context
            user_context: User information (name, etc.)
            conversation_state: Current conversation state
            
        Returns:
            ChatMessageResponse-compatible dictionary
        """
        # Generate unique message ID
        msg_id = f"ai-{uuid.uuid4().hex[:8]}"
        timestamp = int(time.time())
        
        # Get or initialize conversation state
        state = conversation_state or {}
        pending_action = state.get("pending_action")
        print(f"[AI] Process message - state: {state}, pending_action: {pending_action}")
        print(f"[AI] text: '{text}', image_url: '{image_url}'")
        
        # Handle pending actions first
        if pending_action:
            return await self._handle_pending_action(
                user_id=user_id,
                text=text,
                image_url=image_url,
                memory_id=memory_id,
                pending_action=pending_action,
                state=state,
                user_context=user_context,
                msg_id=msg_id,
                timestamp=timestamp
            )
        
        # Detect intent
        intent_result = await self._detect_intent(text, memory_id)
        intent = intent_result.get("intent", "chat")
        entities = intent_result.get("entities", {})
        
        # Route to appropriate handler
        if intent == "save_memory":
            return await self._handle_save_memory_start(
                user_id, text, image_url, msg_id, timestamp, user_context
            )
        
        elif intent == "search_memory":
            return await self._handle_search_memory(
                user_id, text, entities, msg_id, timestamp
            )
        
        elif intent == "delete_memory":
            return await self._handle_delete_memory_start(
                user_id, text, memory_id, msg_id, timestamp
            )
        
        elif intent == "edit_memory":
            return await self._handle_edit_memory_start(
                user_id, text, memory_id, msg_id, timestamp
            )
        
        elif intent == "update_name":
            return await self._handle_update_name_start(
                user_id, user_context, msg_id, timestamp
            )
        
        elif intent == "update_avatar":
            return await self._handle_update_avatar_start(
                user_id, msg_id, timestamp
            )
        
        elif intent == "update_password":
            return await self._handle_update_password_start(
                user_id, msg_id, timestamp
            )
        
        else:
            # Normal chat
            return await self._handle_chat(
                user_id, text, user_context, msg_id, timestamp
            )
    
    async def _detect_intent(
        self,
        text: str,
        memory_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Detect user intent from message."""
        try:
            context = f"用户消息: {text}"
            if memory_id:
                context += f"\n当前记忆ID: {memory_id}"
            
            messages = [
                {"role": "system", "content": self.intent_detection_prompt},
                {"role": "user", "content": context}
            ]
            
            print(f"\n=== Intent Detection ===")
            print(f"User message: {text}")
            
            response = await chatgpt_service.client.chat.completions.create(
                model=settings.openai_model,
                messages=messages,
                temperature=0.3,
                max_tokens=150
            )
            
            import json
            raw_response = response.choices[0].message.content.strip()
            print(f"GPT raw response: {raw_response}")
            
            result = json.loads(raw_response)
            print(f"Detected intent: {result.get('intent')}, confidence: {result.get('confidence')}")
            print(f"======================\n")
            
            return result
        
        except Exception as e:
            print(f"Intent detection error: {e}")
            return {"intent": "chat", "confidence": 0.5, "entities": {}}
    
    async def _handle_chat(
        self,
        user_id: str,
        text: str,
        user_context: Optional[Dict[str, Any]],
        msg_id: str,
        timestamp: int
    ) -> Dict[str, Any]:
        """Handle normal chat conversation."""
        user_name = user_context.get("name", "friend") if user_context else "friend"
        
        # Get conversation history
        history = await self._get_conversation_history(user_id, limit=10)
        
        # Get RAG context if available
        rag_context = ""
        try:
            rag_context = await rag_service.get_context_for_query(text, user_id)
        except Exception:
            pass
        
        # Generate response
        system_prompt = f"""You are Heart Voice's AI assistant, a warm and empathetic conversational companion.
The user's name is {user_name}. Respond in a kind and caring tone.
{rag_context}"""
        
        messages = [{"role": "system", "content": system_prompt}]
        messages.extend(history)
        messages.append({"role": "user", "content": text})
        
        response = await chatgpt_service.client.chat.completions.create(
            model=settings.openai_model,
            messages=messages,
            temperature=0.7,
            max_tokens=500
        )
        
        content = response.choices[0].message.content
        
        return {
            "msgId": msg_id,
            "sender": "ai",
            "intent": IntentType.CHAT.value,
            "content": content,
            "meta": {},
            "timestamp": timestamp,
            "type": "text"
        }
    
    async def _handle_save_memory_start(
        self,
        user_id: str,
        text: str,
        image_url: Optional[str],
        msg_id: str,
        timestamp: int,
        user_context: Optional[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Start save memory flow."""
        if image_url:
            # User already provided an image, ask for description
            # Create preliminary memory
            memory = await memory_service.create_memory(
                user_id=user_id,
                image_url=image_url,
                description=None
            )
            
            return {
                "msgId": msg_id,
                "sender": "ai",
                "intent": IntentType.ADD_DESCRIPTION.value,
                "content": "Your photo is ready. Whenever you're ready, you can tell me about this memory.",
                "meta": {
                    "memoryId": memory["memoryId"],
                    "imageUrl": image_url
                },
                "timestamp": timestamp,
                "type": "text",
                "_state": {
                    "pending_action": "add_description",
                    "memory_id": memory["memoryId"],
                    "image_url": image_url
                }
            }
        else:
            # Ask user to upload an image
            return {
                "msgId": msg_id,
                "sender": "ai",
                "intent": IntentType.SAVE_MEMORY.value,
                "content": "Of course. Please upload a photo you'd like to save as a memory.",
                "meta": {"needImage": True},
                "timestamp": timestamp,
                "type": "text",
                "_state": {
                    "pending_action": "upload_memory_image"
                }
            }
    
    async def _handle_pending_action(
        self,
        user_id: str,
        text: str,
        image_url: Optional[str],
        memory_id: Optional[str],
        pending_action: str,
        state: Dict[str, Any],
        user_context: Optional[Dict[str, Any]],
        msg_id: str,
        timestamp: int
    ) -> Dict[str, Any]:
        """Handle pending actions from previous turns."""
        
        if pending_action == "upload_memory_image" and image_url:
            # User uploaded the image for memory
            memory = await memory_service.create_memory(
                user_id=user_id,
                image_url=image_url,
                description=None
            )
            
            return {
                "msgId": msg_id,
                "sender": "ai",
                "intent": IntentType.ADD_DESCRIPTION.value,
                "content": "Your photo is ready. Whenever you're ready, you can tell me about this memory.",
                "meta": {
                    "memoryId": memory["memoryId"],
                    "imageUrl": image_url
                },
                "timestamp": timestamp,
                "type": "text",
                "_state": {
                    "pending_action": "add_description",
                    "memory_id": memory["memoryId"],
                    "image_url": image_url
                }
            }
        
        elif pending_action == "add_description":
            # User provided description
            mem_id = memory_id or state.get("memory_id")
            img_url = state.get("image_url")
            
            if mem_id:
                updated = await memory_service.update_memory(
                    memory_id=mem_id,
                    user_id=user_id,
                    updates={"description": text}
                )
                
                if updated:
                    return {
                        "msgId": msg_id,
                        "sender": "ai",
                        "intent": IntentType.MEMORY_SAVED.value,
                        "content": "This is a beautiful memory. I've saved it for you. You can review or edit it anytime.",
                        "meta": {
                            "memoryId": mem_id,
                            "imageUrl": updated.get("imageUrl") or img_url,
                            "description": text,
                            "labels": updated.get("labels", [])
                        },
                        "timestamp": timestamp,
                        "type": "text"
                    }
        
        elif pending_action == "confirm_delete":
            # User confirmed/denied deletion
            mem_id = memory_id or state.get("memory_id")
            
            # Check if user confirms (more flexible matching)
            text_lower = text.lower()
            confirm_keywords = ["是", "yes", "确认", "确定", "删除", "可以", "好"]
            is_confirm = any(keyword in text_lower for keyword in confirm_keywords)
            deny_keywords = ["不", "no", "取消", "算了", "保留"]
            is_deny = any(keyword in text_lower for keyword in deny_keywords)
            
            if is_confirm and not is_deny:
                if mem_id:
                    await memory_service.delete_memory(mem_id, user_id)
                    
                return {
                    "msgId": msg_id,
                    "sender": "ai",
                    "intent": IntentType.MEMORY_DELETED.value,
                    "content": "Alright, I've deleted that memory for you. You can always add new ones whenever you'd like.",
                    "meta": {"memoryId": mem_id},
                    "timestamp": timestamp,
                    "type": "text"
                }
            else:
                return {
                    "msgId": msg_id,
                    "sender": "ai",
                    "intent": IntentType.CHAT.value,
                    "content": "Okay, we'll keep this memory. Is there anything else I can help you with?",
                    "meta": {},
                    "timestamp": timestamp,
                    "type": "text"
                }
        
        elif pending_action == "update_name_value":
            # User provided new name
            users_collection = database.db.users
            from bson import ObjectId
            
            await users_collection.update_one(
                {"_id": ObjectId(user_id)},
                {"$set": {"name": text, "updated_at": datetime.utcnow()}}
            )
            
            return {
                "msgId": msg_id,
                "sender": "ai",
                "intent": IntentType.NAME_CHANGED.value,
                "content": f"Perfect, I've updated your name to {text}. You can change it again anytime if needed.",
                "meta": {"newName": text},
                "timestamp": timestamp,
                "type": "text"
            }
        
        elif pending_action == "upload_avatar":
            # User uploaded avatar
            if image_url:
                users_collection = database.db.users
                from bson import ObjectId
                
                await users_collection.update_one(
                    {"_id": ObjectId(user_id)},
                    {"$set": {"avatar_url": image_url, "updated_at": datetime.utcnow()}}
                )
                
                return {
                    "msgId": msg_id,
                    "sender": "ai",
                    "intent": IntentType.AVATAR_UPDATED.value,
                    "content": "All done. Your avatar has been updated. Feel free to change it anytime.",
                    "meta": {"avatarUrl": image_url},
                    "timestamp": timestamp,
                    "type": "text"
                }
        
        elif pending_action == "new_password":
            # User provided new password
            return {
                "msgId": msg_id,
                "sender": "ai",
                "intent": IntentType.CONFIRM_PASSWORD.value,
                "content": "Okay. Please enter the new password again to confirm.",
                "meta": {},
                "timestamp": timestamp,
                "type": "text",
                "_state": {
                    "pending_action": "confirm_password",
                    "new_password": text
                }
            }
        
        elif pending_action == "select_memory_to_edit":
            # User selected a memory by number or description
            available_memories = state.get("available_memories", [])
            
            # Try to parse as number (1, 2, 3...)
            try:
                index = int(text) - 1
                if 0 <= index < len(available_memories):
                    selected_memory_id = available_memories[index]
                else:
                    return {
                        "msgId": msg_id,
                        "sender": "ai",
                        "intent": IntentType.CHAT.value,
                        "content": f"请输入 1 到 {len(available_memories)} 之间的数字。",
                        "meta": {},
                        "timestamp": timestamp,
                        "type": "text"
                    }
            except ValueError:
                # User provided description/keyword, search in available memories
                selected_memory_id = None
                for mem_id in available_memories:
                    memory = await memory_service.get_memory(mem_id, user_id)
                    if memory and text.lower() in memory.get("description", "").lower():
                        selected_memory_id = mem_id
                        break
                
                if not selected_memory_id:
                    return {
                        "msgId": msg_id,
                        "sender": "ai",
                        "intent": IntentType.CHAT.value,
                        "content": "Sorry, I couldn't find a matching memory. Please select again or enter a number.",
                        "meta": {},
                        "timestamp": timestamp,
                        "type": "text"
                    }
            
            # Now proceed to field selection
            return {
                "msgId": msg_id,
                "sender": "ai",
                "intent": IntentType.EDIT_MEMORY.value,
                "content": "Okay. Which part would you like to modify: description, tags, or date?",
                "meta": {
                    "memoryId": selected_memory_id,
                    "fields": ["description", "labels", "date"]
                },
                "timestamp": timestamp,
                "type": "text",
                "_state": {
                    "pending_action": "edit_memory_field",
                    "memory_id": selected_memory_id
                }
            }
        
        elif pending_action == "edit_memory_field":
            # Step 2: User selected which field to edit
            mem_id = memory_id or state.get("memory_id")
            field = text.lower()
            
            # Normalize field name
            field_mapping = {
                "标题": "title",
                "描述": "description", 
                "description": "description",
                "标签": "labels",
                "日期": "date",
                "date": "date"
            }
            
            normalized_field = field_mapping.get(field)
            
            if not normalized_field:
                return {
                    "msgId": msg_id,
                    "sender": "ai",
                    "intent": IntentType.CHAT.value,
                    "content": "请选择要修改的字段：标题、描述或日期",
                    "meta": {},
                    "timestamp": timestamp,
                    "type": "text"
                }
            
            # Get current memory to show old value
            if mem_id:
                memory = await memory_service.get_memory(mem_id, user_id)
                old_value = memory.get(normalized_field, "未设置") if memory else "未设置"
            else:
                old_value = "未设置"
            
            return {
                "msgId": msg_id,
                "sender": "ai",
                "intent": IntentType.ASK_NEW_VALUE.value,
                "content": f"当前的{field}是：{old_value}\n\n请告诉我新的{field}内容。",
                "meta": {
                    "memoryId": mem_id,
                    "field": normalized_field,
                    "oldValue": old_value
                },
                "timestamp": timestamp,
                "type": "text",
                "_state": {
                    "pending_action": "update_memory_value",
                    "memory_id": mem_id,
                    "field": normalized_field
                }
            }
        
        elif pending_action == "update_memory_value":
            # Step 3: User provided new value
            mem_id = memory_id or state.get("memory_id")
            field = state.get("field")
            
            if mem_id and field:
                updates = {field: text}
                updated = await memory_service.update_memory(
                    memory_id=mem_id,
                    user_id=user_id,
                    updates=updates
                )
                
                if updated:
                    return {
                        "msgId": msg_id,
                        "sender": "ai",
                        "intent": IntentType.MEMORY_UPDATED.value,
                        "content": f"Perfect. I've updated the {field} for you.",
                        "meta": {
                            "memoryId": mem_id,
                            "field": field,
                            "newValue": text
                        },
                        "timestamp": timestamp,
                        "type": "text"
                    }
            
            return {
                "msgId": msg_id,
                "sender": "ai",
                "intent": IntentType.CHAT.value,
                "content": "Sorry, the update failed. Please try again.",
                "meta": {},
                "timestamp": timestamp,
                "type": "text"
            }
        
        elif pending_action == "confirm_password":
            # User confirmed password
            new_password = state.get("new_password")
            
            if text == new_password:
                # Update password
                from app.core.security import get_password_hash
                users_collection = database.db.users
                from bson import ObjectId
                
                await users_collection.update_one(
                    {"_id": ObjectId(user_id)},
                    {"$set": {
                        "hashed_password": get_password_hash(text),
                        "updated_at": datetime.utcnow()
                    }}
                )
                
                return {
                    "msgId": msg_id,
                    "sender": "ai",
                    "intent": IntentType.PASSWORD_UPDATED.value,
                    "content": "Perfect. Your password has been securely updated. If you forget it, I'll help you recover it.",
                    "meta": {},
                    "timestamp": timestamp,
                    "type": "text"
                }
            else:
                return {
                    "msgId": msg_id,
                    "sender": "ai",
                    "intent": IntentType.UPDATE_PASSWORD.value,
                    "content": "The passwords don't match. Please enter the new password again.",
                    "meta": {},
                    "timestamp": timestamp,
                    "type": "text",
                    "_state": {"pending_action": "new_password"}
                }
        
        # Default: treat as chat
        return await self._handle_chat(user_id, text, user_context, msg_id, timestamp)
    
    async def _handle_search_memory(
        self,
        user_id: str,
        text: str,
        entities: Dict[str, Any],
        msg_id: str,
        timestamp: int
    ) -> Dict[str, Any]:
        """Handle memory search."""
        # Search memories
        memories = await memory_service.search_memories(user_id, text)
        
        if memories:
            # Return first result (can be extended to return multiple)
            memory = memories[0]
            return {
                "msgId": msg_id,
                "sender": "ai",
                "intent": IntentType.SEARCH_MEMORY.value,
                "content": f"我找到了这个记忆：",
                "meta": {
                    "memoryId": memory["memoryId"],
                    "imageUrl": memory.get("imageUrl"),
                    "description": memory.get("description"),
                    "date": memory.get("date")
                },
                "timestamp": timestamp,
                "type": "text"
            }
        else:
            return {
                "msgId": msg_id,
                "sender": "ai",
                "intent": IntentType.CHAT.value,
                "content": "I'm sorry, I couldn't find any related memories. You can try searching with other keywords, or save new memories.",
                "meta": {},
                "timestamp": timestamp,
                "type": "text"
            }
    
    async def _handle_delete_memory_start(
        self,
        user_id: str,
        text: str,
        memory_id: Optional[str],
        msg_id: str,
        timestamp: int
    ) -> Dict[str, Any]:
        """Start delete memory flow."""
        # If no memory_id provided, search for memories
        if not memory_id:
            memories = await memory_service.search_memories(user_id, text)
            if memories:
                memory_id = memories[0]["memoryId"]
                return {
                    "msgId": msg_id,
                    "sender": "ai",
                    "intent": IntentType.CONFIRM_DELETE.value,
                    "content": f"Are you sure you want to delete this memory?\n\nDescription: {memories[0].get('description', 'No description')}",
                    "meta": {
                        "memoryId": memory_id,
                        "imageUrl": memories[0].get("imageUrl"),
                        "description": memories[0].get("description")
                    },
                    "timestamp": timestamp,
                    "type": "text",
                    "_state": {
                        "pending_action": "confirm_delete",
                        "memory_id": memory_id
                    }
                }
            else:
                return {
                    "msgId": msg_id,
                    "sender": "ai",
                    "intent": IntentType.CHAT.value,
                    "content": "I'm sorry, I couldn't find any related memories. You can tell me keywords from the memory, or search for memories first before deleting.",
                    "meta": {},
                    "timestamp": timestamp,
                    "type": "text"
                }
        
        return {
            "msgId": msg_id,
            "sender": "ai",
            "intent": IntentType.CONFIRM_DELETE.value,
            "content": "Of course. Are you sure you want to delete this memory?",
            "meta": {
                "memoryId": memory_id,
                "options": ["photo", "memory"]
            },
            "timestamp": timestamp,
            "type": "text",
            "_state": {
                "pending_action": "confirm_delete",
                "memory_id": memory_id
            }
        }
    
    async def _handle_edit_memory_start(
        self,
        user_id: str,
        text: str,
        memory_id: Optional[str],
        msg_id: str,
        timestamp: int
    ) -> Dict[str, Any]:
        """Start edit memory flow."""
        # If no memoryId provided, ask user to specify which memory
        if not memory_id:
            # Get recent memories to help user choose
            recent_memories = await memory_service.list_memories(user_id, limit=5)
            
            if not recent_memories:
                return {
                    "msgId": msg_id,
                    "sender": "ai",
                    "intent": IntentType.CHAT.value,
                    "content": "您还没有保存任何记忆。请先保存一些记忆后再进行编辑。",
                    "meta": {},
                    "timestamp": timestamp,
                    "type": "text"
                }
            
            # List recent memories for user to choose
            memory_list = "\n".join([
                f"{i+1}. {mem.get('description', 'No description')[:30]}... (Date: {mem.get('date', 'Unknown')})"
                for i, mem in enumerate(recent_memories)
            ])
            
            return {
                "msgId": msg_id,
                "sender": "ai",
                "intent": IntentType.EDIT_MEMORY.value,
                "content": f"Please tell me which memory you'd like to modify:\n\n{memory_list}\n\nYou can say a number (like: 1) or keywords from the description to select.",
                "meta": {
                    "memories": [
                        {
                            "memoryId": mem.get("memoryId"),
                            "description": mem.get("description", "")[:50],
                            "date": mem.get("date")
                        }
                        for mem in recent_memories
                    ]
                },
                "timestamp": timestamp,
                "type": "text",
                "_state": {
                    "pending_action": "select_memory_to_edit",
                    "available_memories": [mem.get("memoryId") for mem in recent_memories]
                }
            }
        
        # If memoryId provided, proceed to field selection
        return {
            "msgId": msg_id,
            "sender": "ai",
            "intent": IntentType.EDIT_MEMORY.value,
            "content": "Of course. Which part would you like to modify: title, description, or date?",
            "meta": {
                "memoryId": memory_id,
                "fields": ["title", "description", "date"]
            },
            "timestamp": timestamp,
            "type": "text",
            "_state": {
                "pending_action": "edit_memory_field",
                "memory_id": memory_id
            }
        }
    
    async def _handle_update_name_start(
        self,
        user_id: str,
        user_context: Optional[Dict[str, Any]],
        msg_id: str,
        timestamp: int
    ) -> Dict[str, Any]:
        """Start update name flow."""
        current_name = user_context.get("name", "Not set") if user_context else "Not set"
        
        return {
            "msgId": msg_id,
            "sender": "ai",
            "intent": IntentType.UPDATE_NAME.value,
            "content": f"Of course. Your current name is {current_name}. What would you like to change it to?",
            "meta": {"currentName": current_name},
            "timestamp": timestamp,
            "type": "text",
            "_state": {"pending_action": "update_name_value"}
        }
    
    async def _handle_update_avatar_start(
        self,
        user_id: str,
        msg_id: str,
        timestamp: int
    ) -> Dict[str, Any]:
        """Start update avatar flow."""
        return {
            "msgId": msg_id,
            "sender": "ai",
            "intent": IntentType.UPDATE_AVATAR.value,
            "content": "Okay. When you're ready, please select a photo from your gallery. Once confirmed, I'll update your avatar.",
            "meta": {},
            "timestamp": timestamp,
            "type": "text",
            "_state": {"pending_action": "upload_avatar"}
        }
    
    async def _handle_update_password_start(
        self,
        user_id: str,
        msg_id: str,
        timestamp: int
    ) -> Dict[str, Any]:
        """Start update password flow."""
        return {
            "msgId": msg_id,
            "sender": "ai",
            "intent": IntentType.UPDATE_PASSWORD.value,
            "content": "No problem. To protect your account security, I'll guide you step by step. Please enter your new password.",
            "meta": {},
            "timestamp": timestamp,
            "type": "text",
            "_state": {"pending_action": "new_password"}
        }
    
    async def _get_conversation_history(
        self,
        user_id: str,
        limit: int = 10
    ) -> List[Dict[str, str]]:
        """Get recent conversation history."""
        messages_collection = database.db.messages
        
        cursor = messages_collection.find(
            {"user_id": user_id}
        ).sort("created_at", -1).limit(limit)
        
        messages = []
        async for msg in cursor:
            messages.append({
                "role": msg.get("role", "user"),
                "content": msg.get("content", "")
            })
        
        # Reverse to get chronological order
        return list(reversed(messages))


# Global conversation AI service instance
conversation_ai_service = ConversationAIService()


async def get_conversation_ai_service() -> ConversationAIService:
    """Dependency to get conversation AI service instance."""
    return conversation_ai_service
