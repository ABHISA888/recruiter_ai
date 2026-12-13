import os
from collections.abc import Generator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, func, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import Settings
from app.data_access import (
    add_interview_answer,
    add_interview_question,
    add_resume_revision,
    create_interview_session,
    create_resume_with_revision,
    delete_resume_for_owner,
    get_interview_session_for_owner,
    get_or_create_practice_owner,
    get_resume_for_owner,
    list_resumes_for_owner,
)
from app.db.session import create_db_engine, create_session_factory
from app.models import (
    InterviewAnswer,
    InterviewQuestion,
    InterviewSession,
    PracticeOwner,
    Resume,
    ResumePage,
    ResumeRevision,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
ALEMBIC_INI_PATH = REPO_ROOT / "database" / "alembic.ini"


def get_test_database_url() -> str:
    url = os.environ.get("TEST_DATABASE_URL") or Settings().test_database_url
    if not url:
        raise RuntimeError(
            "TEST_DATABASE_URL is not configured; set it in backend/.env or environment variables."
        )
    return url


@pytest.fixture(scope="session")
def pg_engine() -> Generator[Engine, None, None]:
    test_db_url = get_test_database_url()
    engine = create_db_engine(test_db_url)

    # Start from a clean empty schema and run Alembic migrations forward.
    with engine.begin() as conn:
        for table_name in (
            "interview_answers",
            "interview_questions",
            "interview_sessions",
            "resume_sections",
            "resume_revisions",
            "resume_pages",
            "resumes",
            "practice_owners",
            "alembic_version",
        ):
            conn.execute(text(f"DROP TABLE IF EXISTS {table_name} CASCADE"))

    alembic_cfg = Config(str(ALEMBIC_INI_PATH))
    alembic_cfg.set_main_option("sqlalchemy.url", test_db_url)
    command.upgrade(alembic_cfg, "head")

    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def db_session(pg_engine: Engine) -> Generator[Session, None, None]:
    with pg_engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE TABLE "
                "interview_answers, interview_questions, interview_sessions, "
                "resume_sections, resume_revisions, resume_pages, resumes, practice_owners "
                "RESTART IDENTITY CASCADE"
            )
        )

    session_factory = create_session_factory(pg_engine)
    with session_factory() as session:
        yield session


def test_migrations_create_schema_and_use_non_superuser_role(
    pg_engine: Engine, db_session: Session
) -> None:
    inspector = inspect(pg_engine)
    table_names = set(inspector.get_table_names())
    assert {
        "alembic_version",
        "practice_owners",
        "resumes",
        "resume_pages",
        "resume_revisions",
        "interview_sessions",
        "interview_questions",
        "interview_answers",
    }.issubset(table_names)

    is_superuser = db_session.execute(
        text("SELECT rolsuper FROM pg_roles WHERE rolname = current_user")
    ).scalar_one()
    assert is_superuser is False


def test_interview_pinned_to_revision_1_still_reads_revision_1_after_revision_2(
    db_session: Session,
) -> None:
    owner = get_or_create_practice_owner(db_session, session_token="synthetic-owner-pin-test")
    resume, rev1 = create_resume_with_revision(
        db_session,
        owner_id=owner.id,
        title="Synthetic Backend Resume",
        source_filename="synthetic_backend.pdf",
        pages=[(1, "Page 1: Synthetic Python experience"), (2, "Page 2: Synthetic SQL projects")],
        reviewed_text="Reviewed v1: Built FastAPI services and SQL schemas.",
        review_notes="Initial review",
    )
    interview = create_interview_session(
        db_session,
        owner_id=owner.id,
        resume_id=resume.id,
        resume_revision_id=rev1.id,
        target_role="Backend Engineer",
    )
    assert interview is not None
    db_session.commit()

    rev2 = add_resume_revision(
        db_session,
        owner_id=owner.id,
        resume_id=resume.id,
        reviewed_text="Reviewed v2: Updated summary with distributed caching.",
        review_notes="Second review pass",
    )
    assert rev2 is not None
    assert rev2.revision_number == 2
    db_session.commit()

    reloaded_resume = get_resume_for_owner(db_session, owner_id=owner.id, resume_id=resume.id)
    assert reloaded_resume is not None
    assert [rev.revision_number for rev in reloaded_resume.revisions] == [1, 2]

    reloaded_interview = get_interview_session_for_owner(
        db_session, owner_id=owner.id, interview_id=interview.id
    )
    assert reloaded_interview is not None
    assert reloaded_interview.resume_revision_id == rev1.id
    assert reloaded_interview.revision.revision_number == 1
    assert (
        reloaded_interview.revision.reviewed_text
        == "Reviewed v1: Built FastAPI services and SQL schemas."
    )


def test_owner_a_cannot_read_or_delete_owner_b_resume(db_session: Session) -> None:
    owner_a = get_or_create_practice_owner(db_session, session_token="synthetic-session-owner-a")
    owner_b = get_or_create_practice_owner(db_session, session_token="synthetic-session-owner-b")

    resume_b, rev_b = create_resume_with_revision(
        db_session,
        owner_id=owner_b.id,
        title="Owner B Synthetic Resume",
        pages=[(1, "Owner B synthetic skills")],
        reviewed_text="Owner B reviewed summary",
    )
    interview_b = create_interview_session(
        db_session,
        owner_id=owner_b.id,
        resume_id=resume_b.id,
        resume_revision_id=rev_b.id,
        target_role="Platform Engineer",
    )
    assert interview_b is not None
    question_b = add_interview_question(
        db_session,
        owner_id=owner_b.id,
        interview_id=interview_b.id,
        turn_number=1,
        prompt_text="Explain your database indexing strategy.",
    )
    assert question_b is not None
    db_session.commit()

    assert list_resumes_for_owner(db_session, owner_id=owner_a.id) == []
    assert get_resume_for_owner(db_session, owner_id=owner_a.id, resume_id=resume_b.id) is None
    assert (
        add_resume_revision(
            db_session,
            owner_id=owner_a.id,
            resume_id=resume_b.id,
            reviewed_text="Unauthorized overwrite attempt",
        )
        is None
    )
    assert (
        create_interview_session(
            db_session,
            owner_id=owner_a.id,
            resume_id=resume_b.id,
            resume_revision_id=rev_b.id,
        )
        is None
    )
    assert (
        get_interview_session_for_owner(
            db_session, owner_id=owner_a.id, interview_id=interview_b.id
        )
        is None
    )
    assert (
        add_interview_question(
            db_session,
            owner_id=owner_a.id,
            interview_id=interview_b.id,
            turn_number=2,
            prompt_text="Unauthorized question",
        )
        is None
    )
    assert (
        add_interview_answer(
            db_session,
            owner_id=owner_a.id,
            question_id=question_b.id,
            answer_text="Unauthorized answer",
        )
        is None
    )
    assert delete_resume_for_owner(db_session, owner_id=owner_a.id, resume_id=resume_b.id) is False
    db_session.commit()

    still_there = get_resume_for_owner(db_session, owner_id=owner_b.id, resume_id=resume_b.id)
    assert still_there is not None
    assert still_there.title == "Owner B Synthetic Resume"


def test_duplicate_question_turns_and_duplicate_answers_are_rejected(
    db_session: Session,
) -> None:
    owner = get_or_create_practice_owner(db_session, session_token="synthetic-owner-constraints")
    resume, rev1 = create_resume_with_revision(
        db_session,
        owner_id=owner.id,
        title="Constraint Test Resume",
        pages=[(1, "Synthetic page 1")],
        reviewed_text="Synthetic reviewed text",
    )
    interview = create_interview_session(
        db_session,
        owner_id=owner.id,
        resume_id=resume.id,
        resume_revision_id=rev1.id,
    )
    assert interview is not None
    q1 = add_interview_question(
        db_session,
        owner_id=owner.id,
        interview_id=interview.id,
        turn_number=1,
        prompt_text="Tell me about a system outage you debugged.",
        topic="Reliability",
    )
    assert q1 is not None
    db_session.commit()

    with pytest.raises(IntegrityError):
        add_interview_question(
            db_session,
            owner_id=owner.id,
            interview_id=interview.id,
            turn_number=1,
            prompt_text="Duplicate turn 1 question",
        )
    db_session.rollback()

    a1 = add_interview_answer(
        db_session,
        owner_id=owner.id,
        question_id=q1.id,
        answer_text="I isolated a connection pool leak using metrics and traces.",
        feedback_text="Clear root cause and verification.",
    )
    assert a1 is not None
    db_session.commit()

    with pytest.raises(IntegrityError):
        add_interview_answer(
            db_session,
            owner_id=owner.id,
            question_id=q1.id,
            answer_text="Duplicate answer for question 1",
        )
    db_session.rollback()

    q2 = add_interview_question(
        db_session,
        owner_id=owner.id,
        interview_id=interview.id,
        turn_number=2,
        prompt_text="How did you prevent regressions?",
    )
    assert q2 is not None
    assert q2.turn_number == 2
    db_session.commit()


def test_deleting_resume_cascades_dependents_and_preserves_unrelated_resumes(
    db_session: Session,
) -> None:
    owner_a = get_or_create_practice_owner(db_session, session_token="synthetic-delete-owner-a")
    owner_b = get_or_create_practice_owner(db_session, session_token="synthetic-delete-owner-b")

    resume_target, target_rev1 = create_resume_with_revision(
        db_session,
        owner_id=owner_a.id,
        title="Target Resume To Delete",
        pages=[(1, "Page 1"), (2, "Page 2")],
        reviewed_text="Target v1",
    )
    add_resume_revision(
        db_session,
        owner_id=owner_a.id,
        resume_id=resume_target.id,
        reviewed_text="Target v2",
    )
    target_interview = create_interview_session(
        db_session,
        owner_id=owner_a.id,
        resume_id=resume_target.id,
        resume_revision_id=target_rev1.id,
    )
    assert target_interview is not None
    target_q = add_interview_question(
        db_session,
        owner_id=owner_a.id,
        interview_id=target_interview.id,
        turn_number=1,
        prompt_text="Target Q1",
    )
    assert target_q is not None
    add_interview_answer(
        db_session,
        owner_id=owner_a.id,
        question_id=target_q.id,
        answer_text="Target A1",
    )

    resume_keep, keep_rev1 = create_resume_with_revision(
        db_session,
        owner_id=owner_a.id,
        title="Same Owner Preserved Resume",
        pages=[(1, "Keep page 1")],
        reviewed_text="Keep v1",
    )
    keep_interview = create_interview_session(
        db_session,
        owner_id=owner_a.id,
        resume_id=resume_keep.id,
        resume_revision_id=keep_rev1.id,
    )
    assert keep_interview is not None
    keep_q = add_interview_question(
        db_session,
        owner_id=owner_a.id,
        interview_id=keep_interview.id,
        turn_number=1,
        prompt_text="Keep Q1",
    )
    assert keep_q is not None
    add_interview_answer(
        db_session,
        owner_id=owner_a.id,
        question_id=keep_q.id,
        answer_text="Keep A1",
    )

    resume_other_owner, other_rev1 = create_resume_with_revision(
        db_session,
        owner_id=owner_b.id,
        title="Other Owner Preserved Resume",
        pages=[(1, "Other page 1")],
        reviewed_text="Other v1",
    )
    other_interview = create_interview_session(
        db_session,
        owner_id=owner_b.id,
        resume_id=resume_other_owner.id,
        resume_revision_id=other_rev1.id,
    )
    assert other_interview is not None
    other_q = add_interview_question(
        db_session,
        owner_id=owner_b.id,
        interview_id=other_interview.id,
        turn_number=1,
        prompt_text="Other Q1",
    )
    assert other_q is not None
    add_interview_answer(
        db_session,
        owner_id=owner_b.id,
        question_id=other_q.id,
        answer_text="Other A1",
    )
    db_session.commit()

    deleted = delete_resume_for_owner(
        db_session, owner_id=owner_a.id, resume_id=resume_target.id
    )
    assert deleted is True
    db_session.commit()

    # Deleted resume and all its dependent rows are removed.
    assert db_session.scalar(select(Resume).where(Resume.id == resume_target.id)) is None
    assert (
        db_session.scalar(
            select(func.count())
            .select_from(ResumePage)
            .where(ResumePage.resume_id == resume_target.id)
        )
        == 0
    )
    assert (
        db_session.scalar(
            select(func.count())
            .select_from(ResumeRevision)
            .where(ResumeRevision.resume_id == resume_target.id)
        )
        == 0
    )
    assert (
        db_session.scalar(
            select(func.count())
            .select_from(InterviewSession)
            .where(InterviewSession.resume_id == resume_target.id)
        )
        == 0
    )
    assert (
        db_session.scalar(
            select(func.count())
            .select_from(InterviewQuestion)
            .where(InterviewQuestion.interview_session_id == target_interview.id)
        )
        == 0
    )
    assert (
        db_session.scalar(
            select(func.count())
            .select_from(InterviewAnswer)
            .where(InterviewAnswer.question_id == target_q.id)
        )
        == 0
    )

    # Owner and unrelated resumes (same owner and other owner) remain intact.
    assert db_session.scalar(select(PracticeOwner).where(PracticeOwner.id == owner_a.id)) is not None
    assert get_resume_for_owner(db_session, owner_id=owner_a.id, resume_id=resume_keep.id) is not None
    preserved_keep_interview = get_interview_session_for_owner(
        db_session, owner_id=owner_a.id, interview_id=keep_interview.id
    )
    assert preserved_keep_interview is not None
    assert len(preserved_keep_interview.questions) == 1
    assert preserved_keep_interview.questions[0].answer is not None

    assert (
        get_resume_for_owner(db_session, owner_id=owner_b.id, resume_id=resume_other_owner.id)
        is not None
    )
    preserved_other_interview = get_interview_session_for_owner(
        db_session, owner_id=owner_b.id, interview_id=other_interview.id
    )
    assert preserved_other_interview is not None
    assert len(preserved_other_interview.questions) == 1
    assert preserved_other_interview.questions[0].answer is not None


def test_cross_resume_revision_pinning_rejected_by_fk(db_session: Session) -> None:
    owner = get_or_create_practice_owner(db_session, session_token="synthetic-fk-owner")
    resume_1, _ = create_resume_with_revision(
        db_session,
        owner_id=owner.id,
        title="Resume One",
        pages=[(1, "Resume one text")],
        reviewed_text="Resume one reviewed",
    )
    _, rev_2 = create_resume_with_revision(
        db_session,
        owner_id=owner.id,
        title="Resume Two",
        pages=[(1, "Resume two text")],
        reviewed_text="Resume two reviewed",
    )
    db_session.commit()

    invalid_interview = InterviewSession(
        owner_id=owner.id,
        resume_id=resume_1.id,
        resume_revision_id=rev_2.id,
        target_role="Security Engineer",
    )
    db_session.add(invalid_interview)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()
