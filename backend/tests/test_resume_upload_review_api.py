import io
import logging
import os
from collections.abc import Generator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from pypdf.generic import (
    DecodedStreamObject,
    DictionaryObject,
    NameObject,
    NumberObject,
)
from sqlalchemy import Engine, func, select, text
from sqlalchemy.orm import Session

from app.config import Settings
from app.db.session import create_db_engine, create_session_factory
from app.main import create_app
from app.models import Resume, ResumePage, ResumeRevision

REPO_ROOT = Path(__file__).resolve().parents[2]
ALEMBIC_INI_PATH = REPO_ROOT / "database" / "alembic.ini"


def _get_test_database_url() -> str:
    url = os.environ.get("TEST_DATABASE_URL") or Settings().test_database_url
    if not url:
        raise RuntimeError(
            "TEST_DATABASE_URL is not configured; set it in backend/.env or environment variables."
        )
    return url


def _build_synthetic_pdf(
    pages_lines: list[list[str]],
    *,
    encrypt_password: str | None = None,
) -> bytes:
    writer = PdfWriter()
    for lines in pages_lines:
        page = writer.add_blank_page(width=612, height=792)
        if lines:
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

    if encrypt_password is not None:
        writer.encrypt(encrypt_password)

    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def _build_image_only_pdf() -> bytes:
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)

    image_stream = DecodedStreamObject()
    image_stream.update(
        {
            NameObject("/Type"): NameObject("/XObject"),
            NameObject("/Subtype"): NameObject("/Image"),
            NameObject("/Width"): NumberObject(1),
            NameObject("/Height"): NumberObject(1),
            NameObject("/ColorSpace"): NameObject("/DeviceGray"),
            NameObject("/BitsPerComponent"): NumberObject(8),
        }
    )
    image_stream.set_data(b"\xff")
    image_ref = writer._add_object(image_stream)

    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/XObject"): DictionaryObject({NameObject("/Im1"): image_ref})}
    )
    content = DecodedStreamObject()
    content.set_data(b"q 100 0 0 100 72 600 cm /Im1 Do Q")
    page[NameObject("/Contents")] = writer._add_object(content)

    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


@pytest.fixture(scope="module")
def api_pg_engine() -> Generator[Engine, None, None]:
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
def clean_db(api_pg_engine: Engine) -> Generator[Session, None, None]:
    with api_pg_engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE TABLE "
                "interview_answers, interview_questions, interview_sessions, "
                "resume_sections, resume_revisions, resume_pages, resumes, practice_owners "
                "RESTART IDENTITY CASCADE"
            )
        )

    session_factory = create_session_factory(api_pg_engine)
    with session_factory() as session:
        yield session


@pytest.fixture
def make_client(clean_db: Session) -> Generator[TestClient, None, None]:
    app = create_app(Settings(_env_file=None, database_url=_get_test_database_url()))
    with TestClient(app) as client:
        yield client


def _new_client() -> TestClient:
    app = create_app(Settings(_env_file=None, database_url=_get_test_database_url()))
    return TestClient(app)


def test_upload_edit_confirm_idempotency_and_revision_history(
    make_client: TestClient,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    sentinel_filename = "private_candidate_alex_rivera.pdf"
    sentinel_secret_line = "Alex Rivera Built 2 distributed APIs"

    pdf_bytes = _build_synthetic_pdf(
        [
            [sentinel_secret_line, "Maintained PostgreSQL schemas"],
            ["Page 2 summary: Built 2 services", "Improved test coverage"],
        ]
    )

    upload_resp = make_client.post(
        "/api/resumes",
        files={"file": (sentinel_filename, pdf_bytes, "application/pdf")},
        data={"title": "Synthetic Engineer Resume"},
    )
    assert upload_resp.status_code == 201
    assert "recruiterai_session" in make_client.cookies

    uploaded = upload_resp.json()
    resume_id = uploaded["id"]
    assert uploaded["status"] == "draft"
    assert uploaded["title"] == "Synthetic Engineer Resume"
    assert uploaded["page_count"] == 2
    assert uploaded["warnings"] == []
    assert uploaded["latest_revision_number"] is None
    assert uploaded["revisions"] == []
    assert [p["page_number"] for p in uploaded["pages"]] == [1, 2]
    assert "\n" in uploaded["pages"][0]["extracted_text"]
    assert uploaded["pages"][1]["extracted_text"] == uploaded["pages"][1]["draft_text"]
    assert uploaded["pages"][1]["is_modified"] is False

    # Edit page 2 draft text; original extraction must remain untouched.
    edit_resp = make_client.patch(
        f"/api/resumes/{resume_id}/pages/2",
        json={"draft_text": "Page 2 summary: Built 5 services\nImproved test coverage"},
    )
    assert edit_resp.status_code == 200
    edited = edit_resp.json()
    assert edited["status"] == "draft"
    assert edited["page"]["page_number"] == 2
    assert "Built 2 services" in edited["page"]["extracted_text"]
    assert "Built 5 services" in edited["page"]["draft_text"]
    assert edited["page"]["is_modified"] is True

    # Confirm revision 1.
    confirm_1 = make_client.post(
        f"/api/resumes/{resume_id}/confirm",
        json={"review_notes": "Corrected service count on page 2"},
    )
    assert confirm_1.status_code == 200
    c1_data = confirm_1.json()
    assert c1_data["status"] == "confirmed"
    assert c1_data["created_new_revision"] is True
    assert c1_data["revision"]["revision_number"] == 1
    rev1_id = c1_data["revision"]["id"]

    # Fetch saved revision 1 and verify corrected text and page number.
    rev1_resp = make_client.get(f"/api/resumes/{resume_id}/revisions/1")
    assert rev1_resp.status_code == 200
    rev1_data = rev1_resp.json()
    assert rev1_data["revision_number"] == 1
    assert rev1_data["pages"][1]["page_number"] == 2
    assert rev1_data["pages"][1]["text"] == "Page 2 summary: Built 5 services\nImproved test coverage"
    assert "Built 5 services" in rev1_data["reviewed_text"]

    # Confirm a second time without edits -> idempotent, no duplicate revision created.
    confirm_repeat = make_client.post(f"/api/resumes/{resume_id}/confirm")
    assert confirm_repeat.status_code == 200
    c_repeat_data = confirm_repeat.json()
    assert c_repeat_data["created_new_revision"] is False
    assert c_repeat_data["revision"]["id"] == rev1_id
    assert c_repeat_data["revision"]["revision_number"] == 1

    detail_after_repeat = make_client.get(f"/api/resumes/{resume_id}").json()
    assert len(detail_after_repeat["revisions"]) == 1

    # Later edit returns resume to draft while revision 1 preserves earlier confirmed text.
    edit_2_resp = make_client.patch(
        f"/api/resumes/{resume_id}/pages/2",
        json={"draft_text": "Page 2 summary: Built 7 fault-tolerant services"},
    )
    assert edit_2_resp.status_code == 200
    assert edit_2_resp.json()["status"] == "draft"

    rev1_still_intact = make_client.get(f"/api/resumes/{resume_id}/revisions/1").json()
    assert (
        rev1_still_intact["pages"][1]["text"]
        == "Page 2 summary: Built 5 services\nImproved test coverage"
    )

    confirm_2 = make_client.post(f"/api/resumes/{resume_id}/confirm")
    assert confirm_2.status_code == 200
    c2_data = confirm_2.json()
    assert c2_data["created_new_revision"] is True
    assert c2_data["revision"]["revision_number"] == 2

    rev1_after_v2 = make_client.get(f"/api/resumes/{resume_id}/revisions/1").json()
    rev2_after_v2 = make_client.get(f"/api/resumes/{resume_id}/revisions/2").json()
    assert "Built 5 services" in rev1_after_v2["pages"][1]["text"]
    assert rev2_after_v2["pages"][1]["text"] == "Page 2 summary: Built 7 fault-tolerant services"

    # Ensure neither filename nor resume text leaked into logs.
    log_text = "\n".join(record.getMessage() for record in caplog.records)
    assert sentinel_filename not in log_text
    assert sentinel_secret_line not in log_text


def test_mixed_blank_and_text_pages_preserve_numbering_and_warnings(
    make_client: TestClient,
) -> None:
    pdf_bytes = _build_synthetic_pdf(
        [
            ["Header line 1", "Experience line 2"],
            [],
            ["Closing page 3"],
        ]
    )
    resp = make_client.post(
        "/api/resumes",
        files={"file": ("mixed_pages.pdf", pdf_bytes, "application/pdf")},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["page_count"] == 3
    assert [p["page_number"] for p in data["pages"]] == [1, 2, 3]
    assert data["pages"][0]["is_blank"] is False
    assert data["pages"][1]["is_blank"] is True
    assert data["pages"][1]["extracted_text"] == ""
    assert data["pages"][2]["is_blank"] is False
    assert any("Page 2" in warning for warning in data["warnings"])


def test_invalid_uploads_return_actionable_errors_and_leave_no_records(
    make_client: TestClient,
    clean_db: Session,
) -> None:
    # 1. Malformed PDF bytes
    malformed = make_client.post(
        "/api/resumes",
        files={"file": ("broken.pdf", b"%PDF-1.4\nnot-valid-xref", "application/pdf")},
    )
    assert malformed.status_code == 422
    assert "valid PDF" in malformed.json()["detail"]

    # 2. Non-PDF content
    non_pdf = make_client.post(
        "/api/resumes",
        files={"file": ("notes.txt", b"Plain text resume", "text/plain")},
    )
    assert non_pdf.status_code == 422
    assert "PDF" in non_pdf.json()["detail"]

    # 3. Encrypted PDF
    encrypted_pdf = _build_synthetic_pdf([["Protected text"]], encrypt_password="secret")
    encrypted = make_client.post(
        "/api/resumes",
        files={"file": ("encrypted.pdf", encrypted_pdf, "application/pdf")},
    )
    assert encrypted.status_code == 422
    assert "encrypted" in encrypted.json()["detail"].lower()

    # 4. Image-only / scanned PDF
    image_only_pdf = _build_image_only_pdf()
    image_only = make_client.post(
        "/api/resumes",
        files={"file": ("scanned.pdf", image_only_pdf, "application/pdf")},
    )
    assert image_only.status_code == 422
    assert "text-based" in image_only.json()["detail"].lower()

    # 5. Over page limit (16 pages > 15)
    over_pages_pdf = _build_synthetic_pdf([[f"Page {i}"] for i in range(1, 17)])
    over_pages = make_client.post(
        "/api/resumes",
        files={"file": ("long.pdf", over_pages_pdf, "application/pdf")},
    )
    assert over_pages.status_code == 422
    assert "15" in over_pages.json()["detail"]

    # 6. Oversized upload (> 5 MiB)
    oversized_bytes = b"%PDF-1.4\n" + (b"0" * (5 * 1024 * 1024 + 1024))
    oversized = make_client.post(
        "/api/resumes",
        files={"file": ("huge.pdf", oversized_bytes, "application/pdf")},
    )
    assert oversized.status_code == 413
    assert "5 MiB" in oversized.json()["detail"]

    # 7. Empty upload
    empty = make_client.post(
        "/api/resumes",
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )
    assert empty.status_code == 422

    # Zero partial resume records should remain in PostgreSQL.
    assert clean_db.scalar(select(func.count()).select_from(Resume)) == 0
    assert clean_db.scalar(select(func.count()).select_from(ResumePage)) == 0
    assert clean_db.scalar(select(func.count()).select_from(ResumeRevision)) == 0


def test_cross_client_isolation_and_deletion_preserves_other_owner(
    clean_db: Session,
) -> None:
    pdf_a = _build_synthetic_pdf([["Client A page 1"], ["Client A page 2"]])
    pdf_b = _build_synthetic_pdf([["Client B page 1"]])

    with _new_client() as client_a, _new_client() as client_b, _new_client() as anon:
        # Anonymous caller without session cookie gets 401.
        assert anon.get("/api/resumes").status_code == 401

        # Forged cookie token not issued by server gets 401.
        anon.cookies.set("recruiterai_session", "client-invented-fake-token")
        assert anon.get("/api/resumes").status_code == 401

        res_a = client_a.post(
            "/api/resumes",
            files={"file": ("resume_a.pdf", pdf_a, "application/pdf")},
        )
        assert res_a.status_code == 201
        resume_a_id = res_a.json()["id"]
        assert client_a.post(f"/api/resumes/{resume_a_id}/confirm").status_code == 200

        # Client B initializes its own session via upload.
        res_b = client_b.post(
            "/api/resumes",
            files={"file": ("resume_b.pdf", pdf_b, "application/pdf")},
        )
        assert res_b.status_code == 201
        resume_b_id = res_b.json()["id"]

        owner_a_id = clean_db.scalar(
            select(Resume.owner_id).where(Resume.id == resume_a_id)
        )
        assert owner_a_id is not None

        # Client B cannot list, read, spoof owner_id, edit, confirm, read revision, or delete A.
        list_b = client_b.get("/api/resumes").json()["resumes"]
        assert [item["id"] for item in list_b] == [resume_b_id]

        assert client_b.get(f"/api/resumes/{resume_a_id}").status_code == 404
        assert (
            client_b.get(
                f"/api/resumes/{resume_a_id}?owner_id={owner_a_id}",
                headers={"X-Owner-Id": str(owner_a_id)},
            ).status_code
            == 404
        )
        assert (
            client_b.patch(
                f"/api/resumes/{resume_a_id}/pages/1",
                json={"draft_text": "Tampered"},
            ).status_code
            == 404
        )
        assert client_b.post(f"/api/resumes/{resume_a_id}/confirm").status_code == 404
        assert client_b.get(f"/api/resumes/{resume_a_id}/revisions/1").status_code == 404
        assert client_b.delete(f"/api/resumes/{resume_a_id}").status_code == 404

        # Client A deletes its own resume; Client B's resume survives.
        del_a = client_a.delete(f"/api/resumes/{resume_a_id}")
        assert del_a.status_code == 204
        assert client_a.get(f"/api/resumes/{resume_a_id}").status_code == 404

        clean_db.expire_all()
        assert (
            clean_db.scalar(
                select(func.count()).select_from(ResumePage).where(ResumePage.resume_id == resume_a_id)
            )
            == 0
        )
        assert (
            clean_db.scalar(
                select(func.count())
                .select_from(ResumeRevision)
                .where(ResumeRevision.resume_id == resume_a_id)
            )
            == 0
        )

        # Client B's resume is untouched.
        get_b = client_b.get(f"/api/resumes/{resume_b_id}")
        assert get_b.status_code == 200
        assert get_b.json()["pages"][0]["extracted_text"] == "Client B page 1"
