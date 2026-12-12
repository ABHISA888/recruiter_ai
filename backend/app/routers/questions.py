from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.data_access import (
    get_resume_for_owner,
    get_resume_revision_by_number_for_owner,
)
from app.db.session import get_db_session
from app.models import PracticeOwner
from app.schemas.questions import GenerateQuestionIn, GenerateQuestionOut
from app.services.grounding import (
    GroundingValidationError,
    MalformedModelOutputError,
    parse_raw_question_output,
    validate_grounded_question,
)
from app.services.question_generator import (
    ProviderTimeoutError,
    ProviderUnavailableError,
    QuestionProvider,
    get_question_provider,
)
from app.session import require_practice_owner

router = APIRouter(prefix="/api", tags=["questions"])

DbSession = Annotated[Session, Depends(get_db_session)]
CurrentOwner = Annotated[PracticeOwner, Depends(require_practice_owner)]
ProviderDep = Annotated[QuestionProvider, Depends(get_question_provider)]


@router.post("/questions/generate", response_model=GenerateQuestionOut)
def generate_grounded_question(
    payload: GenerateQuestionIn,
    owner: CurrentOwner,
    db: DbSession,
    provider: ProviderDep,
) -> GenerateQuestionOut:
    """Generate one evidence-backed interview question from a confirmed resume revision."""
    resume = get_resume_for_owner(db, owner_id=owner.id, resume_id=payload.resume_id)
    if resume is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found.")

    revision = get_resume_revision_by_number_for_owner(
        db,
        owner_id=owner.id,
        resume_id=resume.id,
        revision_number=payload.revision_number,
    )
    if revision is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                f"Confirmed revision {payload.revision_number} was not found for this resume. "
                "Confirm the resume review before generating a question."
            ),
        )

    if revision.pages_snapshot:
        pages = {
            int(item["page_number"]): str(item["text"])
            for item in revision.pages_snapshot
            if str(item.get("text", "")).strip()
        }
    else:
        pages = {1: revision.reviewed_text} if revision.reviewed_text.strip() else {}

    if not pages:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Confirmed revision contains no text to generate a question from.",
        )

    try:
        raw_output = provider.generate_question(
            pages=pages,
            job_title=payload.job_title,
            job_description=payload.job_description,
        )
    except ProviderTimeoutError as exc:
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=exc.detail) from exc
    except ProviderUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=exc.detail
        ) from exc
    except MalformedModelOutputError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=exc.detail) from exc

    try:
        candidate = parse_raw_question_output(raw_output)
    except MalformedModelOutputError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=exc.detail) from exc

    try:
        validated = validate_grounded_question(
            candidate,
            pages=pages,
            job_title=payload.job_title,
            job_description=payload.job_description,
        )
    except GroundingValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=exc.detail,
        ) from exc

    return GenerateQuestionOut(
        question=validated.question,
        source_quote=validated.source_quote,
        page=validated.page,
        model=provider.model_name,
        resume_id=resume.id,
        revision_number=revision.revision_number,
    )
