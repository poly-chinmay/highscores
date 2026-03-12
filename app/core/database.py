from typing import Optional
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.core.config import settings

class DatabaseState:
    """
    Singleton connection manager for MongoDB.
    """
    client: Optional[AsyncIOMotorClient] = None
    db: Optional[AsyncIOMotorDatabase] = None

db_state = DatabaseState()

async def connect_to_mongo() -> None:
    db_state.client = AsyncIOMotorClient(settings.mongodb_uri)
    db_state.db = db_state.client[settings.mongodb_db_name]

async def close_mongo_connection() -> None:
    if db_state.client:
        db_state.client.close()

def get_database() -> AsyncIOMotorDatabase:
    """
    FastAPI dependency injection provider.
    """
    return db_state.db
