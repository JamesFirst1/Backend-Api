"""
Test fixtures and configuration.
"""

import pytest
import asyncio
from typing import AsyncGenerator, Generator
from httpx import AsyncClient
from motor.motor_asyncio import AsyncIOMotorClient

from app.main import app
from app.core.database import database
from app.core.security import create_access_token


# Test database configuration
TEST_MONGODB_URL = "mongodb://localhost:27017"
TEST_MONGODB_DATABASE = "heart_voice_test"


@pytest.fixture(scope="session")
def event_loop() -> Generator:
    """Create event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="function")
async def test_db():
    """Setup and teardown test database."""
    # Connect to test database
    client = AsyncIOMotorClient(TEST_MONGODB_URL)
    db = client[TEST_MONGODB_DATABASE]
    database.client = client
    database.db = db
    
    yield db
    
    # Cleanup: drop test database
    await client.drop_database(TEST_MONGODB_DATABASE)
    client.close()


@pytest.fixture(scope="function")
async def client(test_db) -> AsyncGenerator:
    """Create async test client."""
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac


@pytest.fixture
def test_user_data():
    """Test user data."""
    return {
        "email": "test@example.com",
        "username": "testuser",
        "password": "testpassword123",
        "full_name": "Test User"
    }


@pytest.fixture
async def authenticated_client(client, test_db, test_user_data) -> AsyncGenerator:
    """Create authenticated test client."""
    # Register user
    response = await client.post("/api/v1/auth/register", json=test_user_data)
    assert response.status_code == 201
    
    # Login
    login_data = {
        "email": test_user_data["email"],
        "password": test_user_data["password"]
    }
    response = await client.post("/api/v1/auth/login", json=login_data)
    assert response.status_code == 200
    
    token = response.json()["access_token"]
    
    # Create client with auth header
    async with AsyncClient(
        app=app,
        base_url="http://test",
        headers={"Authorization": f"Bearer {token}"}
    ) as ac:
        yield ac
