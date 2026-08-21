import json
import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import (
    CourtSimSessionModel,
    StartSessionRequest,
    StartSessionResponse,
    RespondRequest,
    RespondResponse,
    SessionHistoryResponse,
    SessionHistoryItem,
    FeedbackReport,
    Speaker,
    Difficulty,
)
from services.llm import (
    generate_mascot_intro,
    generate_opening_question,
    generate_next_question,
    generate_term_explanation,
    generate_feedback_report,
    generate_closing_mascot,
    find_new_terms,
)
from services.tts import sarvam_tts_client

router = APIRouter(prefix="/court-simulator", tags=["court-simulator"])

DISCLAIMER = "This is a practice simulation to help you prepare — it does not reflect real court procedure exactly and is not legal advice."
MAX_TURNS = 10


def create_initial_transcript(
    mascot_intro: str,
    first_speaker: Speaker,
    opening_question: str,
    explained_terms: list[str],
) -> dict:
    return {
        "turns": [
            {"speaker": "mascot", "text": mascot_intro},
            {"speaker": first_speaker.value, "text": opening_question},
        ],
        "explained_terms": explained_terms,
        "user_responses": [],
        "turn_count": 1,
    }


def get_next_speaker(turn_count: int) -> Speaker:
    return Speaker.JUDGE if turn_count % 2 == 0 else Speaker.LAWYER


@router.post("/start", response_model=StartSessionResponse)
async def start_session(
    request: StartSessionRequest,
    db: Session = Depends(get_db),
):
    session_id = uuid.uuid4().hex

    first_speaker = Speaker.JUDGE

    try:
        mascot_intro = await generate_mascot_intro(
            request.disputeType,
            request.caseSummary,
            request.language,
            request.difficulty.value,
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"LLM error generating intro: {str(e)}")

    try:
        opening_question = await generate_opening_question(
            request.disputeType,
            request.caseSummary,
            request.language,
            request.difficulty.value,
            first_speaker.value,
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"LLM error generating opening question: {str(e)}")

    explained_terms = find_new_terms(opening_question, set(), request.disputeType)

    audio_url = None
    try:
        audio_url = await sarvam_tts_client.synthesize(
            opening_question,
            request.language,
            first_speaker.value,
        )
    except Exception as e:
        print(f"TTS Error for opening question: {e}")

    transcript = create_initial_transcript(
        mascot_intro,
        first_speaker,
        opening_question,
        explained_terms,
    )

    session = CourtSimSessionModel(
        id=session_id,
        user_id=request.userId,
        dispute_type=request.disputeType,
        difficulty=request.difficulty.value,
        language=request.language,
        transcript=json.dumps(transcript),
        feedback_report=None,
        created_at=datetime.utcnow(),
        completed_at=None,
    )
    db.add(session)
    db.commit()

    court_scene_labels = {
        "criminal": "Criminal Court",
        "civil": "Civil Court",
        "family": "Family Court",
        "property": "Property Court",
        "consumer": "Consumer Court",
    }
    court_scene_label = court_scene_labels.get(request.disputeType.lower(), "Court")

    return StartSessionResponse(
        sessionId=session_id,
        mascotIntro=mascot_intro,
        currentSpeaker=first_speaker,
        dialogueText=opening_question,
        dialogueAudioUrl=audio_url,
        courtSceneLabel=court_scene_label,
        disclaimer=DISCLAIMER,
    )


@router.post("/{session_id}/respond", response_model=RespondResponse)
async def respond(
    session_id: str,
    request: RespondRequest,
    db: Session = Depends(get_db),
):
    session = db.query(CourtSimSessionModel).filter(CourtSimSessionModel.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    if session.completed_at:
        raise HTTPException(status_code=400, detail="Session already completed")

    transcript = json.loads(session.transcript)
    turns = transcript["turns"]
    explained_terms = set(transcript.get("explained_terms", []))
    user_responses = transcript.get("user_responses", [])
    turn_count = transcript.get("turn_count", 1)

    user_responses.append(request.userResponse)
    turns.append({"speaker": "user", "text": request.userResponse})

    turn_count += 1
    is_complete = turn_count >= MAX_TURNS

    if is_complete:
        try:
            feedback = await generate_feedback_report(
                session.dispute_type,
                session.case_summary if hasattr(session, 'case_summary') else "",
                session.difficulty,
                session.language,
                turns,
                user_responses,
            )
        except Exception as e:
            feedback = {
                "strengths": ["Participated in the simulation"],
                "areasToImprove": ["Provide more specific details in responses"],
                "specificTip": "Practice giving concrete dates, names, and evidence references",
                "overallEncouragement": "Good effort! Keep practicing to build confidence.",
            }

        try:
            closing_mascot = await generate_closing_mascot(session.language, feedback)
        except Exception:
            closing_mascot = "Nyaya: Well done on completing the simulation!"

        closing_audio = None
        try:
            closing_audio = await sarvam_tts_client.synthesize(
                closing_mascot,
                session.language,
                "mascot",
            )
        except Exception:
            pass

        turns.append({"speaker": "mascot", "text": closing_mascot})

        session.feedback_report = json.dumps(feedback)
        session.completed_at = datetime.utcnow()

        transcript["turns"] = turns
        transcript["user_responses"] = user_responses
        transcript["turn_count"] = turn_count
        session.transcript = json.dumps(transcript)
        db.commit()

        return RespondResponse(
            currentSpeaker=Speaker.MASCOT,
            dialogueText=closing_mascot,
            dialogueAudioUrl=closing_audio,
            isComplete=True,
            feedbackReport=feedback,
            disclaimer=DISCLAIMER,
        )

    next_speaker = get_next_speaker(turn_count)

    try:
        next_question = await generate_next_question(
            session.dispute_type,
            session.case_summary if hasattr(session, 'case_summary') else "",
            session.language,
            session.difficulty,
            turns,
            next_speaker.value,
            turn_count,
            list(explained_terms),
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"LLM error generating question: {str(e)}")

    new_terms = find_new_terms(next_question, explained_terms, session.dispute_type)
    term_explanation = None
    mascot_tip = None

    if new_terms:
        term = new_terms[0]
        explained_terms.add(term)
        try:
            term_explanation = await generate_term_explanation(term, session.language, session.difficulty)
            mascot_tip = term_explanation
        except Exception:
            pass

    audio_url = None
    try:
        audio_url = await sarvam_tts_client.synthesize(
            next_question,
            session.language,
            next_speaker.value,
        )
    except Exception:
        pass

    turns.append({"speaker": next_speaker.value, "text": next_question})

    transcript["turns"] = turns
    transcript["explained_terms"] = list(explained_terms)
    transcript["user_responses"] = user_responses
    transcript["turn_count"] = turn_count
    session.transcript = json.dumps(transcript)
    db.commit()

    return RespondResponse(
        currentSpeaker=next_speaker,
        dialogueText=next_question,
        dialogueAudioUrl=audio_url,
        isComplete=False,
        mascotTip=mascot_tip,
        termExplanation=term_explanation,
        disclaimer=DISCLAIMER,
    )


@router.get("/history/{user_id}", response_model=SessionHistoryResponse)
async def get_history(
    user_id: str,
    db: Session = Depends(get_db),
):
    sessions = db.query(CourtSimSessionModel).filter(
        CourtSimSessionModel.user_id == user_id
    ).order_by(CourtSimSessionModel.created_at.desc()).all()

    history_items = []
    for session in sessions:
        feedback = None
        if session.feedback_report:
            try:
                fb = json.loads(session.feedback_report)
                feedback = FeedbackReport(**fb)
            except Exception:
                pass

        history_items.append(SessionHistoryItem(
            sessionId=session.id,
            date=session.created_at.isoformat(),
            disputeType=session.dispute_type,
            difficulty=session.difficulty,
            feedbackReport=feedback,
        ))

    return SessionHistoryResponse(sessions=history_items)