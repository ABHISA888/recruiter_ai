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
from app.services.retrieval import extract_revision_pages_map, index_revision_sections


def hash_session_token(session_token: str) -> str:
    """Return a deterministic SHA-256 hex digest for an anonymous session token."""
    normalized = session_token.strip()
    if not normalized:
        raise ValueError("session_token must not be empty")
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def get_practice_owner_by_token(db: Session, *, session_token: str) -> PracticeOwner | None:
    """Resolve an existing anonymous owner from a server-issued session token."""
    try:
        token_hash = hash_session_token(session_token)
    except ValueError:
        return None
    return db.scalar(select(PracticeOwner).where(PracticeOwner.session_token_hash == token_hash))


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


def create_draft_resume(
    db: Session,
    *,
    owner_id: uuid.UUID,
    title: str,
    pages: Sequence[tuple[int, str, bool]],
    source_filename: str | None = None,
    sha256_checksum: str | None = None,
) -> Resume:
    """Create a draft resume with numbered extracted pages and no confirmed revision yet."""
    resume = Resume(
        owner_id=owner_id,
        title=title,
        status="draft",
        source_filename=source_filename,
        sha256_checksum=sha256_checksum,
        page_count=len(pages),
    )
    db.add(resume)
    db.flush()

    for page_number, extracted_text, is_blank in pages:
        db.add(
            ResumePage(
                resume_id=resume.id,
                page_number=page_number,
                extracted_text=extracted_text,
                draft_text=extracted_text,
                is_blank=is_blank,
            )
        )

    db.flush()
    db.refresh(resume)
    return resume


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
    """Create a confirmed resume, its numbered pages, and initial revision 1 for an owner."""
    resume = Resume(
        owner_id=owner_id,
        title=title,
        status="confirmed",
        source_filename=source_filename,
        sha256_checksum=sha256_checksum,
        page_count=len(pages),
    )
    db.add(resume)
    db.flush()

    pages_snapshot: list[dict[str, int | str]] = []
    for page_number, extracted_text in pages:
        db.add(
            ResumePage(
                resume_id=resume.id,
                page_number=page_number,
                extracted_text=extracted_text,
                draft_text=extracted_text,
                is_blank=not extracted_text.strip(),
            )
        )
        pages_snapshot.append({"page_number": page_number, "text": extracted_text})

    revision = ResumeRevision(
        resume_id=resume.id,
        revision_number=1,
        reviewed_text=reviewed_text,
        review_notes=review_notes,
        pages_snapshot=pages_snapshot,
    )
    db.add(revision)
    db.flush()
    index_revision_sections(db, owner_id=owner_id, resume_id=resume.id, revision=revision)
    return resume, revision


def list_resumes_for_owner(db: Session, *, owner_id: uuid.UUID) -> list[Resume]:
    """List resumes owned by the given practice owner, newest first."""
    stmt = (
        select(Resume)
        .where(Resume.owner_id == owner_id)
        .options(selectinload(Resume.revisions))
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


def update_resume_page_draft(
    db: Session,
    *,
    owner_id: uuid.UUID,
    resume_id: uuid.UUID,
    page_number: int,
    draft_text: str,
) -> tuple[Resume | None, ResumePage | None]:
    """Update draft text for one page while preserving original extraction and revisions."""
    resume = get_resume_for_owner(db, owner_id=owner_id, resume_id=resume_id)
    if resume is None:
        return None, None

    target_page = next((page for page in resume.pages if page.page_number == page_number), None)
    if target_page is None:
        return resume, None

    target_page.draft_text = draft_text
    resume.status = "draft"
    db.flush()
    return resume, target_page


def confirm_resume_revision(
    db: Session,
    *,
    owner_id: uuid.UUID,
    resume_id: uuid.UUID,
    review_notes: str | None = None,
) -> tuple[Resume, ResumeRevision, bool] | None:
    """Confirm current draft pages into an immutable revision, idempotently when unchanged."""
    resume = get_resume_for_owner(db, owner_id=owner_id, resume_id=resume_id)
    if resume is None:
        return None

    pages_snapshot: list[dict[str, int | str]] = [
        {"page_number": page.page_number, "text": page.draft_text} for page in resume.pages
    ]
    non_empty_pages = [page.draft_text for page in resume.pages if page.draft_text.strip()]
    if not non_empty_pages:
        raise ValueError("Cannot confirm an empty resume. At least one page must contain text.")

    if resume.revisions:
        latest = resume.revisions[-1]
        notes_unchanged = review_notes is None or review_notes == latest.review_notes
        if latest.pages_snapshot == pages_snapshot and notes_unchanged:
            if resume.status != "confirmed":
                resume.status = "confirmed"
                db.flush()
            index_revision_sections(db, owner_id=owner_id, resume_id=resume.id, revision=latest)
            return resume, latest, False

    next_number = (resume.revisions[-1].revision_number if resume.revisions else 0) + 1
    combined_text = "\n\n".join(non_empty_pages)
    revision = ResumeRevision(
        resume_id=resume.id,
        revision_number=next_number,
        reviewed_text=combined_text,
        review_notes=review_notes,
        pages_snapshot=pages_snapshot,
    )
    db.add(revision)
    resume.status = "confirmed"
    db.flush()
    index_revision_sections(db, owner_id=owner_id, resume_id=resume.id, revision=revision)
    db.refresh(resume)
    return resume, revision, True


def get_resume_revision_by_number_for_owner(
    db: Session,
    *,
    owner_id: uuid.UUID,
    resume_id: uuid.UUID,
    revision_number: int,
) -> ResumeRevision | None:
    """Fetch a specific confirmed revision only if the parent resume belongs to owner_id."""
    stmt = (
        select(ResumeRevision)
        .join(Resume, ResumeRevision.resume_id == Resume.id)
        .where(
            ResumeRevision.resume_id == resume_id,
            ResumeRevision.revision_number == revision_number,
            Resume.owner_id == owner_id,
        )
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
    index_revision_sections(db, owner_id=owner_id, resume_id=resume.id, revision=revision)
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


def extract_revision_pages(revision: ResumeRevision) -> dict[int, str]:
    """Return non-empty 1-based page text mapping from a confirmed resume revision."""
    return extract_revision_pages_map(revision)


def create_interview_session(
    db: Session,
    *,
    owner_id: uuid.UUID,
    resume_id: uuid.UUID,
    resume_revision_id: uuid.UUID,
    target_role: str = "General Software Engineer",
    job_title: str | None = None,
    job_description: str | None = None,
    model_name: str | None = None,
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
        job_title=job_title,
        job_description=job_description,
        model_name=model_name,
    )
    db.add(interview)
    db.flush()
    return interview


def list_interview_sessions_for_owner(
    db: Session,
    *,
    owner_id: uuid.UUID,
    resume_id: uuid.UUID | None = None,
) -> list[InterviewSession]:
    """List interview sessions owned by owner_id, newest first."""
    stmt = select(InterviewSession).where(InterviewSession.owner_id == owner_id)
    if resume_id is not None:
        stmt = stmt.where(InterviewSession.resume_id == resume_id)
    stmt = stmt.options(
        selectinload(InterviewSession.revision),
        selectinload(InterviewSession.questions).selectinload(InterviewQuestion.answer),
    ).order_by(InterviewSession.started_at.desc(), InterviewSession.id.desc())
    return list(db.scalars(stmt).all())


def get_interview_session_for_owner(
    db: Session,
    *,
    owner_id: uuid.UUID,
    interview_id: uuid.UUID,
    for_update: bool = False,
) -> InterviewSession | None:
    """Fetch an interview session, its pinned revision, and Q&A history for owner_id."""
    stmt = (
        select(InterviewSession)
        .where(InterviewSession.id == interview_id, InterviewSession.owner_id == owner_id)
        .options(
            selectinload(InterviewSession.revision),
            selectinload(InterviewSession.questions).selectinload(InterviewQuestion.answer),
        )
        .execution_options(populate_existing=True)
    )
    if for_update:
        stmt = stmt.with_for_update()
    return db.scalar(stmt)


def add_interview_question(
    db: Session,
    *,
    owner_id: uuid.UUID,
    interview_id: uuid.UUID,
    turn_number: int,
    prompt_text: str,
    topic: str | None = None,
    source_id: str | None = None,
    source_quote: str | None = None,
    source_page: int | None = None,
    model_name: str | None = None,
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
        source_id=source_id,
        source_quote=source_quote,
        source_page=source_page,
        model_name=model_name,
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
    idempotency_key: str | None = None,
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
        idempotency_key=idempotency_key,
    )
    db.add(answer)
    db.flush()
    return answer
