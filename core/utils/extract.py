import io
import logging
import re
from pdfminer.high_level import extract_text as pdfminer_extract_text
from PyPDF2 import PdfReader

# Class for extracting text from PDF files with normalization
def extract_text_from_pdf(file_field) -> str:
    """Extract and normalize text from PDF"""
    logger = logging.getLogger(__name__)
    try:
        file_field.open("rb")
        pdf_bytes = file_field.read()
    finally:
        try:
            file_field.close()
        except Exception:
            pass

    if not pdf_bytes:
        return ""

    # Extract text (primary: pdfminer)
    raw = pdfminer_extract_text(io.BytesIO(pdf_bytes)) or ""

    # Fallback: PyPDF2 for PDFs pdfminer struggles with
    if not raw.strip():
        try:
            reader = PdfReader(io.BytesIO(pdf_bytes))
            pages = []
            for page in reader.pages:
                page_text = page.extract_text() or ""
                pages.append(page_text)
            raw = "\n".join(pages)
        except Exception as exc:
            logger.warning("PyPDF2 fallback failed: %s", exc)
            raw = ""
    
    # Normalize text
    # Remove control characters but keep standard punctuation
    text = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', ' ', raw)
    
    # De-hyphenate line breaks: "word-\nbreak" -> "wordbreak"
    text = re.sub(r'-\s*\n\s*', '', text)
    
    # Replace multiple newlines with double (paragraph breaks)
    text = re.sub(r'\n\s*\n', '\n\n', text)
    
    # Replace single newlines with spaces (reflow paragraphs)
    text = re.sub(r'(?<!\n)\n(?!\n)', ' ', text)
    
    # Collapse multiple spaces
    text = re.sub(r' {2,}', ' ', text)
    
    return text.strip()
