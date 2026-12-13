from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.data_access import (
    extract_revision_pages,
    get_resume_for_owner,
    get_resume_revision_by_number_for_owner,
)
from app.db.session import get_db_session
from app.models import PracticeOwner
from app.schemas.questions import (
    GenerateQuestionIn,
    GenerateQuestionOut,
    RetrievedExcerptOut,
)
from app.services.grounding import (
    GroundingValidationError,
    MalformedModelOutputError,
)
from app.services.question_generator import (
    ProviderTimeoutError,
    ProviderUnavailableError,
    QuestionProvider,
    get_question_provider,
    invoke_provider_for_excerpts,
)
from app.services.retrieval import NoMatchingEvidenceError, retrieve_relevant_sections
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

    pages = extract_revision_pages(revision)

    if not pages:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Confirmed revision contains no text to generate a question from.",
        )

    try:
        retrieved_excerpts = retrieve_relevant_sections(
            db,
            owner_id=owner.id,
            revision=revision,
            job_title=payload.job_title,
            job_description=payload.job_description,
            topic=payload.topic,
        )
    except NoMatchingEvidenceError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=exc.detail,
        ) from exc
    db.commit()

    try:
        validated, matched_source_id = invoke_provider_for_excerpts(
            provider,
            pages=pages,
            retrieved_excerpts=retrieved_excerpts,
            job_title=payload.job_title,
            job_description=payload.job_description,
            topic=payload.topic,
            use_interview_method=False,
        )
    except ProviderTimeoutError as exc:
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=exc.detail) from exc
    except ProviderUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=exc.detail
        ) from exc
    except MalformedModelOutputError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=exc.detail) from exc
    except GroundingValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=exc.detail,
        ) from exc

    return GenerateQuestionOut(
        question=validated.question,
        source_quote=validated.source_quote,
        page=validated.page,
        source_id=matched_source_id,
        retrieved_sources=[
            RetrievedExcerptOut(
                source_id=item.source_id,
                page=item.page_number,
                text=item.section_text,
                rank=item.rank,
            )
            for item in retrieved_excerpts
        ],
        model=provider.model_name,
        resume_id=resume.id,
        revision_number=revision.revision_number,
    )
