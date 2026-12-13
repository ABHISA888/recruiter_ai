import hashlib
import re
import uuid
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import ResumeRevision, ResumeSection

DEFAULT_RETRIEVAL_LIMIT = 3

_WORD_TOKEN_RE = re.compile(r"[a-zA-Z0-9]+")
_HEADING_LINE_RE = re.compile(r"^(?:[A-Z][A-Za-z0-9 &/.-]{1,48}:?|Page\s+\d+\b.*)$")

_QUERY_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "been",
        "being",
        "by",
        "can",
        "candidate",
        "could",
        "do",
        "does",
        "during",
        "experience",
        "experienced",
        "for",
        "from",
        "had",
        "has",
        "have",
        "having",
        "how",
        "in",
        "into",
        "is",
        "it",
        "its",
        "job",
        "knowledge",
        "looking",
        "must",
        "need",
        "needs",
        "of",
        "on",
        "or",
        "our",
        "position",
        "preferred",
        "require",
        "required",
        "requires",
        "role",
        "seeking",
        "should",
        "skill",
        "skills",
        "strong",
        "team",
        "that",
        "the",
        "their",
        "them",
        "these",
        "they",
        "this",
        "those",
        "to",
        "use",
        "used",
        "using",
        "was",
        "we",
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


class NoMatchingEvidenceError(Exception):
    """Raised when PostgreSQL full-text search finds no matching resume sections."""

    def __init__(
        self,
        detail: str = (
            "No matching resume evidence was found in the confirmed revision for the provided "
            "role, job description, or topic. Broaden the topic or update your resume review."
        ),
    ) -> None:
        super().__init__(detail)
        self.detail = detail


@dataclass(frozen=True)
class SectionChunk:
    """Deterministic section slice extracted from a confirmed resume revision page."""

    section_index: int
    page_number: int
    source_id: str
    section_text: str


@dataclass(frozen=True)
class RetrievedSection:
    """Ranked section excerpt returned by PostgreSQL full-text search."""

    source_id: str
    page_number: int
    section_text: str
    rank: float


def _is_heading_line(line: str) -> bool:
    stripped = line.strip()
    if not stripped or len(stripped) > 50:
        return False
    if stripped.startswith(("-", "*", "•")):
        return False
    if stripped.endswith("."):
        return False
    return bool(_HEADING_LINE_RE.match(stripped))


def _split_long_block(block: str, *, max_chars: int = 450, max_lines: int = 6) -> list[str]:
    lines = [line.rstrip() for line in block.splitlines() if line.strip()]
    if not lines:
        return []
    if len(lines) <= max_lines and len(block) <= max_chars:
        return ["\n".join(lines)]

    chunks: list[str] = []
    current: list[str] = []
    current_len = 0

    for line in lines:
        starts_new_heading = bool(current) and _is_heading_line(line) and len(current) >= 2
        would_exceed = bool(current) and (
            len(current) >= max_lines or current_len + len(line) + 1 > max_chars
        )
        if starts_new_heading or would_exceed:
            chunks.append("\n".join(current))
            current = [line]
            current_len = len(line)
        else:
            current.append(line)
            current_len += len(line) + (1 if len(current) > 1 else 0)

    if current:
        chunks.append("\n".join(current))
    return chunks


def split_pages_into_sections(pages: dict[int, str]) -> list[SectionChunk]:
    """Split confirmed revision pages into sections with deterministic source IDs."""
    sections: list[SectionChunk] = []
    global_index = 0

    for page_number in sorted(pages):
        raw_page = pages[page_number].replace("\r\n", "\n").replace("\r", "\n").strip()
        if not raw_page:
            continue

        raw_blocks = [blk.strip() for blk in re.split(r"\n\s*\n+", raw_page) if blk.strip()]
        merged_blocks: list[str] = []
        idx = 0
        while idx < len(raw_blocks):
            blk = raw_blocks[idx]
            if (
                "\n" not in blk
                and len(blk) <= 45
                and _is_heading_line(blk)
                and idx + 1 < len(raw_blocks)
            ):
                merged_blocks.append(f"{blk}\n{raw_blocks[idx + 1]}")
                idx += 2
            else:
                merged_blocks.append(blk)
                idx += 1

        page_chunks: list[str] = []
        for block in merged_blocks:
            page_chunks.extend(_split_long_block(block))

        for page_sec_idx, chunk_text in enumerate(page_chunks, start=1):
            global_index += 1
            digest = hashlib.sha256(
                f"{page_number}:{page_sec_idx}:{chunk_text}".encode()
            ).hexdigest()[:8]
            source_id = f"p{page_number}-s{page_sec_idx}-{digest}"
            sections.append(
                SectionChunk(
                    section_index=global_index,
                    page_number=page_number,
                    source_id=source_id,
                    section_text=chunk_text,
                )
            )

    return sections


def extract_revision_pages_map(revision: ResumeRevision) -> dict[int, str]:
    """Return non-empty 1-based page text mapping from a confirmed resume revision."""
    if revision.pages_snapshot:
        return {
            int(item["page_number"]): str(item["text"])
            for item in revision.pages_snapshot
            if str(item.get("text", "")).strip()
        }
    return {1: revision.reviewed_text} if revision.reviewed_text.strip() else {}


def build_fts_query_expression(
    *,
    job_title: str | None = None,
    job_description: str | None = None,
    topic: str | None = None,
) -> tuple[bool, str | None]:
    """Build a safe OR-joined PostgreSQL tsquery expression from role/JD/topic inputs.

    Returns ``(query_supplied, tsquery_expression)``. When ``query_supplied`` is False,
    the caller did not specify a search query; when True and ``tsquery_expression`` is
    None, the query contained no searchable non-stopword terms.
    """
    parts = [
        part.strip()
        for part in (topic, job_title, job_description)
        if part is not None and part.strip()
    ]
    if not parts:
        return False, None

    raw_tokens = _WORD_TOKEN_RE.findall(" ".join(parts).lower())
    meaningful = list(
        dict.fromkeys(
            tok for tok in raw_tokens if len(tok) >= 2 and tok not in _QUERY_STOPWORDS
        )
    )
    if not meaningful:
        return True, None

    return True, " | ".join(meaningful)


def index_revision_sections(
    db: Session,
    *,
    owner_id: uuid.UUID,
    resume_id: uuid.UUID,
    revision: ResumeRevision,
) -> list[ResumeSection]:
    """Ensure confirmed revision pages are indexed into resume_sections for FTS."""
    if revision.resume is not None and revision.resume.owner_id != owner_id:
        return []

    existing = list(
        db.scalars(
            select(ResumeSection)
            .where(
                ResumeSection.owner_id == owner_id,
                ResumeSection.resume_revision_id == revision.id,
            )
            .order_by(ResumeSection.section_index.asc())
        ).all()
    )
    if existing:
        return existing

    pages = extract_revision_pages_map(revision)
    chunks = split_pages_into_sections(pages)
    if not chunks:
        return []

    created: list[ResumeSection] = []
    for chunk in chunks:
        row = ResumeSection(
            owner_id=owner_id,
            resume_id=resume_id,
            resume_revision_id=revision.id,
            section_index=chunk.section_index,
            source_id=chunk.source_id,
            page_number=chunk.page_number,
            section_text=chunk.section_text,
        )
        db.add(row)
        created.append(row)

    db.flush()
    return created


def retrieve_relevant_sections(
    db: Session,
    *,
    owner_id: uuid.UUID,
    revision: ResumeRevision,
    job_title: str | None = None,
    job_description: str | None = None,
    topic: str | None = None,
    limit: int = DEFAULT_RETRIEVAL_LIMIT,
) -> list[RetrievedSection]:
    """Retrieve up to ``limit`` owner- and revision-scoped excerpts via PostgreSQL FTS."""
    indexed = index_revision_sections(
        db,
        owner_id=owner_id,
        resume_id=revision.resume_id,
        revision=revision,
    )
    if not indexed:
        raise NoMatchingEvidenceError(
            "Confirmed revision contains no indexed text to retrieve evidence from."
        )

    query_supplied, tsquery_expr = build_fts_query_expression(
        job_title=job_title,
        job_description=job_description,
        topic=topic,
    )

    if not query_supplied:
        rows = db.scalars(
            select(ResumeSection)
            .where(
                ResumeSection.owner_id == owner_id,
                ResumeSection.resume_revision_id == revision.id,
            )
            .order_by(ResumeSection.page_number.asc(), ResumeSection.section_index.asc())
            .limit(limit)
        ).all()
        return [
            RetrievedSection(
                source_id=row.source_id,
                page_number=row.page_number,
                section_text=row.section_text,
                rank=0.0,
            )
            for row in rows
        ]

    if tsquery_expr is None:
        raise NoMatchingEvidenceError()

    ts_query = func.to_tsquery("english", tsquery_expr)
    rank_expr = func.ts_rank_cd(ResumeSection.search_vector, ts_query)
    stmt = (
        select(ResumeSection, rank_expr.label("rank"))
        .where(
            ResumeSection.owner_id == owner_id,
            ResumeSection.resume_revision_id == revision.id,
            ResumeSection.search_vector.op("@@")(ts_query),
        )
        .order_by(
            rank_expr.desc(),
            ResumeSection.page_number.asc(),
            ResumeSection.section_index.asc(),
        )
        .limit(limit)
    )
    results = db.execute(stmt).all()
    if not results:
        raise NoMatchingEvidenceError()

    return [
        RetrievedSection(
            source_id=section.source_id,
            page_number=section.page_number,
            section_text=section.section_text,
            rank=float(rank or 0.0),
        )
        for section, rank in results
    ]


def excerpts_to_pages_map(excerpts: list[RetrievedSection]) -> dict[int, str]:
    """Group retrieved excerpts by their original 1-based page number."""
    grouped: dict[int, list[str]] = {}
    for excerpt in sorted(excerpts, key=lambda item: (item.page_number, item.source_id)):
        grouped.setdefault(excerpt.page_number, []).append(excerpt.section_text)
    return {page: "\n\n".join(texts) for page, texts in grouped.items()}
