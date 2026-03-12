from fastapi import APIRouter, Depends, HTTPException

from app.api.dependencies import get_session_manager
from app.schemas.responses import NextQuestionResponse
from app.services.session_manager import SessionManagerService
from app.core.exceptions import SessionNotFoundError, QuestionExhaustionError

router = APIRouter(prefix="/question", tags=["Questions"])

@router.get("/next/{session_id}", response_model=NextQuestionResponse)
async def get_next_question(
    session_id: str,
    manager: SessionManagerService = Depends(get_session_manager)
):
    """
    Retrieves the mathematically optimal next question for an active session.
    Automatically terminates test if criteria are met.
    """
    try:
        return await manager.fetch_next_question(session_id)
    except SessionNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except QuestionExhaustionError as e:
        raise HTTPException(status_code=422, detail=str(e))
