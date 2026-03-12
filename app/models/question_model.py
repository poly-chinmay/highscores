from datetime import datetime, timezone
from typing import List, Literal
from pydantic import BaseModel, Field


class OptionModel(BaseModel):
    key: Literal["A", "B", "C", "D", "E"] = Field(..., description="Option identifier")
    text: str = Field(..., description="Option text")


class QuestionModel(BaseModel):
    question_id: str = Field(..., description="Unique UUID for the question")
    prompt: str = Field(..., description="Question statement")
    options: List[OptionModel] = Field(..., description="Available answer choices")
    correct_answer: Literal["A", "B", "C", "D", "E"] = Field(..., description="Correct option key")
    difficulty: float = Field(..., ge=0.1, le=1.0, description="Difficulty parameter")
    topic: str = Field(..., description="Primary topic classification")
    tags: List[str] = Field(default_factory=list, description="Skill tags")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
