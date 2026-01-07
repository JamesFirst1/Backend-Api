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
        self.intent_detection_prompt = """你是意图分类器。严格分析用户消息并返回JSON格式的意图。

可能的意图类型:
- save_memory: 用户明确表示想保存/记录记忆或照片
  触发词: "保存照片", "保存记忆", "记录", "存一下", "想保存", "帮我记录"
  
- search_memory: 用户想查找/搜索/回顾已保存的记忆
  触发词: "找照片", "搜索", "查找", "回顾", "看看", "show me", "帮我找", "有没有xxx的记忆", "想看", "查看"
  
- delete_memory: 用户想删除某个记忆
  触发词: "删除", "去掉", "remove"
  
- edit_memory: 用户想修改某个记忆的内容
  触发词: "修改", "改一下", "edit", "update记忆"
  
- update_name: 用户想修改自己的名字或昵称
  触发词: "改名字", "叫我", "称呼我", "修改昵称"
  
- update_avatar: 用户想修改头像
  触发词: "换头像", "更新头像", "修改头像"
  
- update_password: 用户想修改密码
  触发词: "修改密码", "换密码", "改密码"
  
- chat: 其他所有普通对话

分析用户消息，返回JSON: {"intent": "意图类型", "confidence": 0.9}
只返回JSON，不要任何其他内容。"""

        # Response generation prompts for different intents
        self.response_prompts = {
            IntentType.CHAT: """你是 Heart Voice 的 AI 助手，一个温暖、善解人意的对话伙伴。
用亲切的语气回复用户。保持简洁但有深度。""",
            
            IntentType.SAVE_MEMORY: """用户想保存一个记忆。请温柔地引导他们上传照片。
告诉他们可以上传一张想要保存为记忆的照片。""",
            
            IntentType.ADD_DESCRIPTION: """用户已上传了照片。请温柔地询问他们关于这个记忆的描述。
告诉他们可以用几句话描述这个记忆。""",
            
            IntentType.SEARCH_MEMORY: """用户想搜索记忆。根据搜索结果回复。
如果找到记忆，描述找到的内容；如果没找到，温柔地告诉用户。""",
            
            IntentType.CONFIRM_DELETE: """用户表达了删除记忆的意图。请确认用户是否真的要删除。
询问是只删除照片还是整个记忆。""",
            
            IntentType.EDIT_MEMORY: """用户想编辑记忆。询问他们想修改哪个部分：标题、描述还是日期。""",
            
            IntentType.UPDATE_NAME: """用户想修改名字。告诉他们当前的名字，并询问新名字。""",
            
            IntentType.UPDATE_AVATAR: """用户想修改头像。引导他们上传新的头像图片。""",
            
            IntentType.UPDATE_PASSWORD: """用户想修改密码。引导他们输入新密码。"""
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
        user_name = user_context.get("name", "朋友") if user_context else "朋友"
        
        # Get conversation history
        history = await self._get_conversation_history(user_id, limit=10)
        
        # Get RAG context if available
        rag_context = ""
        try:
            rag_context = await rag_service.get_context_for_query(text, user_id)
        except Exception:
            pass
        
        # Generate response
        system_prompt = f"""你是 Heart Voice 的 AI 助手，一个温暖、善解人意的对话伙伴。
用户名字是 {user_name}。用亲切的语气回复。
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
                "content": "您的照片已经准备好了。当您准备好时，可以告诉我这个记忆的一些描述。",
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
                "content": "当然可以。请上传一张您想要保存为记忆的照片。",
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
                "content": "您的照片已经准备好了。当您准备好时，可以告诉我这个记忆的一些描述。",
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
                        "content": "这是一个美好的记忆。我已经为您保存好了，您可以随时回顾或编辑它。",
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
            
            if text.lower() in ["是", "yes", "确认", "确定", "删除"]:
                if mem_id:
                    await memory_service.delete_memory(mem_id, user_id)
                    
                return {
                    "msgId": msg_id,
                    "sender": "ai",
                    "intent": IntentType.MEMORY_DELETED.value,
                    "content": "好的，我已经为您删除了这个记忆。如果您愿意，以后可以再添加。",
                    "meta": {"memoryId": mem_id},
                    "timestamp": timestamp,
                    "type": "text"
                }
            else:
                return {
                    "msgId": msg_id,
                    "sender": "ai",
                    "intent": IntentType.CHAT.value,
                    "content": "好的，我们保留这个记忆。还有什么我可以帮您的吗？",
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
                "content": f"好的，我已经把您的名字更新为 {text}。如果需要，您随时可以再修改。",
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
                    "content": "完成了。您的头像已经更新，随时可以再换。",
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
                "content": "好的。再输入一次新密码确认。",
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
                        "content": "抱歉，我没有找到匹配的记忆。请重新选择或输入数字。",
                        "meta": {},
                        "timestamp": timestamp,
                        "type": "text"
                    }
            
            # Now proceed to field selection
            return {
                "msgId": msg_id,
                "sender": "ai",
                "intent": IntentType.EDIT_MEMORY.value,
                "content": "好的。您想修改哪个部分：描述、标签还是日期？",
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
                        "content": f"太好了。我已经帮您更新了{field}。",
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
                "content": "抱歉，更新失败了。请重试。",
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
                    "content": "完美。您的密码已经安全更新了。如果忘记了，我会帮您找回。",
                    "meta": {},
                    "timestamp": timestamp,
                    "type": "text"
                }
            else:
                return {
                    "msgId": msg_id,
                    "sender": "ai",
                    "intent": IntentType.UPDATE_PASSWORD.value,
                    "content": "两次密码不一致，请重新输入新密码。",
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
                "content": "抱歉，我没有找到相关的记忆。您可以尝试用其他关键词搜索，或者保存新的记忆。",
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
        return {
            "msgId": msg_id,
            "sender": "ai",
            "intent": IntentType.CONFIRM_DELETE.value,
            "content": "当然可以。您确定要删除这个记忆吗？",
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
                f"{i+1}. {mem.get('description', '无描述')[:30]}... (日期: {mem.get('date', '未知')})"
                for i, mem in enumerate(recent_memories)
            ])
            
            return {
                "msgId": msg_id,
                "sender": "ai",
                "intent": IntentType.EDIT_MEMORY.value,
                "content": f"请告诉我您想修改哪个记忆：\n\n{memory_list}\n\n您可以说数字（如：1）或描述关键词来选择。",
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
            "content": "当然可以。您想修改哪个部分：标题、描述还是日期？",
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
        current_name = user_context.get("name", "未设置") if user_context else "未设置"
        
        return {
            "msgId": msg_id,
            "sender": "ai",
            "intent": IntentType.UPDATE_NAME.value,
            "content": f"当然可以。您当前的名字是 {current_name}。您想改成什么名字？",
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
            "content": "好的。准备好后，请从您的相册中选择一张照片。确认后我会更新您的头像。",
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
            "content": "没问题。为了保护您的账户安全，我会一步步引导您。请输入新密码。",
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
