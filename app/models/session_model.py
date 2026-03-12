from datetime import datetime, timezone
from typing import Dict, List, Optional, Literal
from pydantic import BaseModel, Field

class TopicPerformanceModel(BaseModel):
    attempted: int = Field(default=0, description="Total questions encountered in this topic")
    correct: int = Field(default=0, description="Total questions answered correctly in this topic")

class ResponseStateModel(BaseModel):
    question_id: str = Field(..., description="UUID of the question answered")
    submitted_answer: Literal["A", "B", "C", "D", "E"] = Field(..., description="Option key chosen by the student")
    is_correct: bool = Field(..., description="Whether the chosen answer matched the correct answer")
    difficulty: float = Field(..., description="The difficulty parameter (b) of the question")
    ability_after_response: float = Field(..., description="The updated ability estimate (θ) post-response")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="Exact moment of the submission")

class UserSessionModel(BaseModel):
    session_id: str = Field(..., description="Unique UUID for the assessment session")
    student_id: Optional[str] = Field(default=None, description="Identifier for the student (optional for prototype)")
    current_ability: float = Field(default=0.5, description="The running ability estimate (θ)")
    max_questions: int = Field(default=10, ge=3, le=50, description="Session termination threshold")
    answered_questions: List[str] = Field(default_factory=list, description="Flat list of question UUIDs to prevent re-serving via $nin")
    responses: List[ResponseStateModel] = Field(default_factory=list, description="Immutable audit log of all responses")
    topic_performance: Dict[str, TopicPerformanceModel] = Field(default_factory=dict, description="Pre-aggregated performance metrics by topic")
    hardest_correct: float = Field(default=0.0, description="Highest difficulty explicitly answered correctly")
    hardest_attempted: float = Field(default=0.0, description="Highest difficulty ceiling served to the student")
    completed: bool = Field(default=False, description="Flag indicating if the session has terminated")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="Session start timestamp")
    completed_at: Optional[datetime] = Field(default=None, description="Session completion timestamp")
