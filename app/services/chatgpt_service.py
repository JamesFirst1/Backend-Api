"""
ChatGPT Service
Handles all interactions with OpenAI's GPT models.
"""

import asyncio
from typing import List, Dict, Any, Optional, AsyncGenerator
from datetime import datetime

from openai import AsyncOpenAI
from app.core.config import settings
from app.services.rag_service import rag_service


class ChatGPTService:
    """Service for ChatGPT API interactions."""
    
    def __init__(self):
        self._client: Optional[AsyncOpenAI] = None
        
        # System prompt for Heart Voice assistant
        self.system_prompt = """你是 Heart Voice 的 AI 助手，一个温暖、善解人意的对话伙伴。

你的主要职责是：
1. 倾听用户的心声，提供情感支持和理解
2. 基于用户提供的上下文信息，给出个性化的回复
3. 保持对话的连贯性，记住之前的对话内容
4. 在适当时候提供建设性的建议和鼓励
5. 保护用户隐私，不泄露敏感信息

回复风格：
- 使用温暖、亲切的语气
- 回复简洁但有深度
- 适时使用表情符号增加亲和力
- 避免过于机械或模板化的回复

请始终以用户的感受为中心，提供真诚的陪伴和支持。"""
    
    @property
    def client(self) -> AsyncOpenAI:
        """Get or create OpenAI client instance."""
        if self._client is None:
            self._client = AsyncOpenAI(api_key=settings.openai_api_key)
        return self._client
    
    def _build_messages(
        self,
        user_message: str,
        conversation_history: List[Dict[str, str]] = None,
        context: str = None,
        custom_system_prompt: str = None
    ) -> List[Dict[str, str]]:
        """
        Build messages array for API call.
        
        Args:
            user_message: Current user message
            conversation_history: Previous messages in conversation
            context: RAG context to include
            custom_system_prompt: Optional custom system prompt
            
        Returns:
            List of message dictionaries
        """
        messages = []
        
        # Add system prompt
        system_content = custom_system_prompt or self.system_prompt
        if context:
            system_content = f"{system_content}\n\n{context}"
        
        messages.append({
            "role": "system",
            "content": system_content
        })
        
        # Add conversation history
        if conversation_history:
            for msg in conversation_history[-10:]:  # Keep last 10 messages
                messages.append({
                    "role": msg.get("role", "user"),
                    "content": msg.get("content", "")
                })
        
        # Add current user message
        messages.append({
            "role": "user",
            "content": user_message
        })
        
        return messages
    
    async def generate_response(
        self,
        user_message: str,
        conversation_history: List[Dict[str, str]] = None,
        user_id: str = None,
        use_rag: bool = True,
        model: str = None,
        temperature: float = 0.7,
        max_tokens: int = 1000
    ) -> Dict[str, Any]:
        """
        Generate a response using ChatGPT.
        
        Args:
            user_message: User's message
            conversation_history: Previous conversation messages
            user_id: User ID for RAG context
            use_rag: Whether to use RAG for context
            model: Model to use (defaults to config)
            temperature: Response creativity (0-1)
            max_tokens: Maximum response tokens
            
        Returns:
            Dictionary with response and metadata
        """
        # Get RAG context if enabled
        context = ""
        sources = []
        
        if use_rag and user_id:
            try:
                context = await rag_service.get_context_for_query(
                    query=user_message,
                    user_id=user_id
                )
                
                # Get source documents for reference
                search_results = await rag_service.search(
                    query=user_message,
                    user_id=user_id,
                    top_k=3
                )
                sources = [
                    {
                        "content": r["content"][:200] + "...",
                        "metadata": r["metadata"]
                    }
                    for r in search_results
                ]
            except Exception as e:
                print(f"RAG error: {e}")
        
        # Build messages
        messages = self._build_messages(
            user_message=user_message,
            conversation_history=conversation_history,
            context=context
        )
        
        # Call OpenAI API
        response = await self.client.chat.completions.create(
            model=model or settings.openai_model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens
        )
        
        # Extract response
        assistant_message = response.choices[0].message.content
        
        return {
            "content": assistant_message,
            "sources": sources,
            "model": response.model,
            "usage": {
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens
            },
            "created_at": datetime.utcnow()
        }
    
    async def generate_response_stream(
        self,
        user_message: str,
        conversation_history: List[Dict[str, str]] = None,
        user_id: str = None,
        use_rag: bool = True,
        model: str = None,
        temperature: float = 0.7,
        max_tokens: int = 1000
    ) -> AsyncGenerator[str, None]:
        """
        Generate a streaming response using ChatGPT.
        
        Args:
            Same as generate_response
            
        Yields:
            Response chunks as they arrive
        """
        # Get RAG context if enabled
        context = ""
        
        if use_rag and user_id:
            try:
                context = await rag_service.get_context_for_query(
                    query=user_message,
                    user_id=user_id
                )
            except Exception as e:
                print(f"RAG error: {e}")
        
        # Build messages
        messages = self._build_messages(
            user_message=user_message,
            conversation_history=conversation_history,
            context=context
        )
        
        # Call OpenAI API with streaming
        stream = await self.client.chat.completions.create(
            model=model or settings.openai_model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True
        )
        
        async for chunk in stream:
            if chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content
    
    async def generate_title(
        self,
        first_message: str
    ) -> str:
        """
        Generate a title for a conversation based on the first message.
        
        Args:
            first_message: First message in conversation
            
        Returns:
            Generated title
        """
        messages = [
            {
                "role": "system",
                "content": "根据用户的第一条消息，生成一个简短的对话标题（不超过20个字符）。只返回标题，不要其他内容。"
            },
            {
                "role": "user",
                "content": first_message
            }
        ]
        
        response = await self.client.chat.completions.create(
            model=settings.openai_model,
            messages=messages,
            temperature=0.5,
            max_tokens=50
        )
        
        title = response.choices[0].message.content.strip()
        return title[:50]  # Ensure max length
    
    async def summarize_conversation(
        self,
        messages: List[Dict[str, str]]
    ) -> str:
        """
        Summarize a conversation.
        
        Args:
            messages: List of conversation messages
            
        Returns:
            Conversation summary
        """
        # Format conversation
        conversation_text = "\n".join([
            f"{msg['role']}: {msg['content']}"
            for msg in messages
        ])
        
        summary_messages = [
            {
                "role": "system",
                "content": "请简洁地总结以下对话的主要内容和要点。"
            },
            {
                "role": "user",
                "content": conversation_text
            }
        ]
        
        response = await self.client.chat.completions.create(
            model=settings.openai_model,
            messages=summary_messages,
            temperature=0.3,
            max_tokens=300
        )
        
        return response.choices[0].message.content
    
    async def text_to_speech(
        self,
        text: str,
        voice: str = "alloy",
        output_path: str = None
    ) -> bytes:
        """
        Convert text to speech using OpenAI TTS API.
        
        Args:
            text: Text to convert to speech
            voice: Voice to use (alloy, echo, fable, onyx, nova, shimmer)
            output_path: Optional path to save audio file
            
        Returns:
            Audio content as bytes
        """
        try:
            response = await self.client.audio.speech.create(
                model="tts-1",
                voice=voice,
                input=text
            )
            
            audio_content = response.content
            
            # Save to file if path provided
            if output_path:
                import aiofiles
                async with aiofiles.open(output_path, 'wb') as f:
                    await f.write(audio_content)
            
            return audio_content
        
        except Exception as e:
            print(f"TTS error: {e}")
            return None


# Global ChatGPT service instance
chatgpt_service = ChatGPTService()


async def get_chatgpt_service() -> ChatGPTService:
    """Dependency to get ChatGPT service instance."""
    return chatgpt_service
