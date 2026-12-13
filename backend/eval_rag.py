import argparse
import json
import sys

from sqlalchemy import delete

from app.config import Settings
from app.data_access import hash_session_token
from app.db.session import create_db_engine, create_session_factory
from app.models import PracticeOwner
from app.services.question_generator import OllamaQuestionProvider
from app.services.rag_eval import run_rag_evaluation, summary_to_dict


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Evaluate PostgreSQL FTS retrieval vs full-resume baseline."
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output machine-readable JSON summary.",
    )
    args = parser.parse_args()

    settings = Settings()
    db_url = settings.test_database_url or settings.database_url
    if not db_url:
        print("Error: DATABASE_URL or TEST_DATABASE_URL must be configured.", file=sys.stderr)
        return 1

    engine = create_db_engine(db_url)
    session_factory = create_session_factory(engine)
    provider = OllamaQuestionProvider(
        base_url=settings.ollama_base_url,
        model_name=settings.ollama_model,
        timeout_seconds=settings.ollama_timeout_seconds,
    )

    eval_token = "synthetic-rag-eval-cli-owner"
    try:
        with session_factory() as db:
            # Ensure clean synthetic eval owner before & after
            token_hash = hash_session_token(eval_token)
            db.execute(delete(PracticeOwner).where(PracticeOwner.session_token_hash == token_hash))
            db.commit()

            summary = run_rag_evaluation(db, provider=provider, session_token=eval_token)

            db.execute(delete(PracticeOwner).where(PracticeOwner.session_token_hash == token_hash))
            db.commit()
    finally:
        engine.dispose()

    if args.json:
        print(json.dumps(summary_to_dict(summary), indent=2))
        return 0

    print("=== Synthetic RAG Evaluation Summary (PostgreSQL FTS vs Full-Resume Baseline) ===")
    print(f"Total cases: {summary.total_cases} ({summary.positive_cases} positive, {summary.no_match_cases} no-match)")
    print(f"Retrieval expected-page hits@3: {summary.retrieval_hits_at_3}/{summary.positive_cases}")
    print(f"Retrieval misses (honest): {summary.retrieval_misses or 'None'}")
    print(f"Retrieval no-match abstentions: {summary.retrieval_no_match_abstentions}/{summary.no_match_cases}")
    print(
        f"Expected page cited: Retrieval={summary.retrieval_expected_page_cited}/{summary.positive_cases} "
        f"| Baseline={summary.baseline_expected_page_cited}/{summary.positive_cases}"
    )
    print(
        f"Citation/grounding errors (incl. un-abstained no-match): "
        f"Retrieval={summary.retrieval_citation_errors}/{summary.total_cases} "
        f"| Baseline={summary.baseline_citation_errors}/{summary.total_cases}"
    )
    print(
        f"Avg latency (ms): Retrieval FTS={summary.retrieval_fts_avg_ms}ms, "
        f"Retrieval total={summary.retrieval_total_avg_ms}ms | "
        f"Baseline total={summary.baseline_total_avg_ms}ms"
    )
    print("\nPer-case details:")
    for case in summary.cases:
        print(
            f"- {case.case_id}: expected={case.expected_pages} "
            f"retrieved_pages={case.retrieved_pages} hit@3={case.retrieval_hit_at_3} "
            f"abstained={case.retrieval_abstained} "
            f"ret_cited={case.retrieval_cited_page} (err={case.retrieval_citation_error}) "
            f"[{case.retrieval_total_ms}ms] | "
            f"base_cited={case.baseline_cited_page} (err={case.baseline_citation_error}) "
            f"[{case.baseline_total_ms}ms]"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
