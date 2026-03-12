from fastapi import APIRouter, Depends, HTTPException

from app.api.dependencies import get_session_manager
from app.schemas.requests import StartSessionRequest
from app.schemas.responses import SessionSummaryResponse, SessionStartResponse
from app.services.session_manager import SessionManagerService

router = APIRouter(prefix="/session", tags=["Session"])

@router.post("/start", response_model=SessionStartResponse)
async def start_session(
    request: StartSessionRequest,
    manager: SessionManagerService = Depends(get_session_manager)
):
    """
    Initializes a new adaptive diagnostic session and returns minimal required state.
    """
    session_model = await manager.start_new_session(request)
    return SessionStartResponse(
        session_id=session_model.session_id,
        current_ability=session_model.current_ability,
        max_questions=session_model.max_questions
    )

@router.get("/result/{session_id}", response_model=SessionSummaryResponse)
async def get_session_result(
    session_id: str,
    manager: SessionManagerService = Depends(get_session_manager)
):
    """
    Fetches the final aggregated results and AI-generated learning plan.
    """
    try:
        return await manager.generate_final_summary(session_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
