import uuid
from pathlib import Path as FilePath
from typing import Annotated

from fastapi import (
    APIRouter,
    Body,
    Depends,
    File,
    Form,
    HTTPException,
    Path,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session

from app.data_access import (
    confirm_resume_revision,
    create_draft_resume,
    delete_resume_for_owner,
    get_resume_for_owner,
    get_resume_revision_by_number_for_owner,
    list_resumes_for_owner,
    update_resume_page_draft,
)
from app.db.session import get_db_session
from app.models import PracticeOwner, Resume, ResumePage, ResumeRevision
from app.schemas.resumes import (
    ConfirmResumeIn,
    ConfirmResumeOut,
    ResumeDetailOut,
    ResumeListOut,
    ResumePageOut,
    ResumeRevisionOut,
    ResumeSectionListOut,
    ResumeSectionOut,
    ResumeSummaryOut,
    RevisionPageOut,
    SessionStatusOut,
    UpdatePageDraftIn,
    UpdatePageDraftOut,
)
from app.services.pdf_parser import PdfValidationError, read_and_parse_pdf
from app.services.retrieval import (
    NoMatchingEvidenceError,
    index_revision_sections,
    retrieve_relevant_sections,
)
from app.session import get_or_issue_owner, require_practice_owner, set_session_cookie

router = APIRouter(prefix="/api", tags=["resumes"])

DbSession = Annotated[Session, Depends(get_db_session)]
CurrentOwner = Annotated[PracticeOwner, Depends(require_practice_owner)]


def _sanitize_filename(raw_filename: str | None) -> str | None:
    if not raw_filename:
        return None
    name = FilePath(raw_filename).name.strip()
    return name[:255] if name else None


def _resolve_resume_title(raw_title: str | None, safe_filename: str | None) -> str:
    if raw_title and raw_title.strip():
        return raw_title.strip()[:255]
    if safe_filename:
        stem = FilePath(safe_filename).stem.strip()
        if stem:
            return stem[:255]
    return "Untitled Resume"


def _to_page_out(page: ResumePage) -> ResumePageOut:
    return ResumePageOut(
        page_number=page.page_number,
        extracted_text=page.extracted_text,
        draft_text=page.draft_text,
        is_blank=page.is_blank,
        is_modified=page.draft_text != page.extracted_text,
    )


def _to_revision_out(revision: ResumeRevision) -> ResumeRevisionOut:
    snapshot = revision.pages_snapshot or []
    pages = [
        RevisionPageOut(page_number=int(item["page_number"]), text=str(item["text"]))
        for item in snapshot
    ]
    return ResumeRevisionOut(
        id=revision.id,
        revision_number=revision.revision_number,
        reviewed_text=revision.reviewed_text,
        review_notes=revision.review_notes,
        pages=pages,
        created_at=revision.created_at,
    )


def _to_resume_detail(resume: Resume) -> ResumeDetailOut:
    warnings = [
        f"Page {page.page_number} contains no extractable text (blank or scanned)."
        for page in resume.pages
        if page.is_blank
    ]
    latest_rev = resume.revisions[-1].revision_number if resume.revisions else None
    return ResumeDetailOut(
        id=resume.id,
        title=resume.title,
        status=resume.status,
        page_count=resume.page_count,
        warnings=warnings,
        pages=[_to_page_out(page) for page in resume.pages],
        latest_revision_number=latest_rev,
        revisions=[_to_revision_out(rev) for rev in resume.revisions],
        created_at=resume.created_at,
        updated_at=resume.updated_at,
    )


@router.post("/sessions", response_model=SessionStatusOut, status_code=status.HTTP_201_CREATED)
def initialize_session(
    request: Request,
    response: Response,
    db: DbSession,
) -> SessionStatusOut:
    """Ensure the caller holds a server-issued anonymous practice session cookie."""
    _, new_token = get_or_issue_owner(request, db)
    if new_token is not None:
        db.commit()
        set_session_cookie(response, new_token, secure=request.url.scheme == "https")
    else:
        response.status_code = status.HTTP_200_OK
    return SessionStatusOut(session_active=True)


@router.post("/resumes", response_model=ResumeDetailOut, status_code=status.HTTP_201_CREATED)
async def upload_resume(
    request: Request,
    response: Response,
    file: Annotated[UploadFile, File(...)],
    db: DbSession,
    title: Annotated[str | None, Form()] = None,
) -> ResumeDetailOut:
    """Upload one text-based PDF, extract numbered pages, and create a draft resume."""
    safe_filename = _sanitize_filename(file.filename)
    try:
        parsed = await read_and_parse_pdf(file)
    except PdfValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    resolved_title = _resolve_resume_title(title, safe_filename)
    owner, new_token = get_or_issue_owner(request, db)
    resume = create_draft_resume(
        db,
        owner_id=owner.id,
        title=resolved_title,
        pages=[(page.page_number, page.text, page.is_blank) for page in parsed.pages],
        source_filename=safe_filename,
        sha256_checksum=parsed.sha256_checksum,
    )
    db.commit()
    loaded = get_resume_for_owner(db, owner_id=owner.id, resume_id=resume.id)
    assert loaded is not None

    if new_token is not None:
        set_session_cookie(response, new_token, secure=request.url.scheme == "https")

    return _to_resume_detail(loaded)


@router.get("/resumes", response_model=ResumeListOut)
def list_resumes(
    owner: CurrentOwner,
    db: DbSession,
) -> ResumeListOut:
    """List resumes owned by the caller's anonymous session."""
    resumes = list_resumes_for_owner(db, owner_id=owner.id)
    summaries = [
        ResumeSummaryOut(
            id=resume.id,
            title=resume.title,
            status=resume.status,
            page_count=resume.page_count,
            latest_revision_number=(
                resume.revisions[-1].revision_number if resume.revisions else None
            ),
            created_at=resume.created_at,
            updated_at=resume.updated_at,
        )
        for resume in resumes
    ]
    return ResumeListOut(resumes=summaries)


@router.get("/resumes/{resume_id}", response_model=ResumeDetailOut)
def get_resume(
    resume_id: uuid.UUID,
    owner: CurrentOwner,
    db: DbSession,
) -> ResumeDetailOut:
    """Fetch one resume, its extracted and draft pages, and saved revisions."""
    resume = get_resume_for_owner(db, owner_id=owner.id, resume_id=resume_id)
    if resume is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found.")
    return _to_resume_detail(resume)


@router.patch(
    "/resumes/{resume_id}/pages/{page_number}",
    response_model=UpdatePageDraftOut,
)
def update_draft_page(
    resume_id: uuid.UUID,
    payload: UpdatePageDraftIn,
    page_number: Annotated[int, Path(ge=1)],
    owner: CurrentOwner,
    db: DbSession,
) -> UpdatePageDraftOut:
    """Edit the draft text for one numbered page while keeping original extraction."""
    resume, page = update_resume_page_draft(
        db,
        owner_id=owner.id,
        resume_id=resume_id,
        page_number=page_number,
        draft_text=payload.draft_text,
    )
    if resume is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found.")
    if page is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Page {page_number} was not found on this resume.",
        )

    db.commit()
    return UpdatePageDraftOut(
        resume_id=resume.id,
        status=resume.status,
        page=_to_page_out(page),
    )


@router.post("/resumes/{resume_id}/confirm", response_model=ConfirmResumeOut)
def confirm_resume(
    resume_id: uuid.UUID,
    owner: CurrentOwner,
    db: DbSession,
    payload: Annotated[ConfirmResumeIn | None, Body()] = None,
) -> ConfirmResumeOut:
    """Confirm current draft pages as an immutable revision snapshot."""
    review_notes = payload.review_notes if payload is not None else None
    try:
        result = confirm_resume_revision(
            db,
            owner_id=owner.id,
            resume_id=resume_id,
            review_notes=review_notes,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found.")

    resume, revision, created_new_revision = result
    db.commit()
    return ConfirmResumeOut(
        resume_id=resume.id,
        status=resume.status,
        created_new_revision=created_new_revision,
        revision=_to_revision_out(revision),
    )


@router.get(
    "/resumes/{resume_id}/revisions/{revision_number}",
    response_model=ResumeRevisionOut,
)
def get_resume_revision(
    resume_id: uuid.UUID,
    revision_number: Annotated[int, Path(ge=1)],
    owner: CurrentOwner,
    db: DbSession,
) -> ResumeRevisionOut:
    """Retrieve a specific confirmed revision snapshot owned by the caller."""
    revision = get_resume_revision_by_number_for_owner(
        db,
        owner_id=owner.id,
        resume_id=resume_id,
        revision_number=revision_number,
    )
    if revision is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Revision not found.")
    return _to_revision_out(revision)


@router.get(
    "/resumes/{resume_id}/revisions/{revision_number}/sections",
    response_model=ResumeSectionListOut,
)
def get_resume_revision_sections(
    resume_id: uuid.UUID,
    revision_number: Annotated[int, Path(ge=1)],
    owner: CurrentOwner,
    db: DbSession,
    q: Annotated[str | None, Query(max_length=500)] = None,
) -> ResumeSectionListOut:
    """List or retrieve PostgreSQL FTS-indexed sections for a confirmed revision."""
    revision = get_resume_revision_by_number_for_owner(
        db,
        owner_id=owner.id,
        resume_id=resume_id,
        revision_number=revision_number,
    )
    if revision is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Revision not found.")

    if q is not None and q.strip():
        try:
            retrieved = retrieve_relevant_sections(
                db,
                owner_id=owner.id,
                revision=revision,
                topic=q.strip(),
            )
        except NoMatchingEvidenceError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=exc.detail,
            ) from exc
        db.commit()
        return ResumeSectionListOut(
            resume_id=resume_id,
            revision_number=revision_number,
            sections=[
                ResumeSectionOut(
                    source_id=item.source_id,
                    page=item.page_number,
                    text=item.section_text,
                    rank=item.rank,
                )
                for item in retrieved
            ],
        )

    indexed = index_revision_sections(
        db,
        owner_id=owner.id,
        resume_id=resume_id,
        revision=revision,
    )
    db.commit()
    return ResumeSectionListOut(
        resume_id=resume_id,
        revision_number=revision_number,
        sections=[
            ResumeSectionOut(
                source_id=sec.source_id,
                section_index=sec.section_index,
                page=sec.page_number,
                text=sec.section_text,
            )
            for sec in indexed
        ],
    )


@router.delete("/resumes/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resume(
    resume_id: uuid.UUID,
    owner: CurrentOwner,
    db: DbSession,
) -> Response:
    """Delete one owner-scoped resume and cascade its dependent records."""
    deleted = delete_resume_for_owner(db, owner_id=owner.id, resume_id=resume_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found.")
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
