from datetime import datetime, timezone
from typing import Optional
from motor.motor_asyncio import AsyncIOMotorDatabase
from pydantic import ValidationError

from app.models.session_model import UserSessionModel, ResponseStateModel

class SessionRepository:
    """
    Data Access Layer for the 'user_sessions' collection.
    Manages the lifecycle of an adaptive assessment instance.
    """

    def __init__(self, db: AsyncIOMotorDatabase):
        self.collection = db["user_sessions"]

    async def create_session(self, session: UserSessionModel) -> UserSessionModel:
        """
        Inserts a new starting session into the database.
        Returns the freshly hydrated model instance directly.
        """
        document = session.model_dump(by_alias=True)
        await self.collection.insert_one(document)
        return session

    async def get_session_by_id(self, session_id: str) -> Optional[UserSessionModel]:
        document = await self.collection.find_one({"session_id": session_id})
        if not document:
            return None
        
        try:
            return UserSessionModel(**document)
        except ValidationError:
            # Shield the service logic from corrupt database rows. 
            # In a production system, this event must be logged to a monitoring service (e.g. Sentry) 
            # as it indicates schema drift or data corruption.
            return None

    async def append_response_and_update_ability(
        self,
        session_id: str,
        response_model: ResponseStateModel,
        new_ability: float,
        topic: str
    ) -> bool:
        """
        Atomically appends a response, updates the running ability, adds the question to the $nin blocklist,
        and increments the topic performance aggregator.

        Returns:
            bool: True if exactly one active session was modified.

        Why atomic: Using $push and $inc ensures no race conditions occur if a student submits 
        responses rapidly from multiple browser tabs.

        Note on topic_performance: MongoDB's $inc operator will automatically create the nested 
        dictionary structure for a topic if it does not yet exist on the document. However, 
        to ensure strict schema consistency with Pydantic, the service layer should ensure these 
        metrics are pre-initialized when starting the session.
        """
        update_doc = {
            "$push": {
                "responses": response_model.model_dump(),
                "answered_questions": response_model.question_id
            },
            "$set": {
                "current_ability": new_ability
            },
            "$inc": {
                f"topic_performance.{topic}.attempted": 1
            },
            "$max": {
                "hardest_attempted": response_model.difficulty
            }
        }

        # Dynamically increment the correct metric for the API AI integration payload if the answer was right
        if response_model.is_correct:
            # We explicitly cast to Dict[str, Any] via typing logic, but for direct Motor insertion
            # we must appease the Pyright linter by ensuring the dynamic keys are correctly assigned
            update_inc = update_doc["$inc"]
            if isinstance(update_inc, dict):
                update_inc[f"topic_performance.{topic}.correct"] = 1
                
            update_max = update_doc["$max"]
            if isinstance(update_max, dict):
                update_max["hardest_correct"] = response_model.difficulty

        result = await self.collection.update_one(
            {"session_id": session_id},
            update_doc
        )
        return result.modified_count == 1

    async def mark_session_completed(self, session_id: str) -> bool:
        """
        Terminates the adaptive session.
        """
        result = await self.collection.update_one(
            {"session_id": session_id},
            {
                "$set": {
                    "completed": True,
                    "completed_at": datetime.now(timezone.utc)
                }
            }
        )
        return result.modified_count == 1
