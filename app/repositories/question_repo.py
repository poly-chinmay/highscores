from typing import List, Optional
from motor.motor_asyncio import AsyncIOMotorDatabase
from app.models.question_model import QuestionModel

class QuestionRepository:
    """
    Data Access Layer for the 'questions' collection.
    Handles all PyMongo/Motor operations specifically bridging the database.
    """

    def __init__(self, db: AsyncIOMotorDatabase):
        self.collection = db["questions"]

    async def get_nearest_unanswered_question(
        self,
        current_ability: float,
        answered_question_ids: List[str],
        excluded_topics: Optional[List[str]] = None
    ) -> Optional[QuestionModel]:
        """
        Locates the unattempted question with a difficulty closest to the student's current θ.

        Why this runs DB-side (Aggregation Framework):
        Fetching thousands of documents across a network boundary to sort by `min(|b - θ|)` in memory
        is a fatal bottleneck. We offload the `$abs` difference calculation to Python's Motor aggregation,
        allowing the C++ storage engine to execute the sort and return a limit of 1.
        """
        
        # Base filter: Exclude already seen items
        match_stage = {
            "question_id": {"$nin": answered_question_ids}
        }

        # The Content Balancing Rejection Rule (e.g., "avoid same topic 3 times")
        if excluded_topics:
            match_stage["topic"] = {"$nin": excluded_topics}

        pipeline = [
            {"$match": match_stage},
            # Calculate the absolute distance between the item's difficulty 'b' and student's 'θ'
            {"$addFields": {
                "distance": {"$abs": {"$subtract": ["$difficulty", current_ability]}}
            }},
            # Sort ascending by distance (closest neighbor wins). 
            # Tie-breaker: sort by difficulty ascending to ensure mathematically deterministic behavior.
            {"$sort": {"distance": 1, "difficulty": 1}},
            {"$limit": 1},
            # Strip the dynamically added sorting field before returning to Python
            {"$project": {"distance": 0}}
        ]

        cursor = self.collection.aggregate(pipeline)
        result = await cursor.to_list(length=1)

        if not result:
            return None
        
        return QuestionModel(**result[0])

    async def get_question_by_id(self, question_id: str) -> Optional[QuestionModel]:
        document = await self.collection.find_one({"question_id": question_id})
        if document:
            return QuestionModel(**document)
        return None
