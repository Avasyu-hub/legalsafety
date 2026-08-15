from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Language = Literal["en", "hi", "bn", "hinglish"]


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


class LegalDNAResponse(BaseModel):
    disputeType: str
    claimant: str
    respondent: str
    amount: float | None
    keyEvents: list[KeyEvent]
    currentStatus: str
    missingData: list[str]
    detectedLanguage: str
    transcribedText: str | None = None
