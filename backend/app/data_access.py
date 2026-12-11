import hashlib
import uuid
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models import (
    InterviewAnswer,
    InterviewQuestion,
    InterviewSession,
    PracticeOwner,
    Resume,
    ResumePage,
    ResumeRevision,
)


def hash_session_token(session_token: str) -> str:
    """Return a deterministic SHA-256 hex digest for an anonymous session token."""
    normalized = session_token.strip()
    if not normalized:
        raise ValueError("session_token must not be empty")
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def get_or_create_practice_owner(db: Session, *, session_token: str) -> PracticeOwner:
    """Return the anonymous owner for a session token, creating one if absent."""
    token_hash = hash_session_token(session_token)
    owner = db.scalar(select(PracticeOwner).where(PracticeOwner.session_token_hash == token_hash))
    if owner is not None:
        return owner

    owner = PracticeOwner(session_token_hash=token_hash)
    db.add(owner)
    db.flush()
    return owner


def create_resume_with_revision(
    db: Session,
    *,
    owner_id: uuid.UUID,
    title: str,
    pages: Sequence[tuple[int, str]],
    reviewed_text: str,
    review_notes: str | None = None,
    source_filename: str | None = None,
    sha256_checksum: str | None = None,
) -> tuple[Resume, ResumeRevision]:
    """Create a resume, its numbered pages, and initial revision 1 for an owner."""
    resume = Resume(
        owner_id=owner_id,
        title=title,
        source_filename=source_filename,
        sha256_checksum=sha256_checksum,
        page_count=len(pages),
    )
    db.add(resume)
    db.flush()

    for page_number, extracted_text in pages:
        db.add(
            ResumePage(
                resume_id=resume.id,
                page_number=page_number,
                extracted_text=extracted_text,
            )
        )

    revision = ResumeRevision(
        resume_id=resume.id,
        revision_number=1,
        reviewed_text=reviewed_text,
        review_notes=review_notes,
    )
    db.add(revision)
    db.flush()
    return resume, revision


def list_resumes_for_owner(db: Session, *, owner_id: uuid.UUID) -> list[Resume]:
    """List resumes owned by the given practice owner, newest first."""
    stmt = (
        select(Resume)
        .where(Resume.owner_id == owner_id)
        .order_by(Resume.created_at.desc(), Resume.id.desc())
    )
    return list(db.scalars(stmt).all())


def get_resume_for_owner(
    db: Session,
    *,
    owner_id: uuid.UUID,
    resume_id: uuid.UUID,
) -> Resume | None:
    """Fetch a resume with its pages and revisions only if owned by owner_id."""
    stmt = (
        select(Resume)
        .where(Resume.id == resume_id, Resume.owner_id == owner_id)
        .options(selectinload(Resume.pages), selectinload(Resume.revisions))
    )
    return db.scalar(stmt)


def add_resume_revision(
    db: Session,
    *,
    owner_id: uuid.UUID,
    resume_id: uuid.UUID,
    reviewed_text: str,
    review_notes: str | None = None,
) -> ResumeRevision | None:
    """Append a new numbered revision snapshot to an owner's resume."""
    resume = db.scalar(select(Resume).where(Resume.id == resume_id, Resume.owner_id == owner_id))
    if resume is None:
        return None

    latest_revision = db.scalar(
        select(func.coalesce(func.max(ResumeRevision.revision_number), 0)).where(
            ResumeRevision.resume_id == resume.id
        )
    )
    revision = ResumeRevision(
        resume_id=resume.id,
        revision_number=int(latest_revision or 0) + 1,
        reviewed_text=reviewed_text,
        review_notes=review_notes,
    )
    db.add(revision)
    db.flush()
    return revision


def delete_resume_for_owner(
    db: Session,
    *,
    owner_id: uuid.UUID,
    resume_id: uuid.UUID,
) -> bool:
    """Delete a resume (and cascaded dependents) only if owned by owner_id."""
    resume = db.scalar(select(Resume).where(Resume.id == resume_id, Resume.owner_id == owner_id))
    if resume is None:
        return False

    db.delete(resume)
    db.flush()
    return True


def create_interview_session(
    db: Session,
    *,
    owner_id: uuid.UUID,
    resume_id: uuid.UUID,
    resume_revision_id: uuid.UUID,
    target_role: str = "General Software Engineer",
) -> InterviewSession | None:
    """Start an interview pinned to a specific resume revision owned by owner_id."""
    revision = db.scalar(
        select(ResumeRevision)
        .join(Resume, ResumeRevision.resume_id == Resume.id)
        .where(
            ResumeRevision.id == resume_revision_id,
            ResumeRevision.resume_id == resume_id,
            Resume.owner_id == owner_id,
        )
    )
    if revision is None:
        return None

    interview = InterviewSession(
        owner_id=owner_id,
        resume_id=resume_id,
        resume_revision_id=revision.id,
        target_role=target_role,
    )
    db.add(interview)
    db.flush()
    return interview


def get_interview_session_for_owner(
    db: Session,
    *,
    owner_id: uuid.UUID,
    interview_id: uuid.UUID,
) -> InterviewSession | None:
    """Fetch an interview session, its pinned revision, and Q&A history for owner_id."""
    stmt = (
        select(InterviewSession)
        .where(InterviewSession.id == interview_id, InterviewSession.owner_id == owner_id)
        .options(
            selectinload(InterviewSession.revision),
            selectinload(InterviewSession.questions).selectinload(InterviewQuestion.answer),
        )
    )
    return db.scalar(stmt)


def add_interview_question(
    db: Session,
    *,
    owner_id: uuid.UUID,
    interview_id: uuid.UUID,
    turn_number: int,
    prompt_text: str,
    topic: str | None = None,
) -> InterviewQuestion | None:
    """Add an ordered question turn to an owner's interview session."""
    interview = db.scalar(
        select(InterviewSession).where(
            InterviewSession.id == interview_id,
            InterviewSession.owner_id == owner_id,
        )
    )
    if interview is None:
        return None

    question = InterviewQuestion(
        interview_session_id=interview.id,
        turn_number=turn_number,
        prompt_text=prompt_text,
        topic=topic,
    )
    db.add(question)
    db.flush()
    return question


def add_interview_answer(
    db: Session,
    *,
    owner_id: uuid.UUID,
    question_id: uuid.UUID,
    answer_text: str,
    feedback_text: str | None = None,
) -> InterviewAnswer | None:
    """Attach a single answer to a question belonging to owner_id's interview."""
    question = db.scalar(
        select(InterviewQuestion)
        .join(InterviewSession, InterviewQuestion.interview_session_id == InterviewSession.id)
        .where(
            InterviewQuestion.id == question_id,
            InterviewSession.owner_id == owner_id,
        )
    )
    if question is None:
        return None

    answer = InterviewAnswer(
        question_id=question.id,
        answer_text=answer_text,
        feedback_text=feedback_text,
    )
    db.add(answer)
    db.flush()
    return answer
