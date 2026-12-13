import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.data_access import (
    add_interview_answer,
    add_interview_question,
    create_interview_session,
    extract_revision_pages,
    get_interview_session_for_owner,
    get_resume_for_owner,
    get_resume_revision_by_number_for_owner,
    list_interview_sessions_for_owner,
)
from app.db.session import get_db_session
from app.models import (
    InterviewQuestion,
    InterviewSession,
    PracticeOwner,
    ResumeRevision,
)
from app.schemas.interviews import (
    InterviewAnswerOut,
    InterviewFeedbackItemOut,
    InterviewFeedbackOut,
    InterviewListOut,
    InterviewSessionOut,
    InterviewSummaryOut,
    InterviewTurnOut,
    RawInterviewFeedbackOut,
    StartInterviewIn,
    SubmitAnswerIn,
)
from app.schemas.questions import RawGroundedQuestionOut
from app.services.grounding import (
    GroundingValidationError,
    MalformedModelOutputError,
    parse_raw_feedback_output,
    validate_interview_feedback,
)
from app.services.question_generator import (
    PriorTurnContext,
    ProviderTimeoutError,
    ProviderUnavailableError,
    QuestionProvider,
    get_question_provider,
    invoke_provider_for_excerpts,
)
from app.services.retrieval import NoMatchingEvidenceError, retrieve_relevant_sections
from app.session import require_practice_owner

MAX_INTERVIEW_QUESTIONS = 3

router = APIRouter(prefix="/api", tags=["interviews"])

DbSession = Annotated[Session, Depends(get_db_session)]
CurrentOwner = Annotated[PracticeOwner, Depends(require_practice_owner)]
ProviderDep = Annotated[QuestionProvider, Depends(get_question_provider)]


def _normalize_optional_text(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def _resolve_idempotency_key(
    body_key: str | None,
    header_key: str | None,
) -> str | None:
    if body_key is not None:
        return body_key
    if header_key is None:
        return None
    stripped = header_key.strip()
    if not stripped:
        return None
    if len(stripped) > 128:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Idempotency-Key header must not exceed 128 characters.",
        )
    return stripped


def _to_turn_out(question: InterviewQuestion) -> InterviewTurnOut:
    answer_out = (
        InterviewAnswerOut(
            id=question.answer.id,
            answer_text=question.answer.answer_text,
            created_at=question.answer.created_at,
        )
        if question.answer is not None
        else None
    )
    return InterviewTurnOut(
        id=question.id,
        turn_number=question.turn_number,
        prompt_text=question.prompt_text,
        source_id=question.source_id,
        source_quote=question.source_quote,
        page=question.source_page,
        model=question.model_name,
        created_at=question.created_at,
        answer=answer_out,
    )


def _build_feedback_out(
    interview: InterviewSession,
    turns_by_number: dict[int, InterviewQuestion],
) -> InterviewFeedbackOut | None:
    if (
        interview.status != "completed"
        or interview.strength_text is None
        or interview.strength_turn_number is None
        or interview.suggestion_text is None
        or interview.suggestion_turn_number is None
    ):
        return None

    strength_q = turns_by_number.get(interview.strength_turn_number)
    suggestion_q = turns_by_number.get(interview.suggestion_turn_number)
    if (
        strength_q is None
        or strength_q.answer is None
        or suggestion_q is None
        or suggestion_q.answer is None
    ):
        return None

    return InterviewFeedbackOut(
        strength=InterviewFeedbackItemOut(
            text=interview.strength_text,
            turn_number=strength_q.turn_number,
            question_id=strength_q.id,
            answer_id=strength_q.answer.id,
        ),
        suggestion=InterviewFeedbackItemOut(
            text=interview.suggestion_text,
            turn_number=suggestion_q.turn_number,
            question_id=suggestion_q.id,
            answer_id=suggestion_q.answer.id,
        ),
    )


def _to_session_out(interview: InterviewSession) -> InterviewSessionOut:
    ordered_questions = sorted(interview.questions, key=lambda q: q.turn_number)
    turns_by_number = {q.turn_number: q for q in ordered_questions}
    answered_count = sum(1 for q in ordered_questions if q.answer is not None)
    unanswered = next((q for q in ordered_questions if q.answer is None), None)
    current_question = (
        _to_turn_out(unanswered)
        if interview.status == "in_progress" and unanswered is not None
        else None
    )
    needs_retry = (
        interview.status == "in_progress"
        and len(ordered_questions) > 0
        and ordered_questions[-1].answer is not None
    )

    return InterviewSessionOut(
        id=interview.id,
        resume_id=interview.resume_id,
        resume_revision_id=interview.resume_revision_id,
        revision_number=interview.revision.revision_number,
        job_title=interview.job_title,
        job_description=interview.job_description,
        target_role=interview.target_role,
        status=interview.status,
        total_questions=MAX_INTERVIEW_QUESTIONS,
        answered_count=answered_count,
        current_question=current_question,
        needs_retry=needs_retry,
        turns=[_to_turn_out(q) for q in ordered_questions],
        feedback=_build_feedback_out(interview, turns_by_number),
        started_at=interview.started_at,
        completed_at=interview.completed_at,
    )


def _to_summary_out(interview: InterviewSession) -> InterviewSummaryOut:
    ordered_questions = sorted(interview.questions, key=lambda q: q.turn_number)
    answered_count = sum(1 for q in ordered_questions if q.answer is not None)
    needs_retry = (
        interview.status == "in_progress"
        and len(ordered_questions) > 0
        and ordered_questions[-1].answer is not None
    )
    return InterviewSummaryOut(
        id=interview.id,
        resume_id=interview.resume_id,
        resume_revision_id=interview.resume_revision_id,
        revision_number=interview.revision.revision_number,
        target_role=interview.target_role,
        status=interview.status,
        answered_count=answered_count,
        total_questions=MAX_INTERVIEW_QUESTIONS,
        needs_retry=needs_retry,
        started_at=interview.started_at,
        completed_at=interview.completed_at,
    )


def _build_prior_turns(questions: list[InterviewQuestion]) -> list[PriorTurnContext]:
    ordered = sorted(questions, key=lambda q: q.turn_number)
    return [
        PriorTurnContext(
            turn_number=q.turn_number,
            question=q.prompt_text,
            source_quote=q.source_quote,
            answer_text=q.answer.answer_text if q.answer is not None else None,
        )
        for q in ordered
    ]


def _generate_validated_question(
    db: Session,
    *,
    owner_id: uuid.UUID,
    revision: ResumeRevision,
    provider: QuestionProvider,
    pages: dict[int, str],
    turn_number: int,
    prior_turns: list[PriorTurnContext],
    job_title: str | None,
    job_description: str | None,
    topic: str | None = None,
) -> tuple[RawGroundedQuestionOut, str]:
    try:
        retrieved_excerpts = retrieve_relevant_sections(
            db,
            owner_id=owner_id,
            revision=revision,
            job_title=job_title,
            job_description=job_description,
            topic=topic,
        )
    except NoMatchingEvidenceError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=exc.detail,
        ) from exc

    try:
        return invoke_provider_for_excerpts(
            provider,
            pages=pages,
            retrieved_excerpts=retrieved_excerpts,
            job_title=job_title,
            job_description=job_description,
            topic=topic,
            turn_number=turn_number,
            prior_turns=prior_turns,
            use_interview_method=True,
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


def _generate_validated_feedback(
    provider: QuestionProvider,
    *,
    pages: dict[int, str],
    turns: list[PriorTurnContext],
    job_title: str | None,
    job_description: str | None,
) -> RawInterviewFeedbackOut:
    if not hasattr(provider, "generate_interview_feedback"):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Configured question provider does not support interview feedback generation.",
        )

    try:
        raw_output = provider.generate_interview_feedback(
            pages=pages,
            turns=turns,
            job_title=job_title,
            job_description=job_description,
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
        candidate = parse_raw_feedback_output(raw_output)
    except MalformedModelOutputError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=exc.detail) from exc

    valid_turns = {turn.turn_number for turn in turns if turn.answer_text is not None}
    try:
        return validate_interview_feedback(candidate, valid_turns=valid_turns)
    except GroundingValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=exc.detail,
        ) from exc


def _advance_interview_after_answered_turn(
    db: Session,
    *,
    owner_id: uuid.UUID,
    interview_id: uuid.UUID,
    provider: QuestionProvider,
    topic: str | None = None,
) -> InterviewSessionOut:
    """Generate the next question (turn 2 or 3) or final feedback after an answer is committed."""
    interview = get_interview_session_for_owner(db, owner_id=owner_id, interview_id=interview_id)
    if interview is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found."
        )

    ordered = sorted(interview.questions, key=lambda q: q.turn_number)
    if not ordered or ordered[-1].answer is None:
        return _to_session_out(interview)

    pages = extract_revision_pages(interview.revision)
    prior_turns = _build_prior_turns(ordered)
    last_turn_number = ordered[-1].turn_number

    if last_turn_number < MAX_INTERVIEW_QUESTIONS:
        next_turn = last_turn_number + 1
        validated, source_id = _generate_validated_question(
            db,
            owner_id=owner_id,
            revision=interview.revision,
            provider=provider,
            pages=pages,
            turn_number=next_turn,
            prior_turns=prior_turns,
            job_title=interview.job_title,
            job_description=interview.job_description,
            topic=topic,
        )

        locked = get_interview_session_for_owner(
            db, owner_id=owner_id, interview_id=interview_id, for_update=True
        )
        if locked is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found."
            )

        existing_next = next(
            (q for q in locked.questions if q.turn_number == next_turn),
            None,
        )
        if existing_next is None:
            add_interview_question(
                db,
                owner_id=owner_id,
                interview_id=locked.id,
                turn_number=next_turn,
                prompt_text=validated.question,
                topic=topic,
                source_id=source_id,
                source_quote=validated.source_quote,
                source_page=validated.page,
                model_name=provider.model_name,
            )
        db.commit()
    else:
        feedback = _generate_validated_feedback(
            provider,
            pages=pages,
            turns=prior_turns,
            job_title=interview.job_title,
            job_description=interview.job_description,
        )

        locked = get_interview_session_for_owner(
            db, owner_id=owner_id, interview_id=interview_id, for_update=True
        )
        if locked is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found."
            )

        if locked.status != "completed":
            locked.strength_turn_number = feedback.strength_turn_number
            locked.strength_text = feedback.strength
            locked.suggestion_turn_number = feedback.suggestion_turn_number
            locked.suggestion_text = feedback.suggestion
            locked.status = "completed"
            locked.completed_at = datetime.now(UTC)

            turns_by_num = {q.turn_number: q for q in locked.questions}
            strength_q = turns_by_num.get(feedback.strength_turn_number)
            suggestion_q = turns_by_num.get(feedback.suggestion_turn_number)
            if strength_q is not None and strength_q.answer is not None:
                strength_q.answer.feedback_text = f"Strength: {feedback.strength}"
            if suggestion_q is not None and suggestion_q.answer is not None:
                if suggestion_q.turn_number == feedback.strength_turn_number:
                    suggestion_q.answer.feedback_text = (
                        f"Strength: {feedback.strength}\n"
                        f"Suggestion: {feedback.suggestion}"
                    )
                else:
                    suggestion_q.answer.feedback_text = f"Suggestion: {feedback.suggestion}"
        db.commit()

    refreshed = get_interview_session_for_owner(db, owner_id=owner_id, interview_id=interview_id)
    assert refreshed is not None
    return _to_session_out(refreshed)


def _is_turn_resolved(interview: InterviewSession, question: InterviewQuestion) -> bool:
    if question.turn_number < MAX_INTERVIEW_QUESTIONS:
        return any(q.turn_number == question.turn_number + 1 for q in interview.questions)
    return interview.status == "completed"


@router.post("/interviews", response_model=InterviewSessionOut, status_code=status.HTTP_201_CREATED)
def start_interview(
    payload: StartInterviewIn,
    owner: CurrentOwner,
    db: DbSession,
    provider: ProviderDep,
) -> InterviewSessionOut:
    """Start a 3-question interview pinned to a confirmed resume revision and return Q1."""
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
                "Confirm the resume review before starting an interview."
            ),
        )

    pages = extract_revision_pages(revision)
    if not pages:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Confirmed revision contains no text to start an interview from.",
        )

    job_title = _normalize_optional_text(payload.job_title)
    job_description = _normalize_optional_text(payload.job_description)
    topic = _normalize_optional_text(payload.topic)

    validated_q1, q1_source_id = _generate_validated_question(
        db,
        owner_id=owner.id,
        revision=revision,
        provider=provider,
        pages=pages,
        turn_number=1,
        prior_turns=[],
        job_title=job_title,
        job_description=job_description,
        topic=topic,
    )

    interview = create_interview_session(
        db,
        owner_id=owner.id,
        resume_id=resume.id,
        resume_revision_id=revision.id,
        target_role=job_title or "General Software Engineer",
        job_title=job_title,
        job_description=job_description,
        model_name=provider.model_name,
    )
    assert interview is not None

    add_interview_question(
        db,
        owner_id=owner.id,
        interview_id=interview.id,
        turn_number=1,
        prompt_text=validated_q1.question,
        topic=topic,
        source_id=q1_source_id,
        source_quote=validated_q1.source_quote,
        source_page=validated_q1.page,
        model_name=provider.model_name,
    )
    db.commit()

    loaded = get_interview_session_for_owner(db, owner_id=owner.id, interview_id=interview.id)
    assert loaded is not None
    return _to_session_out(loaded)


@router.get("/interviews", response_model=InterviewListOut)
def list_interviews(
    owner: CurrentOwner,
    db: DbSession,
    resume_id: Annotated[uuid.UUID | None, Query()] = None,
) -> InterviewListOut:
    """List owner-scoped practice interview sessions, newest first."""
    sessions = list_interview_sessions_for_owner(db, owner_id=owner.id, resume_id=resume_id)
    return InterviewListOut(interviews=[_to_summary_out(item) for item in sessions])


@router.get("/interviews/{interview_id}", response_model=InterviewSessionOut)
def get_interview(
    interview_id: uuid.UUID,
    owner: CurrentOwner,
    db: DbSession,
) -> InterviewSessionOut:
    """Restore full owner-scoped interview progress, Q&A history, and feedback."""
    interview = get_interview_session_for_owner(db, owner_id=owner.id, interview_id=interview_id)
    if interview is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found."
        )
    return _to_session_out(interview)


@router.post("/interviews/{interview_id}/answers", response_model=InterviewSessionOut)
def submit_interview_answer(
    interview_id: uuid.UUID,
    payload: SubmitAnswerIn,
    owner: CurrentOwner,
    db: DbSession,
    provider: ProviderDep,
    idempotency_key_header: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> InterviewSessionOut:
    """Save one answer safely and return the next grounded question or final feedback."""
    effective_key = _resolve_idempotency_key(payload.idempotency_key, idempotency_key_header)
    topic = _normalize_optional_text(payload.topic)

    interview = get_interview_session_for_owner(
        db, owner_id=owner.id, interview_id=interview_id, for_update=True
    )
    if interview is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found."
        )

    ordered = sorted(interview.questions, key=lambda q: q.turn_number)

    if effective_key is not None:
        matched_q = next(
            (q for q in ordered if q.answer is not None and q.answer.idempotency_key == effective_key),
            None,
        )
        if matched_q is not None and matched_q.answer is not None:
            if matched_q.answer.answer_text != payload.answer_text:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Idempotency key was already used for a different answer.",
                )
            already_resolved = _is_turn_resolved(interview, matched_q)
            if already_resolved:
                session_out = _to_session_out(interview)
                db.rollback()
                return session_out
            db.rollback()
            return _advance_interview_after_answered_turn(
                db, owner_id=owner.id, interview_id=interview_id, provider=provider, topic=topic
            )

    if payload.question_id is not None:
        target_q = next((q for q in ordered if q.id == payload.question_id), None)
        if target_q is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Question was not found in this interview session.",
            )
        if target_q.answer is not None:
            if target_q.answer.answer_text != payload.answer_text:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Question {target_q.turn_number} has already been answered.",
                )
            already_resolved = _is_turn_resolved(interview, target_q)
            if already_resolved:
                session_out = _to_session_out(interview)
                db.rollback()
                return session_out
            db.rollback()
            return _advance_interview_after_answered_turn(
                db, owner_id=owner.id, interview_id=interview_id, provider=provider, topic=topic
            )

        if interview.status != "in_progress":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Interview session is already complete.",
            )
        if not ordered or target_q.id != ordered[-1].id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Answers must be submitted for the current active question.",
            )

        add_interview_answer(
            db,
            owner_id=owner.id,
            question_id=target_q.id,
            answer_text=payload.answer_text,
            idempotency_key=effective_key,
        )
        db.commit()
        return _advance_interview_after_answered_turn(
            db, owner_id=owner.id, interview_id=interview_id, provider=provider, topic=topic
        )

    if interview.status == "completed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Interview session is already complete after 3 questions.",
        )
    if interview.status != "in_progress" or not ordered:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Interview session is not active.",
        )

    last_q = ordered[-1]
    if last_q.answer is None:
        add_interview_answer(
            db,
            owner_id=owner.id,
            question_id=last_q.id,
            answer_text=payload.answer_text,
            idempotency_key=effective_key,
        )
        db.commit()
        return _advance_interview_after_answered_turn(
            db, owner_id=owner.id, interview_id=interview_id, provider=provider, topic=topic
        )

    # Latest turn already has a saved answer, meaning the prior next-step model call failed.
    if last_q.answer.answer_text != payload.answer_text:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Answer for question {last_q.turn_number} is already saved; "
                "retry with the saved answer or call /retry."
            ),
        )
    db.rollback()
    return _advance_interview_after_answered_turn(
        db, owner_id=owner.id, interview_id=interview_id, provider=provider, topic=topic
    )


@router.post("/interviews/{interview_id}/retry", response_model=InterviewSessionOut)
def retry_interview_generation(
    interview_id: uuid.UUID,
    owner: CurrentOwner,
    db: DbSession,
    provider: ProviderDep,
) -> InterviewSessionOut:
    """Retry generating the next question or final feedback after a provider timeout/failure."""
    interview = get_interview_session_for_owner(
        db, owner_id=owner.id, interview_id=interview_id, for_update=True
    )
    if interview is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found."
        )

    if interview.status == "completed":
        session_out = _to_session_out(interview)
        db.rollback()
        return session_out
    if interview.status != "in_progress":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Interview session is not active.",
        )

    ordered = sorted(interview.questions, key=lambda q: q.turn_number)
    if not ordered or ordered[-1].answer is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Submit an answer to the current question before retrying.",
        )

    db.rollback()
    return _advance_interview_after_answered_turn(
        db, owner_id=owner.id, interview_id=interview_id, provider=provider
    )
