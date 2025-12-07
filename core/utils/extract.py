import io
import logging
import re
from pdfminer.high_level import extract_text as pdfminer_extract_text
from PyPDF2 import PdfReader

logger = logging.getLogger(__name__)


def extract_text_from_pdf(file_field) -> str:
    """Pull text from a PDF and scrub obvious junk."""
    file_field.open("rb")
    pdf_bytes = file_field.read()
    file_field.close()

    raw = pdfminer_extract_text(io.BytesIO(pdf_bytes)) or ""

    if not raw.strip():
        try:
            reader = PdfReader(io.BytesIO(pdf_bytes))
            parts = []
            for pg in reader.pages:
                parts.append(pg.extract_text() or "")
            raw = "\n".join(parts)
        except Exception as exc:
            logger.warning("PyPDF2 fallback failed: %s", exc)
            raw = ""

    return _clean_pdf_text(raw)


def _clean_pdf_text(raw: str) -> str:
    # strip control chars, soft hyphen breaks, stray newlines/spaces
    text = re.sub(r'[\x00-\x1F\x7F]', ' ', raw)
    text = re.sub(r'-\s*\n\s*', '', text)
    text = re.sub(r'\n\s*\n', '\n\n', text)
    text = re.sub(r'(?<!\n)\n(?!\n)', ' ', text)
    text = re.sub(r' {2,}', ' ', text)
    return text.strip()
