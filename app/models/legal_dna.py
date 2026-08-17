from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Language = Literal["en", "hi", "bn", "hinglish"]
Confidence = Literal["high", "medium", "low"]


class TextLegalDNARequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    userStory: str = Field(min_length=10, max_length=20_000)
    language: Language

    @field_validator("userStory")
    @classmethod
    def story_must_contain_words(cls, value: str) -> str:
        if len(value.split()) < 3:
            raise ValueError("userStory must contain at least three words")
        return value


class KeyEvent(BaseModel):
    date: str
    description: str
    confidence: Confidence


class LegalDNAResponse(BaseModel):
    disputeType: str
    disputeTypeConfidence: Confidence
    claimant: str
    claimantConfidence: Confidence
    respondent: str
    respondentConfidence: Confidence
    amount: float | None
    amountConfidence: Confidence
    keyEvents: list[KeyEvent]
    currentStatus: str
    currentStatusConfidence: Confidence
    missingData: list[str]
    detectedLanguage: str
    transcribedText: str | None = None


class LegalDNAConfirmRequest(LegalDNAResponse):
    """An extracted Legal DNA record together with the user's gap-filling answers."""

    answers: dict[str, str] = Field(
        default_factory=dict,
        description="Answers keyed by a missingData question, for example {'Respondent\'s identity': '@seller'}.",
    )


class ConfirmedLegalDNAResponse(LegalDNAResponse):
    """A user-confirmed Legal DNA record ready for downstream modules."""

    confirmed: bool = True
