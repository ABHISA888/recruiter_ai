import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class SessionStatusOut(BaseModel):
    session_active: bool


class ResumePageOut(BaseModel):
    page_number: int
    extracted_text: str
    draft_text: str
    is_blank: bool
    is_modified: bool


class RevisionPageOut(BaseModel):
    page_number: int
    text: str


class ResumeRevisionOut(BaseModel):
    id: uuid.UUID
    revision_number: int
    reviewed_text: str
    review_notes: str | None
    pages: list[RevisionPageOut]
    created_at: datetime


class ResumeSummaryOut(BaseModel):
    id: uuid.UUID
    title: str
    status: str
    page_count: int
    latest_revision_number: int | None
    created_at: datetime
    updated_at: datetime


class ResumeListOut(BaseModel):
    resumes: list[ResumeSummaryOut]


class ResumeDetailOut(BaseModel):
    id: uuid.UUID
    title: str
    status: str
    page_count: int
    warnings: list[str]
    pages: list[ResumePageOut]
    latest_revision_number: int | None
    revisions: list[ResumeRevisionOut]
    created_at: datetime
    updated_at: datetime


class UpdatePageDraftIn(BaseModel):
    draft_text: str = Field(max_length=200_000)


class UpdatePageDraftOut(BaseModel):
    resume_id: uuid.UUID
    status: str
    page: ResumePageOut


class ConfirmResumeIn(BaseModel):
    review_notes: str | None = Field(default=None, max_length=2_000)


class ConfirmResumeOut(BaseModel):
    resume_id: uuid.UUID
    status: str
    created_new_revision: bool
    revision: ResumeRevisionOut


class ResumeSectionOut(BaseModel):
    source_id: str
    section_index: int | None = None
    page: int
    text: str
    rank: float | None = None


class ResumeSectionListOut(BaseModel):
    resume_id: uuid.UUID
    revision_number: int
    sections: list[ResumeSectionOut]
