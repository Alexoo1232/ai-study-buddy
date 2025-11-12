import io
from PyPDF2 import PdfReader

def extract_text_from_pdf(file_field):
    text = ""
    try:
        file_field.open("rb")
        reader = PdfReader(file_field)
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n"
        file_field.close()
    except Exception as e:
        print(f"Error extracting text from PDF: {e}")
    return text.strip()