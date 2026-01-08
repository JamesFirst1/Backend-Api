from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase, AsyncIOMotorGridFSBucket
from typing import Optional
from app.core.config import settings

class Database:
    """MongoDB database connection manager."""
    
    client: Optional[AsyncIOMotorClient] = None
    db: Optional[AsyncIOMotorDatabase] = None
    fs: Optional[AsyncIOMotorGridFSBucket] = None  # GridFS for file storage
    
    async def connect(self):
        """Establish connection to MongoDB."""
        self.client = AsyncIOMotorClient(settings.mongodb_url)
        self.db = self.client[settings.mongodb_database]
        self.fs = AsyncIOMotorGridFSBucket(self.db)  # Initialize GridFS
        
        # Create indexes
        await self._create_indexes()
        print(f"Connected to MongoDB: {settings.mongodb_database}")
    
    async def disconnect(self):
        """Close MongoDB connection."""
        if self.client:
            self.client.close()
            print("Disconnected from MongoDB")
    
    async def _create_indexes(self):
        """Create necessary indexes for collections."""
        # Users collection indexes
        await self.db.users.create_index("username", unique=True)
        
        # Messages collection indexes
        await self.db.messages.create_index("conversation_id")
        await self.db.messages.create_index("user_id")
        await self.db.messages.create_index("created_at")
        
        # Conversations collection indexes
        await self.db.conversations.create_index("user_id")
        await self.db.conversations.create_index("created_at")
        
        # Documents collection indexes (for RAG)
        await self.db.documents.create_index("user_id")
        await self.db.documents.create_index("created_at")
    
    def get_collection(self, collection_name: str):
        """Get a collection from the database."""
        return self.db[collection_name]


# Global database instance
database = Database()


async def get_database() -> AsyncIOMotorDatabase:
    """Dependency to get database instance."""
    return database.db
