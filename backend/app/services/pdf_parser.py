import hashlib
import io
from dataclasses import dataclass

from fastapi import UploadFile
from pypdf import PdfReader
from pypdf.errors import FileNotDecryptedError, PdfReadError, PdfStreamError

MAX_PDF_BYTES = 5 * 1024 * 1024  # 5 MiB
MAX_PDF_PAGES = 15
READ_CHUNK_BYTES = 64 * 1024


class PdfValidationError(Exception):
    """Actionable validation failure raised when parsing a resume PDF."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


@dataclass(frozen=True, slots=True)
class ExtractedPdfPage:
    page_number: int
    text: str
    is_blank: bool


@dataclass(frozen=True, slots=True)
class ParsedPdfDocument:
    pages: list[ExtractedPdfPage]
    warnings: list[str]
    sha256_checksum: str


def _normalize_page_text(raw_text: str | None) -> str:
    if not raw_text:
        return ""
    return raw_text.replace("\r\n", "\n").replace("\r", "\n")


async def read_and_parse_pdf(upload: UploadFile) -> ParsedPdfDocument:
    """Read a bounded PDF upload, extract 1-based page text, and discard raw bytes."""
    buffer = io.BytesIO()
    hasher = hashlib.sha256()
    total_bytes = 0

    try:
        while True:
            remaining = MAX_PDF_BYTES - total_bytes + 1
            chunk = await upload.read(min(READ_CHUNK_BYTES, remaining))
            if not chunk:
                break
            total_bytes += len(chunk)
            if total_bytes > MAX_PDF_BYTES:
                raise PdfValidationError(
                    413,
                    "PDF exceeds the 5 MiB maximum upload size. "
                    "Please upload a smaller text-based PDF.",
                )
            buffer.write(chunk)
            hasher.update(chunk)

        if total_bytes == 0:
            raise PdfValidationError(
                422,
                "Uploaded file is empty. Please upload a valid text-based PDF.",
            )

        raw_prefix = buffer.getvalue()[:1024].lstrip()
        if not raw_prefix.startswith(b"%PDF-"):
            raise PdfValidationError(
                422,
                "Uploaded file is not a valid PDF document. "
                "Please upload an unencrypted text-based PDF.",
            )

        buffer.seek(0)
        try:
            reader = PdfReader(buffer, strict=False)
            if reader.is_encrypted:
                raise PdfValidationError(
                    422,
                    "This PDF is encrypted or password-protected. "
                    "Please remove password protection and upload an unencrypted text-based PDF.",
                )

            page_count = len(reader.pages)
            if page_count == 0:
                raise PdfValidationError(
                    422,
                    "PDF contains no pages. Please upload a valid text-based PDF.",
                )
            if page_count > MAX_PDF_PAGES:
                raise PdfValidationError(
                    422,
                    f"PDF has {page_count} pages, which exceeds the {MAX_PDF_PAGES}-page limit. "
                    f"Please upload a resume with {MAX_PDF_PAGES} or fewer pages.",
                )

            pages: list[ExtractedPdfPage] = []
            warnings: list[str] = []
            for page_number, page in enumerate(reader.pages, start=1):
                extracted = _normalize_page_text(page.extract_text())
                is_blank = not extracted.strip()
                pages.append(
                    ExtractedPdfPage(
                        page_number=page_number,
                        text=extracted,
                        is_blank=is_blank,
                    )
                )
                if is_blank:
                    warnings.append(
                        f"Page {page_number} contains no extractable text (blank or scanned)."
                    )
        except PdfValidationError:
            raise
        except FileNotDecryptedError as exc:
            raise PdfValidationError(
                422,
                "This PDF is encrypted or password-protected. "
                "Please remove password protection and upload an unencrypted text-based PDF.",
            ) from exc
        except (
            PdfReadError,
            PdfStreamError,
            KeyError,
            IndexError,
            TypeError,
            ValueError,
            OSError,
        ) as exc:
            raise PdfValidationError(
                422,
                "Could not parse the uploaded file as a valid PDF. "
                "Please verify the file is not corrupted and try again.",
            ) from exc

        if all(page.is_blank for page in pages):
            raise PdfValidationError(
                422,
                "No extractable text was found in this PDF (it appears to be image-only or "
                "scanned). Please upload a text-based PDF copy.",
            )

        return ParsedPdfDocument(
            pages=pages,
            warnings=warnings,
            sha256_checksum=hasher.hexdigest(),
        )
    finally:
        buffer.close()
        await upload.close()
