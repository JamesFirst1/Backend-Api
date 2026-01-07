"""
Chat API tests.
"""

import pytest
from httpx import AsyncClient
from unittest.mock import patch, AsyncMock


class TestChat:
    """Test chat endpoints."""
    
    @pytest.mark.asyncio
    async def test_send_message_creates_conversation(self, authenticated_client: AsyncClient):
        """Test that sending a message creates a new conversation."""
        # Mock ChatGPT service
        with patch('app.api.chat.chatgpt_service') as mock_service:
            mock_service.generate_response = AsyncMock(return_value={
                "content": "Hello! How can I help you?",
                "sources": [],
                "model": "gpt-4-turbo-preview",
                "usage": {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20}
            })
            mock_service.generate_title = AsyncMock(return_value="Greeting")
            
            response = await authenticated_client.post(
                "/api/v1/chat/",
                json={"message": "Hello!", "use_rag": False}
            )
            
            assert response.status_code == 200
            data = response.json()
            assert "conversation_id" in data
            assert "message" in data
            assert data["message"] == "Hello! How can I help you?"
    
    @pytest.mark.asyncio
    async def test_send_message_to_existing_conversation(self, authenticated_client: AsyncClient):
        """Test sending a message to an existing conversation."""
        # Mock ChatGPT service
        with patch('app.api.chat.chatgpt_service') as mock_service:
            mock_service.generate_response = AsyncMock(return_value={
                "content": "Response 1",
                "sources": [],
                "model": "gpt-4-turbo-preview",
                "usage": {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20}
            })
            mock_service.generate_title = AsyncMock(return_value="Test")
            
            # Create conversation
            response1 = await authenticated_client.post(
                "/api/v1/chat/",
                json={"message": "First message", "use_rag": False}
            )
            conversation_id = response1.json()["conversation_id"]
            
            # Send another message
            mock_service.generate_response = AsyncMock(return_value={
                "content": "Response 2",
                "sources": [],
                "model": "gpt-4-turbo-preview",
                "usage": {"prompt_tokens": 20, "completion_tokens": 10, "total_tokens": 30}
            })
            
            response2 = await authenticated_client.post(
                "/api/v1/chat/",
                json={
                    "message": "Second message",
                    "conversation_id": conversation_id,
                    "use_rag": False
                }
            )
            
            assert response2.status_code == 200
            assert response2.json()["conversation_id"] == conversation_id


class TestConversations:
    """Test conversation management endpoints."""
    
    @pytest.mark.asyncio
    async def test_list_conversations_empty(self, authenticated_client: AsyncClient):
        """Test listing conversations when empty."""
        response = await authenticated_client.get("/api/v1/chat/conversations")
        
        assert response.status_code == 200
        assert response.json() == []
    
    @pytest.mark.asyncio
    async def test_list_conversations(self, authenticated_client: AsyncClient):
        """Test listing conversations."""
        # Create a conversation
        with patch('app.api.chat.chatgpt_service') as mock_service:
            mock_service.generate_response = AsyncMock(return_value={
                "content": "Hello!",
                "sources": [],
                "model": "gpt-4-turbo-preview",
                "usage": {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20}
            })
            mock_service.generate_title = AsyncMock(return_value="Test Conversation")
            
            await authenticated_client.post(
                "/api/v1/chat/",
                json={"message": "Test", "use_rag": False}
            )
        
        # List conversations
        response = await authenticated_client.get("/api/v1/chat/conversations")
        
        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 1
    
    @pytest.mark.asyncio
    async def test_get_conversation_not_found(self, authenticated_client: AsyncClient):
        """Test getting a non-existent conversation."""
        response = await authenticated_client.get(
            "/api/v1/chat/conversations/000000000000000000000000"
        )
        
        assert response.status_code == 404
    
    @pytest.mark.asyncio
    async def test_delete_conversation(self, authenticated_client: AsyncClient):
        """Test deleting a conversation."""
        # Create a conversation
        with patch('app.api.chat.chatgpt_service') as mock_service:
            mock_service.generate_response = AsyncMock(return_value={
                "content": "Hello!",
                "sources": [],
                "model": "gpt-4-turbo-preview",
                "usage": {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20}
            })
            mock_service.generate_title = AsyncMock(return_value="To Delete")
            
            response = await authenticated_client.post(
                "/api/v1/chat/",
                json={"message": "Delete me", "use_rag": False}
            )
            conversation_id = response.json()["conversation_id"]
        
        # Delete conversation
        response = await authenticated_client.delete(
            f"/api/v1/chat/conversations/{conversation_id}"
        )
        
        assert response.status_code == 200
        
        # Verify deleted
        response = await authenticated_client.get(
            f"/api/v1/chat/conversations/{conversation_id}"
        )
        assert response.status_code == 404
