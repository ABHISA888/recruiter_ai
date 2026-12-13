import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Computed,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class PracticeOwner(Base):
    """Anonymous local practice session owner scoped by hashed session token."""

    __tablename__ = "practice_owners"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    session_token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    resumes: Mapped[list["Resume"]] = relationship(
        back_populates="owner",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    interviews: Mapped[list["InterviewSession"]] = relationship(
        back_populates="owner",
        foreign_keys="InterviewSession.owner_id",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class Resume(Base):
    """Owner-scoped resume record with pages, revisions, and interview sessions."""

    __tablename__ = "resumes"
    __table_args__ = (
        UniqueConstraint("id", "owner_id", name="uq_resumes_id_owner_id"),
        CheckConstraint("page_count >= 0", name="page_count_non_negative"),
        CheckConstraint("status IN ('draft', 'confirmed')", name="status_valid"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("practice_owners.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")
    source_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    sha256_checksum: Mapped[str | None] = mapped_column(String(64), nullable=True)
    page_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    owner: Mapped[PracticeOwner] = relationship(back_populates="resumes")
    pages: Mapped[list["ResumePage"]] = relationship(
        back_populates="resume",
        order_by="ResumePage.page_number",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    revisions: Mapped[list["ResumeRevision"]] = relationship(
        back_populates="resume",
        order_by="ResumeRevision.revision_number",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    interviews: Mapped[list["InterviewSession"]] = relationship(
        back_populates="resume",
        foreign_keys="InterviewSession.resume_id",
        overlaps="interviews,owner",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class ResumePage(Base):
    """Single numbered page extracted from a resume."""

    __tablename__ = "resume_pages"
    __table_args__ = (
        UniqueConstraint("resume_id", "page_number", name="uq_resume_pages_resume_page_number"),
        CheckConstraint("page_number >= 1", name="page_number_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    resume_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("resumes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    page_number: Mapped[int] = mapped_column(Integer, nullable=False)
    extracted_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    draft_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    is_blank: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    resume: Mapped[Resume] = relationship(back_populates="pages")


class ResumeRevision(Base):
    """Immutable reviewed text snapshot for a resume."""

    __tablename__ = "resume_revisions"
    __table_args__ = (
        UniqueConstraint(
            "resume_id", "revision_number", name="uq_resume_revisions_resume_revision_number"
        ),
        UniqueConstraint("id", "resume_id", name="uq_resume_revisions_id_resume_id"),
        CheckConstraint("revision_number >= 1", name="revision_number_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    resume_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("resumes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False)
    reviewed_text: Mapped[str] = mapped_column(Text, nullable=False)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    pages_snapshot: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    resume: Mapped[Resume] = relationship(back_populates="revisions")
    interviews: Mapped[list["InterviewSession"]] = relationship(
        back_populates="revision",
        foreign_keys="InterviewSession.resume_revision_id",
        overlaps="interviews,owner,resume",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    sections: Mapped[list["ResumeSection"]] = relationship(
        back_populates="revision",
        foreign_keys="ResumeSection.resume_revision_id",
        order_by="ResumeSection.section_index",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class ResumeSection(Base):
    """Indexed section chunk from a confirmed resume revision for PostgreSQL FTS retrieval."""

    __tablename__ = "resume_sections"
    __table_args__ = (
        ForeignKeyConstraint(
            ["owner_id"],
            ["practice_owners.id"],
            ondelete="CASCADE",
            name="fk_resume_sections_owner_id_practice_owners",
        ),
        ForeignKeyConstraint(
            ["resume_id", "owner_id"],
            ["resumes.id", "resumes.owner_id"],
            ondelete="CASCADE",
            name="fk_resume_sections_resume_owner_resumes",
        ),
        ForeignKeyConstraint(
            ["resume_revision_id", "resume_id"],
            ["resume_revisions.id", "resume_revisions.resume_id"],
            ondelete="CASCADE",
            name="fk_resume_sections_revision_resume_revisions",
        ),
        UniqueConstraint(
            "resume_revision_id",
            "section_index",
            name="uq_resume_sections_revision_section_index",
        ),
        UniqueConstraint(
            "resume_revision_id",
            "source_id",
            name="uq_resume_sections_revision_source_id",
        ),
        CheckConstraint("section_index >= 1", name="section_index_positive"),
        CheckConstraint("page_number >= 1", name="page_number_positive"),
        Index("ix_resume_sections_search_vector", "search_vector", postgresql_using="gin"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False, index=True)
    resume_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False, index=True)
    resume_revision_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), nullable=False, index=True
    )
    section_index: Mapped[int] = mapped_column(Integer, nullable=False)
    source_id: Mapped[str] = mapped_column(String(64), nullable=False)
    page_number: Mapped[int] = mapped_column(Integer, nullable=False)
    section_text: Mapped[str] = mapped_column(Text, nullable=False)
    search_vector: Mapped[Any] = mapped_column(
        TSVECTOR,
        Computed("to_tsvector('english', coalesce(section_text, ''))", persisted=True),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    revision: Mapped[ResumeRevision] = relationship(
        back_populates="sections",
        foreign_keys=[resume_revision_id],
        overlaps="interviews,owner,resume",
    )


class InterviewSession(Base):
    """Practice interview pinned to a specific reviewed resume revision."""

    __tablename__ = "interview_sessions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["owner_id"],
            ["practice_owners.id"],
            ondelete="CASCADE",
            name="fk_interview_sessions_owner_id_practice_owners",
        ),
        ForeignKeyConstraint(
            ["resume_id", "owner_id"],
            ["resumes.id", "resumes.owner_id"],
            ondelete="CASCADE",
            name="fk_interview_sessions_resume_owner_resumes",
        ),
        ForeignKeyConstraint(
            ["resume_revision_id", "resume_id"],
            ["resume_revisions.id", "resume_revisions.resume_id"],
            ondelete="CASCADE",
            name="fk_interview_sessions_revision_resume_revisions",
        ),
        CheckConstraint(
            "status IN ('in_progress', 'completed', 'abandoned')",
            name="status_valid",
        ),
        CheckConstraint(
            "strength_turn_number IS NULL OR (strength_turn_number BETWEEN 1 AND 3)",
            name="strength_turn_valid",
        ),
        CheckConstraint(
            "suggestion_turn_number IS NULL OR (suggestion_turn_number BETWEEN 1 AND 3)",
            name="suggestion_turn_valid",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False, index=True)
    resume_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False, index=True)
    resume_revision_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), nullable=False, index=True
    )
    target_role: Mapped[str] = mapped_column(
        String(255), nullable=False, default="General Software Engineer"
    )
    job_title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    job_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    model_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    strength_turn_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    strength_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    suggestion_turn_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    suggestion_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="in_progress")
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    owner: Mapped[PracticeOwner] = relationship(
        back_populates="interviews",
        foreign_keys=[owner_id],
        overlaps="interviews,resume",
    )
    resume: Mapped[Resume] = relationship(
        back_populates="interviews",
        foreign_keys=[resume_id],
        overlaps="interviews,owner,revision",
    )
    revision: Mapped[ResumeRevision] = relationship(
        back_populates="interviews",
        foreign_keys=[resume_revision_id],
        overlaps="interviews,resume",
    )
    questions: Mapped[list["InterviewQuestion"]] = relationship(
        back_populates="interview_session",
        order_by="InterviewQuestion.turn_number",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class InterviewQuestion(Base):
    """Single ordered question turn within an interview session."""

    __tablename__ = "interview_questions"
    __table_args__ = (
        UniqueConstraint(
            "interview_session_id",
            "turn_number",
            name="uq_interview_questions_session_turn",
        ),
        CheckConstraint("turn_number >= 1", name="turn_number_positive"),
        CheckConstraint("source_page IS NULL OR source_page >= 1", name="source_page_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    interview_session_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("interview_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    turn_number: Mapped[int] = mapped_column(Integer, nullable=False)
    prompt_text: Mapped[str] = mapped_column(Text, nullable=False)
    source_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    source_quote: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    model_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    topic: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    interview_session: Mapped[InterviewSession] = relationship(back_populates="questions")
    answer: Mapped["InterviewAnswer | None"] = relationship(
        back_populates="question",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class InterviewAnswer(Base):
    """Single answer attached to a specific interview question."""

    __tablename__ = "interview_answers"
    __table_args__ = (UniqueConstraint("question_id", name="uq_interview_answers_question_id"),)

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("interview_questions.id", ondelete="CASCADE"),
        nullable=False,
    )
    answer_text: Mapped[str] = mapped_column(Text, nullable=False)
    feedback_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    question: Mapped[InterviewQuestion] = relationship(back_populates="answer")
