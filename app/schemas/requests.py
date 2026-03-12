from typing import Literal
from pydantic import BaseModel, Field

class StartSessionRequest(BaseModel):
    student_id: str = Field(..., description="Identifier for the student")
    topic: str = Field(..., description="The broad domain area for the diagnostic (e.g., 'GRE Quant')")
    max_questions: int = Field(default=10, ge=3, le=50, description="Stopping condition based on length")

class SubmitAnswerRequest(BaseModel):
    session_id: str = Field(..., description="The active session UUID")
    question_id: str = Field(..., description="The UUID of the question being answered")
    answer: Literal["A", "B", "C", "D", "E"] = Field(..., description="The literal option key selected by the student")
