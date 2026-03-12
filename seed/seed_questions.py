import asyncio
from datetime import datetime, timezone
from motor.motor_asyncio import AsyncIOMotorClient

import sys
import os

# Runtime import support for standalone execution
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.config import settings

def build_option(key: str, text: str) -> dict:
    return {"key": key, "text": text}

def create_question(question_id: str, prompt: str, options: list, correct: str, difficulty: float, topic: str, tags: list):
    return {
        "question_id": question_id,
        "prompt": prompt,
        "options": options,
        "correct_answer": correct,
        "difficulty": difficulty,
        "topic": topic,
        "tags": tags,
        "created_at": datetime.now(timezone.utc)
    }

SEED_DATA = [
    create_question(
        question_id="ALG_001",
        prompt="If x + 2y = 10 and 3x - y = 9, what is the value of x?",
        options=[
            build_option("A", "2"),
            build_option("B", "3"),
            build_option("C", "4"),
            build_option("D", "5"),
            build_option("E", "6")
        ],
        correct="C",
        difficulty=0.25,
        topic="Algebra",
        tags=["System of Equations", "Linear Math"]
    ),
    create_question(
        question_id="ARI_001",
        prompt="Which of the following numbers is both a perfect square and a perfect cube?",
        options=[
            build_option("A", "16"),
            build_option("B", "27"),
            build_option("C", "64"),
            build_option("D", "81"),
            build_option("E", "125")
        ],
        correct="C",
        difficulty=0.35,
        topic="Arithmetic",
        tags=["Number Properties", "Exponents"]
    ),
    create_question(
        question_id="VOC_001",
        prompt="Select the word that best completes the sentence: The committee's stance on the new policy was surprisingly __________, offering little room for debate or compromise.",
        options=[
            build_option("A", "ambiguous"),
            build_option("B", "intransigent"),
            build_option("C", "conciliatory"),
            build_option("D", "equivocal"),
            build_option("E", "malleable")
        ],
        correct="B",
        difficulty=0.40,
        topic="Vocabulary",
        tags=["Sentence Equivalence", "Context Clues"]
    ),
    create_question(
        question_id="LOG_001",
        prompt="If all bloops are razzies and no razzies are flubbers, which of the following must be true?",
        options=[
            build_option("A", "Some bloops are flubbers."),
            build_option("B", "No bloops are flubbers."),
            build_option("C", "All flubbers are bloops."),
            build_option("D", "Some razzies are bloops."),
            build_option("E", "All flubbers are not bloops.")
        ],
        correct="B",
        difficulty=0.55,
        topic="Logic",
        tags=["Deductive Reasoning", "Syllogisms"]
    ),
    create_question(
        question_id="ARI_002",
        prompt="A train travels at 60 mph for 2 hours, then increases its speed to 80 mph for the next 3 hours. What is its average speed for the entire journey?",
        options=[
            build_option("A", "70 mph"),
            build_option("B", "72 mph"),
            build_option("C", "74 mph"),
            build_option("D", "75 mph"),
            build_option("E", "76 mph")
        ],
        correct="B",
        difficulty=0.65,
        topic="Arithmetic",
        tags=["Rates", "Average Speed"]
    ),
    create_question(
        question_id="ALG_002",
        prompt="In the xy-plane, a circle has its center at (0, 0). The point (3, 4) lies on the circle. Which of the following points also lies on the circle?",
        options=[
            build_option("A", "(-4, 3)"),
            build_option("B", "(3, -3)"),
            build_option("C", "(5, 2)"),
            build_option("D", "(0, 6)"),
            build_option("E", "(-4, 5)")
        ],
        correct="A",
        difficulty=0.70,
        topic="Algebra",
        tags=["Coordinate Geometry", "Circles"]
    ),
    create_question(
        question_id="VOC_002",
        prompt="For his latest philosophical treatise, the author eschewed the verbose style typical of his earlier publications, opting instead for a distinctly __________ prose.",
        options=[
            build_option("A", "florid"),
            build_option("B", "pedantic"),
            build_option("C", "pithy"),
            build_option("D", "circuitous"),
            build_option("E", "loquacious")
        ],
        correct="C",
        difficulty=0.75,
        topic="Vocabulary",
        tags=["Text Completion", "Contrast"]
    ),
    create_question(
        question_id="ARI_003",
        prompt="A company requires all passwords to be exactly 4 characters long, restricted to uppercase letters. How many passwords can be formed if no letter may be repeated?",
        options=[
            build_option("A", "358,800"),
            build_option("B", "456,976"),
            build_option("C", "14,150"),
            build_option("D", "300,000"),
            build_option("E", "405,000")
        ],
        correct="A",
        difficulty=0.85,
        topic="Arithmetic",
        tags=["Combinatorics", "Permutations"]
    ),
    create_question(
        question_id="ALG_003",
        prompt="Given that f(x) = x^2 - 4x + k has exactly one real root, what is the value of k?",
        options=[
            build_option("A", "-4"),
            build_option("B", "0"),
            build_option("C", "2"),
            build_option("D", "4"),
            build_option("E", "8")
        ],
        correct="D",
        difficulty=0.90,
        topic="Algebra",
        tags=["Quadratics", "Roots"]
    ),
    create_question(
        question_id="LOG_002",
        prompt="If event A and event B are mutually exclusive, and P(A) = 0.4 while P(A or B) = 0.7, what is P(B)?",
        options=[
            build_option("A", "0.28"),
            build_option("B", "0.3"),
            build_option("C", "0.4"),
            build_option("D", "0.5"),
            build_option("E", "0.6")
        ],
        correct="B",
        difficulty=0.95,
        topic="Logic",
        tags=["Probability", "Mutually Exclusive"]
    )
]

async def seed_database():
    print("Initiating seed process...")
    client = AsyncIOMotorClient(settings.mongodb_uri)
    db = client[settings.mongodb_db_name]
    collection = db["questions"]
    
    # Safely clear existing test bank to ensure fresh ladder
    await collection.delete_many({})
    
    # Configure production indexes
    from pymongo import ASCENDING
    await collection.create_index([("difficulty", ASCENDING), ("topic", ASCENDING)])
    await collection.create_index([("question_id", ASCENDING)], unique=True)
    
    result = await collection.insert_many(SEED_DATA)
    print(f"Successfully seeded {len(result.inserted_ids)} calibrated GRE items into {settings.mongodb_db_name}.questions")
    client.close()

if __name__ == "__main__":
    asyncio.run(seed_database())
