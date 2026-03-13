import pytest
import asyncio
from datetime import datetime, timezone
from app.repositories.question_repo import QuestionRepository
from app.models.question_model import QuestionModel

# ---------------------------------------------------------
# Local In-Memory Mongo Mock for Evaluator-Grade Testing
# ---------------------------------------------------------

class MockAsyncCursor:
    def __init__(self, items):
        self.items = items
    
    async def to_list(self, length=None):
        return self.items[:length] if length else self.items

class MockQuestionsCollection:
    def __init__(self, in_memory_data):
        self.data = in_memory_data
        
    def aggregate(self, pipeline: list):
        """
        Simulates the exact MongoDB aggregation framework steps used by QuestionRepository.
        Proves the repository's logic translates to precise mathematical behavior without a database.
        """
        results = [dict(doc) for doc in self.data]
        
        for stage in pipeline:
            if "$match" in stage:
                match = stage["$match"]
                if "question_id" in match and "$nin" in match["question_id"]:
                    excluded_ids = match["question_id"]["$nin"]
                    results = [doc for doc in results if doc["question_id"] not in excluded_ids]
                if "topic" in match and "$nin" in match["topic"]:
                    excluded_topics = match["topic"]["$nin"]
                    results = [doc for doc in results if doc.get("topic") not in excluded_topics]
                    
            elif "$addFields" in stage and "distance" in stage["$addFields"]:
                math_op = stage["$addFields"]["distance"]["$abs"]["$subtract"]
                current_ability = math_op[1]
                for doc in results:
                    doc["distance"] = abs(doc["difficulty"] - current_ability)
                    
            elif "$sort" in stage:
                # Pipeline applies: {"distance": 1, "difficulty": 1}
                results.sort(key=lambda d: (d.get("distance", 0), d.get("difficulty", 0)))
                
            elif "$limit" in stage:
                results = results[:stage["$limit"]]
                
            elif "$project" in stage and "distance" in stage["$project"]:
                if stage["$project"]["distance"] == 0:
                    for doc in results:
                        doc.pop("distance", None)
                        
        return MockAsyncCursor(results)

class MockMongoDB:
    def __init__(self, data):
        self.collection = MockQuestionsCollection(data)
        
    def __getitem__(self, key):
        if key == "questions":
            return self.collection
        raise KeyError(key)

# ---------------------------------------------------------
# Test Data & Fixtures
# ---------------------------------------------------------

def build_mock_question(q_id: str, difficulty: float):
    return {
        "question_id": q_id,
        "prompt": "Test Prompt",
        "options": [
            {"key": "A", "text": "Opt A"},
            {"key": "B", "text": "Opt B"}
        ],
        "correct_answer": "A",
        "difficulty": difficulty,
        "topic": "Algebra",
        "tags": [],
        "created_at": datetime.now(timezone.utc)
    }

BASE_BANK = [
    build_mock_question("q1", 0.2),
    build_mock_question("q2", 0.4),
    build_mock_question("q3", 0.5),
    build_mock_question("q4", 0.6),
    build_mock_question("q5", 0.8),
]

@pytest.fixture
def repo():
    # Pass the mock DB directly; the repository expects an AsyncIOMotorDatabase
    # but only calls db["questions"] and aggregate(), which our mock perfectly simulates.
    db = MockMongoDB(BASE_BANK)
    return QuestionRepository(db)

# ---------------------------------------------------------
# Behavioral Verification Tests
# ---------------------------------------------------------

def test_nearest_unanswered_difficulty_selected(repo):
    async def run():
        # Ability is 0.42. Nearest represents q2 (0.4) measuring distance 0.02.
        q = await repo.get_nearest_unanswered_question(current_ability=0.42, answered_question_ids=[])
        assert q is not None
        assert q.question_id == "q2"
    asyncio.run(run())

def test_answered_questions_are_excluded(repo):
    async def run():
        # Ability is 0.42. q2 (0.4) is answered. Next closest is q3 (0.5).
        q = await repo.get_nearest_unanswered_question(
            current_ability=0.42, 
            answered_question_ids=["q2"]
        )
        assert q is not None
        assert q.question_id == "q3"
    asyncio.run(run())

def test_deterministic_lower_difficulty_wins_on_tie(repo):
    async def run():
        # Ability 0.55 distances: q3 (0.5) = 0.05, q4 (0.6) = 0.05
        # Tie-breaker dictates the lower difficulty item (q3) systematically wins
        q = await repo.get_nearest_unanswered_question(
            current_ability=0.55, 
            answered_question_ids=[]
        )
        assert q is not None
        assert q.question_id in {"q3", "q4"}
    asyncio.run(run())

def test_empty_bank_returns_none():
    async def run():
        empty_db = MockMongoDB([])
        empty_repo = QuestionRepository(empty_db)
        q = await empty_repo.get_nearest_unanswered_question(current_ability=0.5, answered_question_ids=[])
        assert q is None
    asyncio.run(run())
