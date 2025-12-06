import io
import logging
import re
from pdfminer.high_level import extract_text as pdfminer_extract_text
from PyPDF2 import PdfReader

def extract_text_from_pdf(file_field) -> str:
    """
    Get text out of PDF and make it cleaner.
    Note: pdfminer still doesn't behave as intended in all scenarios with,
    specific files.

    Args:
        file_field: Django FileField containing the PDF.
    Returns:
        Cleaned text extracted from the PDF.
    """
    logger = logging.getLogger(__name__)

    file_field.open("rb")
    pdf_bytes = file_field.read()
    file_field.close()
    
    raw = pdfminer_extract_text(io.BytesIO(pdf_bytes)) or ""

    if not raw.strip():
        try:
            reader = PdfReader(io.BytesIO(pdf_bytes))
            parts = []
            for pg in reader.pages:
                txt = pg.extract_text() or ""
                parts.append(txt)
            raw = "\n".join(parts)
        except Exception as exc:
            logger.warning("PyPDF2 fallback failed: %s", exc)
            raw = ""
    
   # basic cleanup of document
    text = re.sub(r'[\x00-\x1F\x7F]', ' ', raw)
    text = re.sub(r'-\s*\n\s*', '', text)
    text = re.sub(r'\n\s*\n', '\n\n', text)
    text = re.sub(r'(?<!\n)\n(?!\n)', ' ', text)
    text = re.sub(r' {2,}', ' ', text)

    return text.strip()
