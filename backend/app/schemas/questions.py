import uuid

from pydantic import BaseModel, Field


class GenerateQuestionIn(BaseModel):
    resume_id: uuid.UUID
    revision_number: int = Field(ge=1)
    job_title: str | None = Field(default=None, max_length=200)
    job_description: str | None = Field(default=None, max_length=10_000)


class RawGroundedQuestionOut(BaseModel):
    question: str = Field(min_length=5, max_length=1_000)
    source_quote: str = Field(min_length=8, max_length=1_000)
    page: int = Field(ge=1)


class GenerateQuestionOut(BaseModel):
    question: str
    source_quote: str
    page: int
    model: str
    resume_id: uuid.UUID
    revision_number: int
