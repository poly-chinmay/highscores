from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.database import connect_to_mongo, close_mongo_connection
from app.api.routes import session, question, answer
from app.core.exceptions import SessionNotFoundError

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    FastAPI connection lifecycle management.
    Handles startup scaling limits and shutdown cleanups properly.
    """
    await connect_to_mongo()
    yield
    await close_mongo_connection()

app = FastAPI(
    title="AI-Driven Adaptive Diagnostic Engine",
    description="Prototype 1-PL IRT Adaptive Testing Service",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global custom exception handling
@app.exception_handler(SessionNotFoundError)
async def session_not_found_handler(request, exc: SessionNotFoundError):
    return JSONResponse(
        status_code=404,
        content={"detail": str(exc)},
    )

app.include_router(session.router)
app.include_router(question.router)
app.include_router(answer.router)

@app.get("/health", tags=["Operations"])
async def root():
    return {"status": "operational", "v": "1.0.0"}
