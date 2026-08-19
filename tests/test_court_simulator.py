import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from main import app
from database import Base, get_db
from models import CourtSimSessionModel, Difficulty, Speaker
from services.llm import find_new_terms


TEST_DATABASE_URL = "sqlite:///./test_court_simulator.db"

test_engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def mock_openrouter():
    with patch("api.court_simulator.generate_mascot_intro") as mock_intro, \
         patch("api.court_simulator.generate_opening_question") as mock_opening, \
         patch("api.court_simulator.generate_next_question") as mock_next, \
         patch("api.court_simulator.generate_term_explanation") as mock_term, \
         patch("api.court_simulator.generate_feedback_report") as mock_feedback, \
         patch("api.court_simulator.generate_closing_mascot") as mock_closing:
        # Set up all async mocks with return_value to avoid returning AsyncMock objects
        for m in [mock_intro, mock_opening, mock_next, mock_term, mock_feedback, mock_closing]:
            m.return_value = "mocked response"
        yield {
            "intro": mock_intro,
            "opening": mock_opening,
            "next": mock_next,
            "term": mock_term,
            "feedback": mock_feedback,
            "closing": mock_closing,
        }


@pytest.fixture
def mock_sarvam():
    with patch("api.court_simulator.sarvam_tts_client") as mock:
        mock.synthesize = AsyncMock()
        yield mock


class TestCourtSimulator:
    def test_start_session_criminal_gentle(self, client, mock_openrouter, mock_sarvam):
        mock_openrouter["intro"].return_value = "Namaste! I'm Nyaya, your friendly guide. This is a safe practice space."
        mock_openrouter["opening"].return_value = "Please state your name and the date of the incident."
        mock_sarvam.synthesize.return_value = "/audio/judge_abc123.wav"

        response = client.post("/api/v1/court-simulator/start", json={
            "disputeType": "criminal",
            "caseSummary": "Theft case - accused stole jewelry from complainant's house on Jan 15, 2024",
            "language": "hi",
            "difficulty": "gentle",
            "userId": "user123",
        })

        assert response.status_code == 200
        data = response.json()
        assert "sessionId" in data
        assert data["currentSpeaker"] == "judge"
        assert "dialogueText" in data
        assert data["dialogueAudioUrl"] == "/audio/judge_abc123.wav"
        assert data["courtSceneLabel"] == "Criminal Court"
        assert data["disclaimer"] == "This is a practice simulation to help you prepare — it does not reflect real court procedure exactly and is not legal advice."

    def test_start_session_civil_realistic(self, client, mock_openrouter, mock_sarvam):
        mock_openrouter["intro"].return_value = "Welcome to the civil court simulation. I'm Nyaya, here to guide you."
        mock_openrouter["opening"].return_value = "What is the basis of your claim for specific performance?"
        mock_sarvam.synthesize.return_value = "/audio/lawyer_xyz789.wav"

        response = client.post("/api/v1/court-simulator/start", json={
            "disputeType": "civil",
            "caseSummary": "Breach of contract for sale of property - buyer refuses to complete purchase",
            "language": "en",
            "difficulty": "realistic",
            "userId": "user456",
        })

        assert response.status_code == 200
        data = response.json()
        assert data["currentSpeaker"] == "judge"
        assert data["courtSceneLabel"] == "Civil Court"

    def test_respond_flow_completes_session(self, client, mock_openrouter, mock_sarvam):
        mock_openrouter["intro"].return_value = "Namaste! I'm Nyaya, your friendly guide."
        mock_openrouter["opening"].return_value = "Please state your name and the date of the incident."
        # Need 9 next_question calls to reach MAX_TURNS (10)
        mock_openrouter["next"].side_effect = [
            "What exactly did you see on that date?",
            "Can you describe the stolen items in detail?",
            "Do you have any witnesses or evidence?",
            "What time did the incident occur?",
            "Was anyone else present?",
            "Can you identify the accused?",
            "What happened after the incident?",
            "Did you report this to police?",
            "Thank you for your testimony.",
        ]
        mock_openrouter["feedback"].return_value = {
            "strengths": ["Clear testimony", "Provided specific dates"],
            "areasToImprove": ["Could mention evidence earlier"],
            "specificTip": "Lead with key evidence in future",
            "overallEncouragement": "Great job! You stayed composed throughout."
        }
        mock_openrouter["closing"].return_value = "Nyaya: Well done on completing the simulation!"
        mock_sarvam.synthesize.return_value = "/audio/test.wav"

        start_resp = client.post("/api/v1/court-simulator/start", json={
            "disputeType": "criminal",
            "caseSummary": "Theft case - accused stole jewelry from complainant's house on Jan 15, 2024",
            "language": "hi",
            "difficulty": "gentle",
            "userId": "user123",
        })
        session_id = start_resp.json()["sessionId"]

        # Need 9 responds to complete (turn_count goes from 1 to 10)
        for i in range(9):
            resp = client.post(f"/api/v1/court-simulator/{session_id}/respond", json={
                "userResponse": f"This is my response number {i+1} with specific details."
            })
            assert resp.status_code == 200
            data = resp.json()
            assert "dialogueText" in data
            assert data["disclaimer"] == "This is a practice simulation to help you prepare — it does not reflect real court procedure exactly and is not legal advice."
            if i == 8:  # Last response should complete
                assert data["isComplete"] is True
                assert data["currentSpeaker"] == "mascot"
                assert "feedbackReport" in data
                assert data["feedbackReport"]["strengths"] == ["Clear testimony", "Provided specific dates"]
                assert data["feedbackReport"]["areasToImprove"] == ["Could mention evidence earlier"]

    def test_term_explanation_triggers(self, client, mock_openrouter, mock_sarvam):
        mock_openrouter["intro"].return_value = "Namaste! I'm Nyaya."
        mock_openrouter["opening"].return_value = "The court requires your cross-examination testimony."
        mock_openrouter["term"].return_value = "Nyaya: Cross-examination is when the opposing lawyer asks you questions to test your evidence."
        mock_openrouter["next"].return_value = "Please proceed with your examination-in-chief."
        mock_sarvam.synthesize.return_value = "/audio/test.wav"

        start_resp = client.post("/api/v1/court-simulator/start", json={
            "disputeType": "criminal",
            "caseSummary": "Theft case",
            "language": "en",
            "difficulty": "gentle",
            "userId": "user123",
        })
        session_id = start_resp.json()["sessionId"]

        resp = client.post(f"/api/v1/court-simulator/{session_id}/respond", json={
            "userResponse": "I am ready."
        })
        data = resp.json()
        assert data["termExplanation"] is not None
        assert "cross-examination" in data["termExplanation"].lower()
        assert data["mascotTip"] is not None

    def test_history_endpoint(self, client, mock_openrouter, mock_sarvam):
        mock_openrouter["intro"].return_value = "Namaste! I'm Nyaya."
        mock_openrouter["opening"].return_value = "Please state your name."
        # Need 9 next_question calls per session to complete (18 total for 2 sessions)
        mock_openrouter["next"].side_effect = [
            "What happened?", "Thank you.", "Question 3", "Question 4", "Question 5",
            "Question 6", "Question 7", "Question 8", "Question 9",  # Session 1 (9 calls)
            "What happened?", "Thank you.", "Question 3", "Question 4", "Question 5",
            "Question 6", "Question 7", "Question 8", "Question 9",  # Session 2 (9 calls)
        ]
        mock_openrouter["feedback"].return_value = {
            "strengths": ["Good"],
            "areasToImprove": ["Better"],
            "specificTip": "Tip",
            "overallEncouragement": "Well done"
        }
        mock_openrouter["closing"].return_value = "Nyaya: Well done!"
        mock_sarvam.synthesize.return_value = "/audio/test.wav"

        for i in range(2):
            start_resp = client.post("/api/v1/court-simulator/start", json={
                "disputeType": "criminal" if i == 0 else "civil",
                "caseSummary": f"Case {i}",
                "language": "en",
                "difficulty": "gentle",
                "userId": "user_history",
            })
            session_id = start_resp.json()["sessionId"]
            # Need 9 responds to complete (MAX_TURNS=10, starting at 1)
            for _ in range(9):
                client.post(f"/api/v1/court-simulator/{session_id}/respond", json={
                    "userResponse": "Response"
                })

        history_resp = client.get("/api/v1/court-simulator/history/user_history")
        assert history_resp.status_code == 200
        history = history_resp.json()
        assert len(history["sessions"]) == 2
        assert history["sessions"][0]["disputeType"] == "civil"
        assert history["sessions"][1]["disputeType"] == "criminal"
        assert history["sessions"][0]["feedbackReport"] is not None


class TestFindNewTerms:
    def test_finds_new_terms(self):
        explained = set()
        dialogue = "The court will now proceed with cross-examination of the witness."
        terms = find_new_terms(dialogue, explained, "criminal")
        assert "cross-examination" in terms
        assert "witness" in terms

    def test_does_not_repeat_explained_terms(self):
        explained = {"cross-examination"}
        dialogue = "The court will now proceed with cross-examination of the witness."
        terms = find_new_terms(dialogue, explained, "criminal")
        assert "cross-examination" not in terms
        assert "witness" in terms

    def test_case_insensitive(self):
        explained = set()
        dialogue = "CROSS-EXAMINATION and Cross-Examination are the same."
        terms = find_new_terms(dialogue, explained, "criminal")
        assert len([t for t in terms if t.lower() == "cross-examination"]) == 1

    def test_dispute_specific_glossary(self):
        explained = set()
        dialogue = "The plaint was filed yesterday."
        terms_civil = find_new_terms(dialogue, explained, "civil")
        terms_criminal = find_new_terms(dialogue, explained, "criminal")
        assert "plaint" in terms_civil
        assert "plaint" not in terms_criminal


class TestErrorHandling:
    def test_tts_failure_fallbacks_to_text(self, client, mock_openrouter, mock_sarvam):
        mock_openrouter["intro"].return_value = "Namaste! I'm Nyaya."
        mock_openrouter["opening"].return_value = "Please state your name."
        mock_sarvam.synthesize.side_effect = Exception("TTS failed")

        response = client.post("/api/v1/court-simulator/start", json={
            "disputeType": "criminal",
            "caseSummary": "Theft case",
            "language": "en",
            "difficulty": "gentle",
            "userId": "user123",
        })

        assert response.status_code == 200
        data = response.json()
        assert data["dialogueAudioUrl"] is None

    def test_llm_failure_returns_502(self, client, mock_openrouter):
        mock_openrouter["intro"].side_effect = Exception("LLM API down")

        response = client.post("/api/v1/court-simulator/start", json={
            "disputeType": "criminal",
            "caseSummary": "Theft case",
            "language": "en",
            "difficulty": "gentle",
            "userId": "user123",
        })

        assert response.status_code == 502

    def test_respond_to_completed_session_returns_400(self, client, mock_openrouter, mock_sarvam):
        mock_openrouter["intro"].return_value = "Namaste!"
        mock_openrouter["opening"].return_value = "Question 1"
        mock_openrouter["next"].side_effect = [
            "Question 2", "Question 3", "Question 4", "Question 5",
            "Question 6", "Question 7", "Question 8", "Question 9", "Question 10"
        ]
        mock_openrouter["feedback"].return_value = {
            "strengths": [], "areasToImprove": [], "specificTip": "", "overallEncouragement": ""
        }
        mock_openrouter["closing"].return_value = "Nyaya: Done"
        mock_sarvam.synthesize.return_value = "/audio/test.wav"

        start_resp = client.post("/api/v1/court-simulator/start", json={
            "disputeType": "criminal",
            "caseSummary": "Case",
            "language": "en",
            "difficulty": "gentle",
            "userId": "user123",
        })
        session_id = start_resp.json()["sessionId"]

        # Complete the session with 9 responds
        for _ in range(9):
            client.post(f"/api/v1/court-simulator/{session_id}/respond", json={
                "userResponse": "Response"
            })

        # Now try to respond to completed session
        final_resp = client.post(f"/api/v1/court-simulator/{session_id}/respond", json={
            "userResponse": "Extra response"
        })
        assert final_resp.status_code == 400