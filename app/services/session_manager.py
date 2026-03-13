import uuid
import logging
from typing import Optional, Dict

from app.models.session_model import UserSessionModel, ResponseStateModel
from app.schemas.requests import StartSessionRequest, SubmitAnswerRequest
from app.schemas.responses import NextQuestionResponse, AnswerResultResponse, SessionSummaryResponse, OptionResponse
from app.repositories.session_repo import SessionRepository
from app.repositories.question_repo import QuestionRepository
from app.services.adaptive import AdaptiveEngine
from app.core.exceptions import QuestionExhaustionError, SessionNotFoundError

logger = logging.getLogger(__name__)

class SessionManagerService:
    """
    Workflow Orchestrator.
    Bridges HTTP boundaries, the adaptive engine, and the MongoDB DAL.
    Enforces business rules and state machine logic (e.g. stopping conditions).
    """

    def __init__(
        self,
        session_repo: SessionRepository,
        question_repo: QuestionRepository,
        adaptive_engine: AdaptiveEngine
    ):
        self.session_repo = session_repo
        self.question_repo = question_repo
        self.adaptive_engine = adaptive_engine

    def _initialize_topic_performance(self, selected_topic: str) -> Dict[str, dict]:
        return {
            selected_topic: {"attempted": 0, "correct": 0}
        }

    async def start_new_session(self, request: StartSessionRequest) -> UserSessionModel:
        session = UserSessionModel(
            session_id=str(uuid.uuid4()),
            student_id=request.student_id,
            current_ability=0.5,
            max_questions=request.max_questions,
            topic_performance=self._initialize_topic_performance(request.topic)
        )
        return await self.session_repo.create_session(session)

    async def fetch_next_question(self, session_id: str) -> NextQuestionResponse:
        """
        Retrieves the optimal next question and enforces termination clause.
        """
        session = await self.session_repo.get_session_by_id(session_id)
        if not session:
            logger.error(f"Failed to fetch next question. Invalid session: {session_id}")
            raise SessionNotFoundError()

        if session.completed or len(session.answered_questions) >= session.max_questions:
            await self.session_repo.mark_session_completed(session_id)
            raise QuestionExhaustionError("Max questions reached or session completed.")

        question = await self.question_repo.get_nearest_unanswered_question(
            current_ability=session.current_ability,
            answered_question_ids=session.answered_questions,
            excluded_topics=None
        )

        if not question:
            logger.warning(f"Seed bank exhausted for session: {session_id}. Forcing early lock.")
            await self.session_repo.mark_session_completed(session_id)
            raise QuestionExhaustionError("No more questions available in the item bank.")

        return NextQuestionResponse(
            question_id=question.question_id,
            prompt=question.prompt,
            options=[
                OptionResponse(
                    key=opt.key,
                    text=opt.text
                )
                for opt in question.options
            ],
            topic=question.topic
        )

    async def submit_answer(self, request: SubmitAnswerRequest) -> AnswerResultResponse:
        """
        Executes transition state given student answer input.
        Coordinates grading, theta calculation, and atomic write.
        """
        if request.answer not in {"A", "B", "C", "D", "E"}:
            raise ValueError("Invalid answer option.")

        session = await self.session_repo.get_session_by_id(request.session_id)
        if not session or session.completed:
            raise SessionNotFoundError("Session invalid or already completed.")

        if request.question_id in session.answered_questions:
            raise ValueError("Question already answered.")

        question = await self.question_repo.get_question_by_id(request.question_id)
        if not question:
            raise ValueError("Requested question not found in item bank.")

        is_correct = (request.answer == question.correct_answer)

        # Update ability estimate
        new_theta = self.adaptive_engine.update_theta(
            old_theta=session.current_ability,
            difficulty=question.difficulty,
            is_correct=is_correct
        )

        response_model = ResponseStateModel(
            question_id=question.question_id,
            submitted_answer=request.answer,
            is_correct=is_correct,
            difficulty=question.difficulty,
            ability_after_response=new_theta
        )

        success = await self.session_repo.append_response_and_update_ability(
            session_id=session.session_id,
            response_model=response_model,
            new_ability=new_theta,
            topic=question.topic
        )

        if not success:
            logger.error("Concurrency exception: Failed to apply atomic update to user_session.")
            raise RuntimeError("Database write integrity compromised.")

        questions_answered_count = len(session.answered_questions) + 1
        is_terminating = questions_answered_count >= session.max_questions

        if is_terminating:
            await self.session_repo.mark_session_completed(session.session_id)

        return AnswerResultResponse(
            is_correct=is_correct,
            updated_ability=new_theta,
            questions_remaining=session.max_questions - questions_answered_count,
            session_completed=is_terminating
        )

    async def generate_final_summary(self, session_id: str) -> SessionSummaryResponse:
        """
        Post-assessment aggregation.
        """
        session = await self.session_repo.get_session_by_id(session_id)
        if not session or not session.completed:
            raise ValueError("Cannot summarize an active or invalid session.")

        ai_generated_notes = None 

        return SessionSummaryResponse(
            session_id=session.session_id,
            final_ability=session.current_ability,
            topic_performance={k: v.model_dump() for k, v in session.topic_performance.items()},
            hardest_difficulty_reached=session.hardest_attempted,
            ai_learning_plan=ai_generated_notes
        )
