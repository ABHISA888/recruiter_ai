import json
import re
from collections.abc import Sequence

from pydantic import ValidationError

from app.schemas.interviews import RawInterviewFeedbackOut
from app.schemas.questions import RawGroundedQuestionOut
from app.services.retrieval import RetrievedSection


class MalformedModelOutputError(Exception):
    """Raised when the model returns invalid JSON or fails schema validation."""

    def __init__(self, detail: str = "Model returned malformed question output.") -> None:
        super().__init__(detail)
        self.detail = detail


class GroundingValidationError(Exception):
    """Raised when the generated question is not strictly supported by the cited page quote."""

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


_NUMBER_RE = re.compile(r"\b\d+(?:\.\d+)?\b")
_WORD_RE = re.compile(r"[a-z0-9][a-z0-9+.#/-]*", re.IGNORECASE)
_ACRONYM_RE = re.compile(r"\b[A-Z][A-Z0-9/+.#-]{1,}\b")
_PRESUPPOSITION_VERB_RE = re.compile(
    r"\b(?:when|how|since|after)\s+you\s+"
    r"(led|managed|architected|mentored|scaled|migrated|founded|directed)\b",
    re.IGNORECASE,
)
_PRESUPPOSITION_NOUN_RE = re.compile(
    r"\byour\s+(?:experience\s+(?:with|in|leading|managing)|leadership\s+of|migration\s+to)\b",
    re.IGNORECASE,
)
_HIRE_DECISION_RE = re.compile(
    r"\b(?:strong\s+hire|no\s+hire|weak\s+hire|lean\s+hire|hire\s+decision|hiring\s+decision|"
    r"recommend(?:ed)?\s+(?:hiring|to\s+hire|rejecting|rejection)|do\s+not\s+hire|"
    r"advance\s+to\s+next\s+round|pass\s*/\s*fail)\b",
    re.IGNORECASE,
)
_RANKING_SCORE_RE = re.compile(
    r"\b(?:\d+(?:\.\d+)?\s*/\s*(?:5|10|100)|"
    r"(?:score|rating|rank(?:ing)?|percentile)\s*(?:of|:|=|is)?\s*\d+(?:\.\d+)?|"
    r"\d{1,3}\s*%\s*(?:match|fit|score|compatibility)|top\s+\d{1,2}\s*%)\b",
    re.IGNORECASE,
)
_PERSONALITY_SCORE_RE = re.compile(
    r"\b(?:personality\s+(?:score|type|profile|assessment|trait)|eq\s+score|"
    r"cultural\s+fit\s+score|big\s+five|mbti|enneagram|extroversion|neuroticism|"
    r"conscientiousness|agreeableness)\b",
    re.IGNORECASE,
)

_GENERIC_STOPWORDS = frozenset(
    {
        "about",
        "across",
        "after",
        "align",
        "among",
        "and",
        "any",
        "approach",
        "are",
        "ask",
        "based",
        "been",
        "before",
        "between",
        "build",
        "building",
        "built",
        "candidate",
        "can",
        "challenge",
        "challenges",
        "could",
        "currently",
        "data",
        "describe",
        "design",
        "designed",
        "detail",
        "details",
        "developer",
        "did",
        "does",
        "during",
        "engineer",
        "engineering",
        "ensure",
        "example",
        "experience",
        "explain",
        "for",
        "from",
        "had",
        "handle",
        "have",
        "how",
        "into",
        "interview",
        "job",
        "looking",
        "maintain",
        "maintained",
        "make",
        "more",
        "most",
        "need",
        "one",
        "our",
        "out",
        "over",
        "position",
        "preferred",
        "project",
        "projects",
        "question",
        "reliability",
        "required",
        "requirement",
        "requirements",
        "role",
        "senior",
        "service",
        "services",
        "should",
        "skills",
        "software",
        "some",
        "specific",
        "strong",
        "such",
        "system",
        "systems",
        "team",
        "tell",
        "than",
        "that",
        "the",
        "their",
        "them",
        "these",
        "they",
        "this",
        "those",
        "through",
        "time",
        "tool",
        "tools",
        "tradeoffs",
        "use",
        "used",
        "using",
        "walk",
        "was",
        "were",
        "what",
        "when",
        "where",
        "which",
        "while",
        "who",
        "why",
        "will",
        "with",
        "work",
        "worked",
        "working",
        "would",
        "year",
        "years",
        "you",
        "your",
    }
)

_KNOWN_TECH_TERMS = frozenset(
    {
        "angular",
        "ansible",
        "aws",
        "azure",
        "celery",
        "ci/cd",
        "django",
        "docker",
        "elasticsearch",
        "fastapi",
        "flask",
        "gcp",
        "go",
        "golang",
        "grafana",
        "graphql",
        "grpc",
        "helm",
        "java",
        "jenkins",
        "kafka",
        "kubernetes",
        "k8s",
        "linux",
        "llm",
        "microservices",
        "ml",
        "mongodb",
        "mysql",
        "nextjs",
        "nginx",
        "node",
        "nodejs",
        "ollama",
        "orm",
        "postgres",
        "postgresql",
        "prometheus",
        "pydantic",
        "pypdf",
        "python",
        "pytorch",
        "rabbitmq",
        "rag",
        "react",
        "redis",
        "rust",
        "snowflake",
        "spark",
        "sql",
        "sqlalchemy",
        "sqlite",
        "tensorflow",
        "terraform",
        "typescript",
        "uvicorn",
        "vue",
    }
)

_TOKEN_ALIASES = {
    "postgres": "postgresql",
    "k8s": "kubernetes",
    "nodejs": "node",
    "golang": "go",
}


def _normalize_token(token: str) -> str:
    cleaned = token.lower().strip(".,:;!?()[]{}\"'`")
    if cleaned in _TOKEN_ALIASES:
        return _TOKEN_ALIASES[cleaned]
    if len(cleaned) > 4 and cleaned.endswith("ies"):
        return f"{cleaned[:-3]}y"
    if len(cleaned) > 3 and cleaned.endswith("s") and not cleaned.endswith("ss"):
        return cleaned[:-1]
    return cleaned


def _extract_normalized_tokens(text: str) -> set[str]:
    tokens: set[str] = set()
    for raw in _WORD_RE.findall(text):
        norm = _normalize_token(raw)
        if norm:
            tokens.add(norm)
    return tokens


def _strip_code_fences(raw_text: str) -> str:
    stripped = raw_text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        stripped = "\n".join(lines).strip()
    return stripped


def parse_raw_question_output(raw_text: str) -> RawGroundedQuestionOut:
    """Parse and schema-validate the model's JSON output."""
    cleaned = _strip_code_fences(raw_text)
    if not cleaned:
        raise MalformedModelOutputError("Model returned an empty response.")

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise MalformedModelOutputError("Model returned invalid JSON output.") from exc

    if not isinstance(parsed, dict):
        raise MalformedModelOutputError("Model output must be a JSON object.")

    try:
        return RawGroundedQuestionOut.model_validate(parsed)
    except ValidationError as exc:
        raise MalformedModelOutputError(
            "Model output did not match the required question schema."
        ) from exc


def validate_grounded_question(
    candidate: RawGroundedQuestionOut,
    *,
    pages: dict[int, str],
    job_title: str | None = None,
    job_description: str | None = None,
) -> RawGroundedQuestionOut:
    """Verify exact quote presence on the cited page and check premise support."""
    if candidate.page not in pages:
        raise GroundingValidationError(
            f"Generated question cited page {candidate.page}, which does not exist in this revision."
        )

    normalized_pages = {
        page_num: text.replace("\r\n", "\n").replace("\r", "\n")
        for page_num, text in pages.items()
    }
    cited_quote = candidate.source_quote.replace("\r\n", "\n").replace("\r", "\n").strip()
    if len(cited_quote) < 8:
        raise GroundingValidationError("Cited quote is too short to verify grounding.")

    target_page_text = normalized_pages[candidate.page]
    if cited_quote not in target_page_text:
        appears_elsewhere = any(
            page_num != candidate.page and cited_quote in page_text
            for page_num, page_text in normalized_pages.items()
        )
        if appears_elsewhere:
            raise GroundingValidationError(
                f"Cited quote does not appear on page {candidate.page} of the selected revision."
            )
        raise GroundingValidationError(
            "Cited quote was not found verbatim in the confirmed resume revision."
        )

    question_text = candidate.question.strip()

    # 1. Numeric quantities in the question must appear in the cited quote.
    quote_numbers = set(_NUMBER_RE.findall(cited_quote))
    question_numbers = set(_NUMBER_RE.findall(question_text))
    unsupported_numbers = question_numbers - quote_numbers
    if unsupported_numbers:
        raise GroundingValidationError(
            "Generated question introduces numeric claims not supported by the cited quote."
        )

    quote_tokens = _extract_normalized_tokens(cited_quote)
    question_tokens = _extract_normalized_tokens(question_text)

    # 2. Job-context terms absent from the quote must not leak into the question as candidate claims.
    combined_job = " ".join(part for part in (job_title, job_description) if part)
    if combined_job.strip():
        job_tokens = {
            tok
            for tok in _extract_normalized_tokens(combined_job)
            if len(tok) >= 3 and tok not in _GENERIC_STOPWORDS
        }
        job_only_tokens = job_tokens - quote_tokens
        leaked_job_tokens = question_tokens & job_only_tokens
        if leaked_job_tokens:
            raise GroundingValidationError(
                "Generated question assumes experience from job context beyond the cited quote."
            )

    # 3. Specific technical terms or uppercase acronyms in the question must appear in the quote.
    tech_in_question = {
        tok
        for tok in question_tokens
        if tok in {_normalize_token(term) for term in _KNOWN_TECH_TERMS}
    }
    for acronym in _ACRONYM_RE.findall(question_text):
        norm_acronym = _normalize_token(acronym)
        if norm_acronym not in _GENERIC_STOPWORDS and len(norm_acronym) >= 2:
            tech_in_question.add(norm_acronym)

    unsupported_tech = tech_in_question - quote_tokens
    if unsupported_tech:
        raise GroundingValidationError(
            "Generated question references technologies or terms beyond the cited quote."
        )

    # 4. Assertive leadership/scope presuppositions must be grounded in the quote.
    for match in _PRESUPPOSITION_VERB_RE.finditer(question_text):
        verb_norm = _normalize_token(match.group(1))
        if verb_norm not in quote_tokens:
            raise GroundingValidationError(
                "Generated question presupposes experience or leadership scope beyond the cited quote."
            )
    if _PRESUPPOSITION_NOUN_RE.search(question_text) and not (
        {"lead", "led", "manage", "managed", "leadership", "migrate", "migrated"} & quote_tokens
    ):
        raise GroundingValidationError(
            "Generated question presupposes experience or leadership scope beyond the cited quote."
        )

    return RawGroundedQuestionOut(
        question=question_text,
        source_quote=cited_quote,
        page=candidate.page,
    )


def validate_grounded_question_against_excerpts(
    candidate: RawGroundedQuestionOut,
    *,
    pages: dict[int, str],
    retrieved_excerpts: Sequence[RetrievedSection],
    job_title: str | None = None,
    job_description: str | None = None,
) -> tuple[RawGroundedQuestionOut, str]:
    """Verify the quote against both the original cited page and retrieved excerpts."""
    validated = validate_grounded_question(
        candidate,
        pages=pages,
        job_title=job_title,
        job_description=job_description,
    )

    matched_source_id: str | None = None
    for excerpt in retrieved_excerpts:
        if excerpt.page_number != validated.page:
            continue
        normalized_excerpt = excerpt.section_text.replace("\r\n", "\n").replace("\r", "\n")
        if validated.source_quote in normalized_excerpt:
            matched_source_id = excerpt.source_id
            break

    if matched_source_id is None:
        raise GroundingValidationError(
            f"Cited quote was not found in the retrieved resume excerpts for page {validated.page}."
        )

    return validated, matched_source_id


def parse_raw_feedback_output(raw_text: str) -> RawInterviewFeedbackOut:
    """Parse and schema-validate the model's final interview feedback JSON."""
    cleaned = _strip_code_fences(raw_text)
    if not cleaned:
        raise MalformedModelOutputError("Model returned an empty feedback response.")

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise MalformedModelOutputError("Model returned invalid JSON feedback output.") from exc

    if not isinstance(parsed, dict):
        raise MalformedModelOutputError("Model feedback output must be a JSON object.")

    try:
        return RawInterviewFeedbackOut.model_validate(parsed)
    except ValidationError as exc:
        raise MalformedModelOutputError(
            "Model feedback output did not match the required feedback schema."
        ) from exc


def validate_interview_feedback(
    candidate: RawInterviewFeedbackOut,
    *,
    valid_turns: set[int],
) -> RawInterviewFeedbackOut:
    """Ensure final feedback is tied to answered turns without scores or hire decisions."""
    if candidate.strength_turn_number not in valid_turns:
        raise GroundingValidationError(
            f"Feedback strength referenced invalid turn {candidate.strength_turn_number}."
        )
    if candidate.suggestion_turn_number not in valid_turns:
        raise GroundingValidationError(
            f"Feedback suggestion referenced invalid turn {candidate.suggestion_turn_number}."
        )

    strength_text = candidate.strength.strip()
    suggestion_text = candidate.suggestion.strip()
    if len(strength_text) < 10 or len(suggestion_text) < 10:
        raise GroundingValidationError("Feedback strength and suggestion must be specific.")

    combined_text = f"{strength_text}\n{suggestion_text}"
    if (
        _HIRE_DECISION_RE.search(combined_text)
        or _RANKING_SCORE_RE.search(combined_text)
        or _PERSONALITY_SCORE_RE.search(combined_text)
    ):
        raise GroundingValidationError(
            "Feedback must not include rankings, hire decisions, or personality scores."
        )

    return RawInterviewFeedbackOut(
        strength=strength_text,
        strength_turn_number=candidate.strength_turn_number,
        suggestion=suggestion_text,
        suggestion_turn_number=candidate.suggestion_turn_number,
    )
