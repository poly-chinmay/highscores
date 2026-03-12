from fastapi import Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.database import get_database
from app.repositories.session_repo import SessionRepository
from app.repositories.question_repo import QuestionRepository
from app.services.adaptive import AdaptiveEngine
from app.services.session_manager import SessionManagerService

def get_session_manager(db: AsyncIOMotorDatabase = Depends(get_database)) -> SessionManagerService:
    """Dependency injection factory for the core orchestrator."""
    return SessionManagerService(
        session_repo=SessionRepository(db),
        question_repo=QuestionRepository(db),
        adaptive_engine=AdaptiveEngine()
    )
