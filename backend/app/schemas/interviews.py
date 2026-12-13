import uuid
from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class StartInterviewIn(BaseModel):
    resume_id: uuid.UUID
    revision_number: int = Field(ge=1)
    job_title: str | None = Field(default=None, max_length=200)
    job_description: str | None = Field(default=None, max_length=10_000)
    topic: str | None = Field(default=None, max_length=200)


class SubmitAnswerIn(BaseModel):
    answer_text: str = Field(min_length=1, max_length=10_000)
    question_id: uuid.UUID | None = None
    idempotency_key: str | None = Field(default=None, max_length=128)
    topic: str | None = Field(default=None, max_length=200)

    @field_validator("answer_text")
    @classmethod
    def validate_non_empty_answer(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Answer text must not be empty.")
        return stripped

    @field_validator("idempotency_key")
    @classmethod
    def normalize_idempotency_key(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None


class RawInterviewFeedbackOut(BaseModel):
    strength: str = Field(min_length=10, max_length=1_000)
    strength_turn_number: int = Field(ge=1, le=3)
    suggestion: str = Field(min_length=10, max_length=1_000)
    suggestion_turn_number: int = Field(ge=1, le=3)


class InterviewAnswerOut(BaseModel):
    id: uuid.UUID
    answer_text: str
    created_at: datetime


class InterviewTurnOut(BaseModel):
    id: uuid.UUID
    turn_number: int
    prompt_text: str
    source_id: str | None = None
    source_quote: str | None
    page: int | None
    model: str | None
    created_at: datetime
    answer: InterviewAnswerOut | None = None


class InterviewFeedbackItemOut(BaseModel):
    text: str
    turn_number: int
    question_id: uuid.UUID
    answer_id: uuid.UUID


class InterviewFeedbackOut(BaseModel):
    strength: InterviewFeedbackItemOut
    suggestion: InterviewFeedbackItemOut


class InterviewSessionOut(BaseModel):
    id: uuid.UUID
    resume_id: uuid.UUID
    resume_revision_id: uuid.UUID
    revision_number: int
    job_title: str | None
    job_description: str | None
    target_role: str
    status: str
    total_questions: int = 3
    answered_count: int
    current_question: InterviewTurnOut | None
    needs_retry: bool
    turns: list[InterviewTurnOut]
    feedback: InterviewFeedbackOut | None
    started_at: datetime
    completed_at: datetime | None


class InterviewSummaryOut(BaseModel):
    id: uuid.UUID
    resume_id: uuid.UUID
    resume_revision_id: uuid.UUID
    revision_number: int
    target_role: str
    status: str
    answered_count: int
    total_questions: int = 3
    needs_retry: bool
    started_at: datetime
    completed_at: datetime | None


class InterviewListOut(BaseModel):
    interviews: list[InterviewSummaryOut]
