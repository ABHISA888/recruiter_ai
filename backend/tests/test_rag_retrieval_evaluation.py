import io
import json
import os
from collections.abc import Generator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
from sqlalchemy import Engine, delete, select, text
from sqlalchemy.orm import Session

from app.config import Settings
from app.data_access import create_resume_with_revision, get_or_create_practice_owner
from app.db.session import create_db_engine, create_session_factory
from app.main import create_app
from app.models import ResumeSection
from app.services.rag_eval import run_rag_evaluation
from app.services.retrieval import (
    NoMatchingEvidenceError,
    index_revision_sections,
    retrieve_relevant_sections,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
ALEMBIC_INI_PATH = REPO_ROOT / "database" / "alembic.ini"


def _get_test_database_url() -> str:
    url = os.environ.get("TEST_DATABASE_URL") or Settings().test_database_url
    if not url:
        raise RuntimeError(
            "TEST_DATABASE_URL is not configured; set it in backend/.env or environment variables."
        )
    return url


def _build_multi_page_pdf(pages_lines: list[list[str]]) -> bytes:
    writer = PdfWriter()
    for lines in pages_lines:
        page = writer.add_blank_page(width=612, height=792)
        font = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        font_ref = writer._add_object(font)
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})}
        )
        ops = ["BT", "/F1 12 Tf", "72 720 Td"]
        for idx, line in enumerate(lines):
            escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            if idx > 0:
                ops.append("0 -18 Td")
            ops.append(f"({escaped}) Tj")
        ops.append("ET")
        stream = DecodedStreamObject()
        stream.set_data("\n".join(ops).encode("latin-1"))
        page[NameObject("/Contents")] = writer._add_object(stream)

    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


class FakeRetrievalProvider:
    def __init__(self, handler) -> None:
        self.model_name = "qwen2.5:3b"
        self._handler = handler
        self.calls: list[dict[str, object]] = []

    def generate_question(
        self,
        *,
        pages: dict[int, str],
        job_title: str | None = None,
        job_description: str | None = None,
        topic: str | None = None,
        retrieved_excerpts=None,
    ) -> str:
        self.calls.append(
            {
                "pages": dict(pages),
                "job_title": job_title,
                "job_description": job_description,
                "topic": topic,
                "retrieved_excerpts": list(retrieved_excerpts or []),
            }
        )
        return self._handler(
            pages=pages,
            job_title=job_title,
            job_description=job_description,
            topic=topic,
            retrieved_excerpts=retrieved_excerpts,
        )

    def generate_interview_question(
        self,
        *,
        pages: dict[int, str],
        turn_number: int,
        prior_turns,
        job_title: str | None = None,
        job_description: str | None = None,
        topic: str | None = None,
        retrieved_excerpts=None,
    ) -> str:
        return self.generate_question(
            pages=pages,
            job_title=job_title,
            job_description=job_description,
            topic=topic,
            retrieved_excerpts=retrieved_excerpts,
        )


@pytest.fixture(scope="module")
def rag_pg_engine() -> Generator[Engine, None, None]:
    test_db_url = _get_test_database_url()
    engine = create_db_engine(test_db_url)

    alembic_cfg = Config(str(ALEMBIC_INI_PATH))
    alembic_cfg.set_main_option("sqlalchemy.url", test_db_url)
    command.upgrade(alembic_cfg, "head")

    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def clean_rag_db(rag_pg_engine: Engine) -> Generator[Session, None, None]:
    with rag_pg_engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE TABLE "
                "interview_answers, interview_questions, interview_sessions, "
                "resume_sections, resume_revisions, resume_pages, resumes, practice_owners "
                "RESTART IDENTITY CASCADE"
            )
        )

    session_factory = create_session_factory(rag_pg_engine)
    with session_factory() as session:
        yield session


def _create_app_with_provider(provider: object) -> TestClient:
    app = create_app(Settings(_env_file=None, database_url=_get_test_database_url()))
    app.state.question_provider = provider
    return TestClient(app)


def test_only_retrieved_excerpts_passed_to_provider_and_unretrieved_quote_rejected(
    clean_rag_db: Session,
) -> None:
    def _echo_first_page_handler(*, pages: dict[int, str], **_kwargs: object) -> str:
        first_page = min(pages)
        first_line = pages[first_page].splitlines()[-1]
        return json.dumps(
            {
                "question": "How did you build your Apache Kafka streaming consumer?",
                "source_quote": first_line,
                "page": first_page,
            }
        )

    provider = FakeRetrievalProvider(_echo_first_page_handler)
    with _create_app_with_provider(provider) as client:
        pdf_bytes = _build_multi_page_pdf(
            [
                ["Alex Rivera - Summary", "Built Python web APIs for internal reporting"],
                ["Streaming Platform", "Built Apache Kafka streaming consumer for telemetry"],
                ["Database Tooling", "Automated PostgreSQL schema migrations with Alembic"],
                ["Education", "B.S. in Computer Science with compiler coursework"],
            ]
        )
        up = client.post(
            "/api/resumes",
            files={"file": ("four_page.pdf", pdf_bytes, "application/pdf")},
        )
        assert up.status_code == 201
        resume_id = up.json()["id"]
        assert client.post(f"/api/resumes/{resume_id}/confirm").status_code == 200

        # Confirm stable section indexing endpoint
        sections_resp = client.get(f"/api/resumes/{resume_id}/revisions/1/sections")
        assert sections_resp.status_code == 200
        sections_data = sections_resp.json()["sections"]
        assert len(sections_data) == 4
        assert [s["page"] for s in sections_data] == [1, 2, 3, 4]
        assert all(s["source_id"].startswith(f"p{s['page']}-s") for s in sections_data)

        # Retrieval for Kafka must pass ONLY Page 2 excerpt to provider, not Pages 1, 3, or 4
        gen = client.post(
            "/api/questions/generate",
            json={
                "resume_id": resume_id,
                "revision_number": 1,
                "topic": "Apache Kafka streaming",
            },
        )
        assert gen.status_code == 200
        gen_body = gen.json()
        assert gen_body["page"] == 2
        assert gen_body["source_id"] == sections_data[1]["source_id"]
        assert len(gen_body["retrieved_sources"]) == 1
        assert gen_body["retrieved_sources"][0]["page"] == 2

        assert len(provider.calls) == 1
        passed_pages = provider.calls[0]["pages"]
        assert list(passed_pages.keys()) == [2]

    # Now test that a provider quoting an unretrieved page (Page 4) is rejected with 422!
    unretrieved_provider = FakeRetrievalProvider(
        lambda **_kwargs: json.dumps(
            {
                "question": "Tell me about your compiler coursework.",
                "source_quote": "B.S. in Computer Science with compiler coursework",
                "page": 4,
            }
        )
    )
    with _create_app_with_provider(unretrieved_provider) as client:
        pdf_bytes = _build_multi_page_pdf(
            [
                ["Alex Rivera - Summary", "Built Python web APIs"],
                ["Streaming Platform", "Built Apache Kafka streaming consumer"],
                ["Education", "Completed distributed systems project"],
                ["Coursework", "B.S. in Computer Science with compiler coursework"],
            ]
        )
        resume_id = client.post(
            "/api/resumes",
            files={"file": ("four_page_2.pdf", pdf_bytes, "application/pdf")},
        ).json()["id"]
        client.post(f"/api/resumes/{resume_id}/confirm")

        rejected = client.post(
            "/api/questions/generate",
            json={
                "resume_id": resume_id,
                "revision_number": 1,
                "topic": "Apache Kafka streaming",
            },
        )
        assert rejected.status_code == 422
        assert "retrieved resume excerpts" in rejected.json()["detail"].lower()


def test_no_match_returns_clear_422_without_calling_provider(clean_rag_db: Session) -> None:
    provider = FakeRetrievalProvider(lambda **_kwargs: "{}")
    with _create_app_with_provider(provider) as client:
        pdf_bytes = _build_multi_page_pdf(
            [
                ["Built FastAPI REST backends and PostgreSQL schemas"],
                ["Maintained 2 internal release verification scripts"],
            ]
        )
        resume_id = client.post(
            "/api/resumes",
            files={"file": ("backend_cv.pdf", pdf_bytes, "application/pdf")},
        ).json()["id"]
        client.post(f"/api/resumes/{resume_id}/confirm")

        no_match_q = client.post(
            "/api/questions/generate",
            json={
                "resume_id": resume_id,
                "revision_number": 1,
                "job_title": "Embedded Firmware Developer",
                "job_description": "Requires Rust bare-metal RTOS and CAN bus drivers.",
            },
        )
        assert no_match_q.status_code == 422
        assert "no matching resume evidence" in no_match_q.json()["detail"].lower()

        no_match_interview = client.post(
            "/api/interviews",
            json={
                "resume_id": resume_id,
                "revision_number": 1,
                "topic": "SwiftUI CoreData iOS",
            },
        )
        assert no_match_interview.status_code == 422
        assert "no matching resume evidence" in no_match_interview.json()["detail"].lower()

        no_match_sections = client.get(
            f"/api/resumes/{resume_id}/revisions/1/sections",
            params={"q": "SwiftUI CoreData"},
        )
        assert no_match_sections.status_code == 422
        assert "no matching resume evidence" in no_match_sections.json()["detail"].lower()

    assert provider.calls == []


def test_owner_isolation_revision_pinning_and_reindexing_after_edits(
    clean_rag_db: Session,
) -> None:
    owner_a = get_or_create_practice_owner(clean_rag_db, session_token="rag-owner-a")
    owner_b = get_or_create_practice_owner(clean_rag_db, session_token="rag-owner-b")

    _, rev_b = create_resume_with_revision(
        clean_rag_db,
        owner_id=owner_b.id,
        title="Owner B Resume",
        pages=[(1, "Built Kubernetes operators in Go")],
        reviewed_text="Built Kubernetes operators in Go",
    )
    clean_rag_db.commit()

    # Owner A cannot retrieve Owner B's indexed sections
    with pytest.raises(NoMatchingEvidenceError):
        retrieve_relevant_sections(
            clean_rag_db,
            owner_id=owner_a.id,
            revision=rev_b,
            topic="Kubernetes",
        )

    # API-level test: indexing new confirmed revision after edits + revision pinning
    def _quote_provider(*, pages: dict[int, str], **_kwargs: object) -> str:
        target_page = min(pages)
        target_line = [ln for ln in pages[target_page].splitlines() if ln.strip()][-1]
        return json.dumps(
            {
                "question": "How did you maintain your release tools?",
                "source_quote": target_line,
                "page": target_page,
            }
        )

    provider = FakeRetrievalProvider(_quote_provider)
    with _create_app_with_provider(provider) as client_a, _create_app_with_provider(
        provider
    ) as client_b:
        pdf_bytes = _build_multi_page_pdf(
            [
                ["Alex Rivera - Backend Engineer"],
                ["Maintained 2 internal release scripts"],
            ]
        )
        resume_id = client_a.post(
            "/api/resumes",
            files={"file": ("editable.pdf", pdf_bytes, "application/pdf")},
        ).json()["id"]
        confirm_v1 = client_a.post(f"/api/resumes/{resume_id}/confirm")
        assert confirm_v1.status_code == 200

        # Start interview pinned to Revision 1
        started = client_a.post(
            "/api/interviews",
            json={
                "resume_id": resume_id,
                "revision_number": 1,
                "topic": "release scripts",
            },
        )
        assert started.status_code == 201
        interview_id = started.json()["id"]
        assert started.json()["current_question"]["source_id"].startswith("p2-s1-")
        assert (
            started.json()["current_question"]["source_quote"]
            == "Maintained 2 internal release scripts"
        )

        # Edit Page 2 to introduce Kubernetes and confirm Revision 2
        assert (
            client_a.patch(
                f"/api/resumes/{resume_id}/pages/2",
                json={"draft_text": "Maintained 5 Kubernetes deployment pipelines"},
            ).status_code
            == 200
        )
        assert client_a.post(f"/api/resumes/{resume_id}/confirm").status_code == 200

        # Revision 2 indexes Kubernetes, while Revision 1 does not!
        r2_k8s = client_a.get(
            f"/api/resumes/{resume_id}/revisions/2/sections",
            params={"q": "Kubernetes"},
        )
        assert r2_k8s.status_code == 200
        assert len(r2_k8s.json()["sections"]) == 1
        assert "Kubernetes" in r2_k8s.json()["sections"][0]["text"]

        r1_k8s = client_a.get(
            f"/api/resumes/{resume_id}/revisions/1/sections",
            params={"q": "Kubernetes"},
        )
        assert r1_k8s.status_code == 422

        # Interview pinned to Revision 1 still answers Q2 from Revision 1 ("2 internal release scripts")
        q2_resp = client_a.post(
            f"/api/interviews/{interview_id}/answers",
            json={
                "question_id": started.json()["current_question"]["id"],
                "answer_text": "They ran migration checks.",
                "topic": "release scripts",
            },
        )
        assert q2_resp.status_code == 200
        assert (
            q2_resp.json()["current_question"]["source_quote"]
            == "Maintained 2 internal release scripts"
        )

        # Owner B cannot read Owner A's sections via API
        assert client_b.post("/api/sessions").status_code == 201
        assert (
            client_b.get(f"/api/resumes/{resume_id}/revisions/2/sections").status_code == 404
        )

    # Confirm idempotent section indexing preserves stable source IDs
    rev1_sections = list(
        clean_rag_db.scalars(
            select(ResumeSection).where(ResumeSection.page_number == 2)
        ).all()
    )
    assert len(rev1_sections) >= 2
    first_source_ids = [
        s.source_id
        for s in index_revision_sections(
            clean_rag_db,
            owner_id=owner_b.id,
            resume_id=rev_b.resume_id,
            revision=rev_b,
        )
    ]
    second_source_ids = [
        s.source_id
        for s in index_revision_sections(
            clean_rag_db,
            owner_id=owner_b.id,
            resume_id=rev_b.resume_id,
            revision=rev_b,
        )
    ]
    assert first_source_ids == second_source_ids


def test_synthetic_rag_evaluation_reports_hits_misses_and_baseline_comparison(
    clean_rag_db: Session,
) -> None:
    def _deterministic_eval_provider(*, pages: dict[int, str], **_kwargs: object) -> str:
        # Picks the highest-ranked (first) excerpt line from the provided pages.
        first_page = min(pages)
        lines = [ln.strip() for ln in pages[first_page].splitlines() if len(ln.strip()) >= 12]
        quote = lines[-1] if lines else pages[first_page].strip()
        return json.dumps(
            {
                "question": "Walk me through the engineering details behind this work.",
                "source_quote": quote,
                "page": first_page,
            }
        )

    summary = run_rag_evaluation(
        clean_rag_db,
        provider=FakeRetrievalProvider(_deterministic_eval_provider),
    )

    assert summary.total_cases == 12
    assert summary.positive_cases == 9
    assert summary.no_match_cases == 3
    # 8 exact/stemmed keyword hits + 1 honest keyword-gap miss ('r1_paraphrase_container_orchestration')
    assert summary.retrieval_hits_at_3 == 8
    assert summary.retrieval_misses == ["r1_paraphrase_container_orchestration"]
    assert summary.retrieval_no_match_abstentions == 3
    # Retrieval only errs on the honest miss; baseline fails to abstain on all 3 no-match cases.
    assert summary.retrieval_citation_errors == 1
    assert summary.baseline_citation_errors == 3


def test_pre_rag_confirmed_revision_retrieves_without_reupload(
    clean_rag_db: Session,
) -> None:
    def _quote_provider(*, pages: dict[int, str], **_kwargs: object) -> str:
        target_page = min(pages)
        quote = [ln.strip() for ln in pages[target_page].splitlines() if ln.strip()][-1]
        return json.dumps(
            {
                "question": "How did you reduce PostgreSQL query p95 latency with partial indexing?",
                "source_quote": quote,
                "page": target_page,
            }
        )

    provider = FakeRetrievalProvider(_quote_provider)
    with _create_app_with_provider(provider) as client:
        pdf_bytes = _build_multi_page_pdf(
            [
                ["Jordan Lee - Backend Systems Engineer", "Built FastAPI services with Python"],
                ["Cut PostgreSQL query p95 latency by 45% via partial indexing"],
            ]
        )
        upload_resp = client.post(
            "/api/resumes",
            files={"file": ("legacy-confirmed.pdf", pdf_bytes, "application/pdf")},
        )
        assert upload_resp.status_code == 201
        resume_id = upload_resp.json()["id"]

        confirm_resp = client.post(f"/api/resumes/{resume_id}/confirm")
        assert confirm_resp.status_code == 200

        # Simulate a confirmed revision created prior to the RAG migration (zero resume_sections rows).
        clean_rag_db.execute(delete(ResumeSection))
        clean_rag_db.commit()
        assert clean_rag_db.scalars(select(ResumeSection)).all() == []

        # Query sections and generate a grounded question without re-uploading.
        sections_resp = client.get(
            f"/api/resumes/{resume_id}/revisions/1/sections",
            params={"q": "PostgreSQL latency"},
        )
        assert sections_resp.status_code == 200
        sections = sections_resp.json()["sections"]
        assert len(sections) >= 1
        assert sections[0]["page"] == 2
        assert "PostgreSQL" in sections[0]["text"]

        # Clear resume_sections again to verify /api/questions/generate also backfills lazily.
        clean_rag_db.execute(delete(ResumeSection))
        clean_rag_db.commit()

        gen_resp = client.post(
            "/api/questions/generate",
            json={
                "resume_id": resume_id,
                "revision_number": 1,
                "topic": "PostgreSQL latency",
            },
        )
        assert gen_resp.status_code == 200, gen_resp.text
        gen_data = gen_resp.json()
        assert gen_data["page"] == 2
        assert gen_data["source_quote"] == "Cut PostgreSQL query p95 latency by 45% via partial indexing"
        assert gen_data["source_id"].startswith("p2-s1-")
