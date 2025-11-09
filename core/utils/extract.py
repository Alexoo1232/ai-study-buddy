import io
from PyPDF2 import PdfReader

def extract_text_from_pdf(file_field):
    try:
        if hasattr(file_field, 'read'):
            file_field.seek(0)
            pdf_bytes = file_field.read()
            reader = PdfReader(io.BytesIO(pdf_bytes))
        else:
            reader = PdfReader(file_field)
    except Exception as e:
        return f"Error reading PDF: {e}"
    
    text = []
    for page in reader.pages:
        text.append(page.extract_text() or "")
    return "\n".join(text)
