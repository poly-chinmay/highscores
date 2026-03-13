import pytest
import asyncio
from unittest.mock import AsyncMock
import copy

from app.services.session_manager import SessionManagerService
from app.services.adaptive import AdaptiveEngine
from app.models.session_model import UserSessionModel, ResponseStateModel, TopicPerformanceModel
from app.models.question_model import QuestionModel, OptionModel
from app.schemas.requests import StartSessionRequest, SubmitAnswerRequest
from app.schemas.responses import AnswerResultResponse
from app.core.exceptions import SessionNotFoundError

# ---------------------------------------------------------
# Local In-Memory Mongo Mock for Evaluator-Grade Testing
# ---------------------------------------------------------

class MockSessionRepository:
    def __init__(self):
        self.sessions = {}

    async def create_session(self, session: UserSessionModel) -> UserSessionModel:
        self.sessions[session.session_id] = session
        return session

    async def get_session_by_id(self, session_id: str) -> UserSessionModel | None:
        session = self.sessions.get(session_id)
        return copy.deepcopy(session) if session else None

    async def append_response_and_update_ability(
        self, session_id: str, response_model: ResponseStateModel, new_ability: float, topic: str
    ) -> bool:
        session = self.sessions.get(session_id)
        if not session:
            return False
        
        session.responses.append(response_model)
        session.answered_questions.append(response_model.question_id)
        session.current_ability = new_ability
        
        if response_model.is_correct and response_model.difficulty > session.hardest_correct:
            session.hardest_correct = response_model.difficulty
        if response_model.difficulty > session.hardest_attempted:
            session.hardest_attempted = response_model.difficulty
            
        if topic not in session.topic_performance:
            session.topic_performance[topic] = TopicPerformanceModel(attempted=0, correct=0)
            
        session.topic_performance[topic].attempted += 1
        if response_model.is_correct:
            session.topic_performance[topic].correct += 1
            
        return True

    async def mark_session_completed(self, session_id: str) -> bool:
        session = self.sessions.get(session_id)
        if session:
            session.completed = True
            return True
        return False

class MockQuestionRepository:
    def __init__(self):
        # We manually stub the questions we care about grading against
        self.questions = {
            "q1": QuestionModel(
                question_id="q1",
                prompt="Prompt 1",
                options=[OptionModel(key="A", text="Opt A")],
                correct_answer="A",
                difficulty=0.5,
                topic="Math"
            ),
            "q2": QuestionModel(
                question_id="q2",
                prompt="Prompt 2",
                options=[OptionModel(key="B", text="Opt B")],
                correct_answer="B",
                difficulty=0.6,
                topic="Logic"
            ),
            "q3": QuestionModel(
                question_id="q3",
                prompt="Prompt 3",
                options=[OptionModel(key="C", text="Opt C")],
                correct_answer="C",
                difficulty=0.7,
                topic="Math"
            )
        }

    async def get_question_by_id(self, question_id: str) -> QuestionModel | None:
        return self.questions.get(question_id)

@pytest.fixture
def manager():
    return SessionManagerService(
        session_repo=MockSessionRepository(),
        question_repo=MockQuestionRepository(),
        adaptive_engine=AdaptiveEngine()
    )

# ---------------------------------------------------------
# Behavioral Verification Tests
# ---------------------------------------------------------

@pytest.mark.asyncio
async def test_session_starts_at_theta_0_5(manager):
    req = StartSessionRequest(student_id="student_123", topic="Math", max_questions=5)
    session = await manager.start_new_session(req)
    
    assert session.current_ability == 0.5
    assert not session.completed
    assert session.max_questions == 5

@pytest.mark.asyncio
async def test_submit_correct_answer_updates_theta_upward(manager):
    req = StartSessionRequest(student_id="student_123", topic="Math", max_questions=5)
    session = await manager.start_new_session(req)
    
    ans_req = SubmitAnswerRequest(session_id=session.session_id, question_id="q1", answer="A")
    res = await manager.submit_answer(ans_req)
    
    assert res.is_correct is True
    assert res.updated_ability > 0.5
    
    # Verify mutation persisted
    updated_session = await manager.session_repo.get_session_by_id(session.session_id)
    assert updated_session.current_ability > 0.5

@pytest.mark.asyncio
async def test_submit_wrong_answer_updates_theta_downward(manager):
    req = StartSessionRequest(student_id="student_123", topic="Math", max_questions=5)
    session = await manager.start_new_session(req)
    
    ans_req = SubmitAnswerRequest(session_id=session.session_id, question_id="q1", answer="C")
    res = await manager.submit_answer(ans_req)
    
    assert res.is_correct is False
    assert res.updated_ability < 0.5

@pytest.mark.asyncio
async def test_session_locks_after_max_questions(manager):
    # Enforce a 3-question limit
    req = StartSessionRequest(student_id="student_123", topic="Math", max_questions=3)
    session = await manager.start_new_session(req)
    
    # Answer Q1
    ans_req1 = SubmitAnswerRequest(session_id=session.session_id, question_id="q1", answer="A")
    res1 = await manager.submit_answer(ans_req1)
    assert not res1.session_completed
    
    # Answer Q2
    ans_req2 = SubmitAnswerRequest(session_id=session.session_id, question_id="q2", answer="B")
    res2 = await manager.submit_answer(ans_req2)
    assert not res2.session_completed
    
    # Answer Q3
    ans_req3 = SubmitAnswerRequest(session_id=session.session_id, question_id="q3", answer="C")
    res3 = await manager.submit_answer(ans_req3)
    assert res3.session_completed is True
    
    updated_session = await manager.session_repo.get_session_by_id(session.session_id)
    assert updated_session.completed is True

@pytest.mark.asyncio
async def test_duplicate_answer_submission_is_rejected(manager):
    req = StartSessionRequest(student_id="student_123", topic="Math", max_questions=5)
    session = await manager.start_new_session(req)
    
    ans_req = SubmitAnswerRequest(session_id=session.session_id, question_id="q1", answer="A")
    await manager.submit_answer(ans_req)
    
    with pytest.raises(ValueError, match="already answered"):
        await manager.submit_answer(ans_req)
