import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.data_access import create_resume_with_revision, get_or_create_practice_owner
from app.models import ResumeRevision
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
    invoke_provider_for_excerpts,
)
from app.services.retrieval import (
    NoMatchingEvidenceError,
    RetrievedSection,
    retrieve_relevant_sections,
)

DEFAULT_EVAL_FIXTURE_PATH = (
    Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "synthetic_rag_eval.json"
)


@dataclass(frozen=True)
class EvalCase:
    case_id: str
    resume_key: str
    job_title: str | None
    job_description: str | None
    topic: str | None
    expected_pages: list[int]
    is_no_match: bool
    notes: str


@dataclass(frozen=True)
class CaseEvalResult:
    case_id: str
    is_no_match: bool
    expected_pages: list[int]
    retrieved_pages: list[int]
    retrieved_source_ids: list[str]
    retrieval_hit_at_3: bool
    retrieval_abstained: bool
    retrieval_cited_page: int | None
    retrieval_source_id: str | None
    retrieval_citation_error: str | None
    retrieval_fts_ms: float
    retrieval_total_ms: float
    baseline_cited_page: int | None
    baseline_citation_error: str | None
    baseline_total_ms: float


@dataclass(frozen=True)
class EvalSummary:
    total_cases: int
    positive_cases: int
    no_match_cases: int
    retrieval_hits_at_3: int
    retrieval_misses: list[str]
    retrieval_no_match_abstentions: int
    retrieval_citation_errors: int
    retrieval_expected_page_cited: int
    retrieval_fts_avg_ms: float
    retrieval_total_avg_ms: float
    baseline_citation_errors: int
    baseline_expected_page_cited: int
    baseline_total_avg_ms: float
    cases: list[CaseEvalResult]


def load_synthetic_eval_fixture(
    path: Path = DEFAULT_EVAL_FIXTURE_PATH,
) -> tuple[dict[str, tuple[str, dict[int, str]]], list[EvalCase]]:
    """Load committed synthetic resumes and evaluation cases from JSON."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    resumes: dict[str, tuple[str, dict[int, str]]] = {}
    for key, entry in raw["resumes"].items():
        pages = {int(page_num): str(text) for page_num, text in entry["pages"].items()}
        resumes[key] = (str(entry["title"]), pages)

    cases = [
        EvalCase(
            case_id=str(item["case_id"]),
            resume_key=str(item["resume_key"]),
            job_title=item.get("job_title"),
            job_description=item.get("job_description"),
            topic=item.get("topic"),
            expected_pages=[int(p) for p in item.get("expected_pages", [])],
            is_no_match=bool(item.get("is_no_match", False)),
            notes=str(item.get("notes", "")),
        )
        for item in raw["cases"]
    ]
    return resumes, cases


def _run_baseline_case(
    provider: QuestionProvider,
    *,
    pages: dict[int, str],
    case: EvalCase,
) -> tuple[int | None, str | None, float]:
    start = time.perf_counter()
    try:
        raw = provider.generate_question(
            pages=pages,
            job_title=case.job_title,
            job_description=case.job_description,
        )
        candidate = parse_raw_question_output(raw)
        validated = validate_grounded_question(
            candidate,
            pages=pages,
            job_title=case.job_title,
            job_description=case.job_description,
        )
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        if case.is_no_match:
            return (
                validated.page,
                "Baseline failed to abstain on no-match case (asked off-topic question).",
                elapsed_ms,
            )
        return validated.page, None, elapsed_ms
    except (
        MalformedModelOutputError,
        GroundingValidationError,
        ProviderTimeoutError,
        ProviderUnavailableError,
    ) as exc:
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        return None, str(exc), elapsed_ms


def _run_retrieval_case(
    db: Session,
    *,
    owner_id: Any,
    revision: ResumeRevision,
    pages: dict[int, str],
    provider: QuestionProvider,
    case: EvalCase,
) -> tuple[
    list[int],
    list[str],
    bool,
    bool,
    int | None,
    str | None,
    str | None,
    float,
    float,
]:
    total_start = time.perf_counter()
    fts_start = total_start
    excerpts: list[RetrievedSection] = []
    abstained = False

    try:
        excerpts = retrieve_relevant_sections(
            db,
            owner_id=owner_id,
            revision=revision,
            job_title=case.job_title,
            job_description=case.job_description,
            topic=case.topic,
            limit=3,
        )
    except NoMatchingEvidenceError:
        abstained = True

    fts_ms = (time.perf_counter() - fts_start) * 1000.0
    retrieved_pages = [item.page_number for item in excerpts]
    retrieved_source_ids = [item.source_id for item in excerpts]

    if abstained:
        total_ms = (time.perf_counter() - total_start) * 1000.0
        hit_at_3 = case.is_no_match
        error = None if case.is_no_match else "Retrieval found no matching excerpts (miss)."
        return (
            retrieved_pages,
            retrieved_source_ids,
            hit_at_3,
            True,
            None,
            None,
            error,
            fts_ms,
            total_ms,
        )

    hit_at_3 = (not case.is_no_match) and any(
        page in case.expected_pages for page in retrieved_pages
    )

    try:
        validated, source_id = invoke_provider_for_excerpts(
            provider,
            pages=pages,
            retrieved_excerpts=excerpts,
            job_title=case.job_title,
            job_description=case.job_description,
            topic=case.topic,
            use_interview_method=False,
        )
        total_ms = (time.perf_counter() - total_start) * 1000.0
        error = (
            "Retrieval failed to abstain on no-match case."
            if case.is_no_match
            else None
        )
        return (
            retrieved_pages,
            retrieved_source_ids,
            hit_at_3,
            False,
            validated.page,
            source_id,
            error,
            fts_ms,
            total_ms,
        )
    except (
        MalformedModelOutputError,
        GroundingValidationError,
        ProviderTimeoutError,
        ProviderUnavailableError,
    ) as exc:
        total_ms = (time.perf_counter() - total_start) * 1000.0
        return (
            retrieved_pages,
            retrieved_source_ids,
            hit_at_3,
            False,
            None,
            None,
            str(exc),
            fts_ms,
            total_ms,
        )


def run_rag_evaluation(
    db: Session,
    *,
    provider: QuestionProvider,
    fixture_path: Path = DEFAULT_EVAL_FIXTURE_PATH,
    session_token: str = "synthetic-rag-eval-owner",
) -> EvalSummary:
    """Run PostgreSQL FTS retrieval vs full-resume baseline over the synthetic eval set."""
    resumes_data, cases = load_synthetic_eval_fixture(fixture_path)
    owner = get_or_create_practice_owner(db, session_token=session_token)

    seeded: dict[str, tuple[ResumeRevision, dict[int, str]]] = {}
    for key, (title, pages) in resumes_data.items():
        ordered_pages = [(page_num, pages[page_num]) for page_num in sorted(pages)]
        reviewed_text = "\n\n".join(text for _, text in ordered_pages)
        _, revision = create_resume_with_revision(
            db,
            owner_id=owner.id,
            title=title,
            pages=ordered_pages,
            reviewed_text=reviewed_text,
        )
        seeded[key] = (revision, pages)
    db.commit()

    results: list[CaseEvalResult] = []
    for case in cases:
        revision, pages = seeded[case.resume_key]
        (
            retrieved_pages,
            retrieved_source_ids,
            hit_at_3,
            abstained,
            ret_page,
            ret_source_id,
            ret_err,
            fts_ms,
            ret_total_ms,
        ) = _run_retrieval_case(
            db,
            owner_id=owner.id,
            revision=revision,
            pages=pages,
            provider=provider,
            case=case,
        )
        base_page, base_err, base_total_ms = _run_baseline_case(
            provider,
            pages=pages,
            case=case,
        )
        results.append(
            CaseEvalResult(
                case_id=case.case_id,
                is_no_match=case.is_no_match,
                expected_pages=case.expected_pages,
                retrieved_pages=retrieved_pages,
                retrieved_source_ids=retrieved_source_ids,
                retrieval_hit_at_3=hit_at_3,
                retrieval_abstained=abstained,
                retrieval_cited_page=ret_page,
                retrieval_source_id=ret_source_id,
                retrieval_citation_error=ret_err,
                retrieval_fts_ms=round(fts_ms, 2),
                retrieval_total_ms=round(ret_total_ms, 2),
                baseline_cited_page=base_page,
                baseline_citation_error=base_err,
                baseline_total_ms=round(base_total_ms, 2),
            )
        )

    positive = [r for r in results if not r.is_no_match]
    no_match = [r for r in results if r.is_no_match]
    hits_at_3 = sum(1 for r in positive if r.retrieval_hit_at_3)
    misses = [r.case_id for r in positive if not r.retrieval_hit_at_3]
    abstentions = sum(1 for r in no_match if r.retrieval_abstained)

    return EvalSummary(
        total_cases=len(results),
        positive_cases=len(positive),
        no_match_cases=len(no_match),
        retrieval_hits_at_3=hits_at_3,
        retrieval_misses=misses,
        retrieval_no_match_abstentions=abstentions,
        retrieval_citation_errors=sum(1 for r in results if r.retrieval_citation_error is not None),
        retrieval_expected_page_cited=sum(
            1 for r in positive if r.retrieval_cited_page in r.expected_pages
        ),
        retrieval_fts_avg_ms=round(
            sum(r.retrieval_fts_ms for r in results) / max(len(results), 1), 2
        ),
        retrieval_total_avg_ms=round(
            sum(r.retrieval_total_ms for r in results) / max(len(results), 1), 2
        ),
        baseline_citation_errors=sum(1 for r in results if r.baseline_citation_error is not None),
        baseline_expected_page_cited=sum(
            1 for r in positive if r.baseline_cited_page in r.expected_pages
        ),
        baseline_total_avg_ms=round(
            sum(r.baseline_total_ms for r in results) / max(len(results), 1), 2
        ),
        cases=results,
    )


def summary_to_dict(summary: EvalSummary) -> dict[str, Any]:
    """Convert EvalSummary to a JSON-serializable dict for CLI reporting."""
    return asdict(summary)
