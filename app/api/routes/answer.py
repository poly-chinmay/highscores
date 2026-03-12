from fastapi import APIRouter, Depends, HTTPException

from app.api.dependencies import get_session_manager
from app.schemas.requests import SubmitAnswerRequest
from app.schemas.responses import AnswerResultResponse
from app.services.session_manager import SessionManagerService
from app.core.exceptions import SessionNotFoundError

router = APIRouter(prefix="/answer", tags=["Answers"])

@router.post("/submit", response_model=AnswerResultResponse)
async def submit_answer(
    request: SubmitAnswerRequest,
    manager: SessionManagerService = Depends(get_session_manager)
):
    """
    Accepts student answer, computes delta ability, and applies atomic state mutation.
    """
    try:
        return await manager.submit_answer(request)
    except SessionNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=409, detail=str(e))
