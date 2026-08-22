from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field
from sqlalchemy import Column, String, Text, DateTime, Integer
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class Difficulty(str, Enum):
    GENTLE = "gentle"
    REALISTIC = "realistic"


class Speaker(str, Enum):
    JUDGE = "judge"
    LAWYER = "lawyer"
    MASCOT = "mascot"


class CourtSimSessionModel(Base):
    __tablename__ = "court_sim_sessions"

    id = Column(String, primary_key=True)
    user_id = Column(String, index=True, nullable=False)
    dispute_type = Column(String, nullable=False)
    difficulty = Column(String, nullable=False)
    language = Column(String, nullable=False)
    transcript = Column(Text, nullable=False)  # JSON string
    feedback_report = Column(Text, nullable=True)  # JSON string
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    completed_at = Column(DateTime, nullable=True)


class StartSessionRequest(BaseModel):
    disputeType: str = Field(..., description="Type of dispute (e.g., 'criminal', 'civil', 'family', 'property')")
    caseSummary: str = Field(..., description="Brief summary of the case facts")
    language: str = Field(..., description="Language code (e.g., 'en', 'hi', 'ta')")
    difficulty: Difficulty = Field(..., description="Difficulty/tone level")
    userId: str = Field(..., description="User identifier")


class StartSessionResponse(BaseModel):
    sessionId: str
    mascotIntro: str
    currentSpeaker: Speaker
    dialogueText: str
    dialogueAudioUrl: Optional[str]
    courtSceneLabel: str
    disclaimer: str


class RespondRequest(BaseModel):
    userResponse: str = Field(..., description="User's response to the current question")


class RespondResponse(BaseModel):
    currentSpeaker: Speaker
    dialogueText: str
    dialogueAudioUrl: Optional[str]
    isComplete: bool
    mascotTip: Optional[str] = None
    termExplanation: Optional[str] = None
    feedbackReport: Optional[dict] = None
    disclaimer: str


class FeedbackReport(BaseModel):
    strengths: list[str]
    areasToImprove: list[str]
    specificTip: str
    overallEncouragement: str


class SessionHistoryItem(BaseModel):
    sessionId: str
    date: str
    disputeType: str
    difficulty: str
    feedbackReport: Optional[FeedbackReport] = None


class SessionHistoryResponse(BaseModel):
    sessions: list[SessionHistoryItem]

# Import Pydantic schemas from schemas.py
from models.schemas import (
    DisputeType,
    Urgency,
    CaseComplexity,
    CostSource,
    SuccessLikelihood,
    ROIAnalyzeRequest,
    ROIAnalyzeWithDocumentRequest,
    RouteAnalysis,
    ROIAnalyzeResponse,
    DocumentExtractionResult,
)

__all__ = [
    "Base",
    "Difficulty",
    "Speaker",
    "CourtSimSessionModel",
    "StartSessionRequest",
    "StartSessionResponse",
    "RespondRequest",
    "RespondResponse",
    "FeedbackReport",
    "SessionHistoryItem",
    "SessionHistoryResponse",
    "DisputeType",
    "Urgency",
    "CaseComplexity",
    "CostSource",
    "SuccessLikelihood",
    "ROIAnalyzeRequest",
    "ROIAnalyzeWithDocumentRequest",
    "RouteAnalysis",
    "ROIAnalyzeResponse",
    "DocumentExtractionResult",
]