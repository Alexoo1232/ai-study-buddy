from django.shortcuts import render
import logging
import os
import re
from collections import Counter
import requests
from dotenv import load_dotenv
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.decorators import api_view
from rest_framework import status
from .models import UploadDocument
from .serializers import UploadedDocumentSerializer
from .utils.extract import extract_text_from_pdf

# Load environment variables for Hugging Face(API) authentication
load_dotenv()
HEADERS = {"Authorization": f"Bearer {os.getenv('HF_API_TOKEN')}"}

MAX_TEXT_LENGTH = 64000  # Max length to avoid model failures
MAX_UPLOAD_SIZE = 10 * 1024 * 1024  # 10 MB max upload size
EXTRACT_PREVIEW_LENGTH = 12000  # How much text shown in the User Interface
ALLOWED_EXTENSIONS = {".pdf", ".txt"}  # Allowed file extensions
ALLOWED_MIME_TYPES = {"application/pdf", "text/plain"}
CHUNK_WORDS = 400  # Words per chunk when separating long texts

logger = logging.getLogger(__name__)

# Requests full summarization from Hugging Face(API)
def summarize_full_text(text: str):
    API_URL = "https://router.huggingface.co/hf-inference/models/facebook/bart-large-cnn"

    # Pick a min/max length that matches the input size
    input_length = len(text.split())  # Word count
    min_length = max(30, int(input_length * 0.20))  # At least 30 words, ~20% of input
    max_length = max(min_length + 50, int(input_length * 0.50))  # ~50% of input

    # Shorten the summary to avoid too long text
    min_length = min(min_length, 200)
    max_length = min(max_length, 600)
    
    logger.info("Summarization request: %s words | range %s-%s", input_length, min_length, max_length)

    try:
        payload = {
            "inputs": text,
            "parameters": {
                "max_length": max_length,
                "min_length": min_length,
                "do_sample": False,
                "early_stopping": True,
            },
        }
        response = requests.post(API_URL, headers=HEADERS, json=payload, timeout=60)
        if response.status_code == 400:

            # Try again with shortened input if model struggles
            truncated = " ".join(text.split()[:800])
            logger.warning("Summarization 400; retrying with truncated input (%s words)", len(truncated.split()))
            payload["inputs"] = truncated
            response = requests.post(API_URL, headers=HEADERS, json=payload, timeout=60)

        if response.status_code == 200:
            data = response.json()
            if data and isinstance(data, list) and data[0].get("summary_text"):
                return data[0].get("summary_text", "")
            logger.warning("Summarization returned an unexpected payload: %s", data)
            return None

        logger.warning("Summarization failed: %s - %s", response.status_code, response.text)
        return None
    except Exception as e:
        logger.exception("Error calling HF API: %s", e)
        return None


# Summarize long text in parts, then combine smaller summaries together
def summarize_in_chunks(text: str):
    words = text.split()
    chunks = [" ".join(words[i:i + CHUNK_WORDS]) for i in range(0, len(words), CHUNK_WORDS)]
    partials = []
    for idx, chunk in enumerate(chunks):
        summary = summarize_full_text(chunk)
        if summary:
            partials.append(summary)
        logger.info("Chunk %s/%s summarized (%s words)", idx + 1, len(chunks), len(chunk.split()))

    if not partials:
        return None

    combined = " ".join(partials)

    return combined


def make_summary(text: str) -> str:
    if len(text) < 100:
        return "Too short to summarize. Please include at least 100 characters."
    if len(text) > MAX_TEXT_LENGTH:
        return f"That text is too long (max {MAX_TEXT_LENGTH} characters, got {len(text)}). Please shorten it down."

    if len(text.split()) > 1000:
        return summarize_in_chunks(text) or "I couldn't create a summary right now. Please try again."
    return summarize_full_text(text) or "I couldn't create a summary right now. Please try again."

# validate file type and size before further processing to avoid faulty API calls
def validate_upload(file_obj):
    ext = os.path.splitext(file_obj.name)[1].lower()
    if ext not in ALLOWED_EXTENSIONS and file_obj.content_type not in ALLOWED_MIME_TYPES:
        return "That file type isn't supported. Please upload a PDF or TXT file."
    if file_obj.size and file_obj.size > MAX_UPLOAD_SIZE:
        return f"That file is too large. The maximum size is {MAX_UPLOAD_SIZE // (1024 * 1024)} MB."
    return None

# Get text from the uploaded file and save it for multiple actions (avoids reuploading)
def get_document_text(document: UploadDocument) -> str:
    text = document.extracted_text
    if text:
        return text

    filename = document.file.name.lower()
    if filename.endswith(".pdf"):
        text = extract_text_from_pdf(document.file)
    elif filename.endswith(".txt"):
        document.file.open("rb")
        text = document.file.read().decode("utf-8")
        document.file.close()
    else:
        return ""

    document.extracted_text = text or ""
    document.save(update_fields=["extracted_text"])
    return document.extracted_text


# Handle uploads and reause of existing documentns
def handle_document_request(action: str, file_obj=None, document_id=None):
    action = action if action in ["summary", "flashcards", "both"] else "summary"

    document = None
    if file_obj:
        error = validate_upload(file_obj)
        if error:
            return None, error
        document = UploadDocument.objects.create(file=file_obj, original_name=file_obj.name)
    elif document_id:
        try:
            document = UploadDocument.objects.get(id=document_id)
        except UploadDocument.DoesNotExist:
            return None, "Could not find document."
    else:
        return None, "Please add a file to upload."

    text = get_document_text(document)
    if not text:
        return None, "Could not pull text from the file."

    summary = document.summary or None
    flashcards = document.flashcards or []
    update_fields = []

    if action in ["summary", "both"] and not summary:
        summary = make_summary(text)
        document.summary = summary
        update_fields.append("summary")

    if action in ["flashcards", "both"] and not flashcards:
        flashcards = generate_flashcards(text)
        document.flashcards = flashcards
        update_fields.append("flashcards")

    if update_fields:
        document.save(update_fields=update_fields)

    serializer = UploadedDocumentSerializer(document)
    return {
        "file": serializer.data,
        "extracted_text": text[:EXTRACT_PREVIEW_LENGTH],
        "summary": document.summary or summary,
        "flashcards": document.flashcards or flashcards,
        "document_name": document.original_name or document.file.name,
    }, None


# API endpoint for handling or reusing previous document
class UploadDocumentView(APIView):

    # Handle file upload and processing
    def post(self, request, format=None):
        action = request.data.get("action", "summary")  # summary | flashcards | both
        file_obj = request.FILES.get('file')
        document_id = request.data.get("document_id")

        data, error = handle_document_request(action, file_obj=file_obj, document_id=document_id)
        if error:
            return Response({"error": error}, status=status.HTTP_400_BAD_REQUEST)
        
        logger.info("Processed document %s with action %s", data["file"].get("id"), action)
        return Response(data, status=status.HTTP_201_CREATED)


# API endpoint for summarizing plain text (no file upload)
@api_view(["POST"])
def summarize_text(request):
    text = request.data.get("text", "").strip()
    if not text:
        return Response({"error": "Share some text to summarize."}, status=status.HTTP_400_BAD_REQUEST)
    
    summary = make_summary(text)
    if not summary:
        return Response({"error": "Could not create a summary, try again."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    return Response({"summary": summary})


# Fetch the upload page and save user document in session
def upload_page(request):
    document_id = request.session.get("document_id")
    summary = None
    extracted_text = None
    flashcards = []
    document_name = None

    if request.method == "GET" and document_id:
        try:
            doc = UploadDocument.objects.get(id=document_id)
            summary = doc.summary or None
            extracted_text = doc.extracted_text[:EXTRACT_PREVIEW_LENGTH] if doc.extracted_text else None
            flashcards = doc.flashcards or []
            document_name = doc.original_name or doc.file.name
        except UploadDocument.DoesNotExist:
            request.session.pop("document_id", None)
    
    if request.method == "POST":
        action = request.POST.get("action", "summary")
        file_obj = request.FILES.get("file")
        document_id = request.POST.get("document_id") or request.session.get("document_id")

        data, error = handle_document_request(action, file_obj=file_obj, document_id=document_id)

        if error:
            summary = error
            extracted_text = None
            flashcards = []
            document_id = None
            document_name = None
        else:
            summary = data.get("summary")
            extracted_text = data.get("extracted_text")
            flashcards = data.get("flashcards", [])
            file_data = data.get("file", {})
            document_id = file_data.get("id")
            document_name = data.get("document_name")
            request.session["document_id"] = document_id
    
    
    return render(
        request,
        "core/upload.html",
        {
            "summary": summary,
            "extracted_text": extracted_text,
            "flashcards": flashcards,
            "document_id": document_id,
            "document_name": document_name,
        },
    )

# Generate flashcards from extracted text
def generate_flashcards(text):
    """Turn the text into up to 8 quick flashcards."""
    if not text:
        return []

    # Simple test keyword extraction with basic stopword list
    stopwords = {
        "the", "and", "or", "of", "to", "a", "an", "in", "for", "on", "at", "by",
        "with", "is", "are", "was", "were", "be", "being", "been", "this", "that",
        "these", "those", "from", "as", "it", "its", "their", "they", "we", "you",
        "your", "i", "he", "she", "them", "his", "her", "our", "ours", "but",
        "if", "so", "can", "could", "should", "would", "may", "might", "will",
        "just", "about", "into", "over", "also", "which", "more", "presented",
        "group", "chapter", "section", "page", "figure", "table", "like", "than",
        "most", "many", "much", "very", "really", "such", "because"
    }

    words = re.findall(r"[A-Za-z][A-Za-z\-']+", text.lower())
    keywords = [w for w in words if w not in stopwords and len(w) > 4]
    keyword_counts = Counter(keywords)

    # Prefer keywords that appear at least twice
    top_keywords = [kw for kw, count in keyword_counts.most_common(20) if count >= 2]
    if not top_keywords:
        top_keywords = [kw for kw, _ in keyword_counts.most_common(12)]

    # Sentence segmentation on common punctuation
    sentences = re.split(r"(?<=[\.\?!])\s+", text)
    flashcards = []
    used_sentences = set()
    question_templates = [
        "According to the text, what is said about {kw}?",
        "Why is {kw} important here?",
        "How does the text describe {kw}?",
        "What issue or challenge is linked to {kw}?",
        "What outcome follows from {kw}?",
        "What role does {kw} play in this context?"
    ]

    for idx_kw, kw in enumerate(top_keywords):
        for s in sentences:
            s_clean = s.strip()
            if not s_clean or s_clean in used_sentences:
                continue
            # Sentence length guardrails
            word_len = len(s_clean.split())
            if word_len < 8 or word_len > 40:
                continue
            if re.search(rf"\b{re.escape(kw)}\b", s_clean, re.IGNORECASE):
                template = question_templates[idx_kw % len(question_templates)]
                question = template.format(kw=kw)
                flashcards.append({"question": question, "answer": s_clean})
                used_sentences.add(s_clean)
                break
        if len(flashcards) >= 8:
            break

    # Fallback: If not enough sentences found, create general questions
    if len(flashcards) < 8:
        for s in sentences:
            s_clean = s.strip()
            if not s_clean or s_clean in used_sentences:
                continue
            word_len = len(s_clean.split())
            if word_len < 8 or word_len > 40:
                continue
            flashcards.append({
                "question": f"What is the key idea of: '{s_clean[:60]}...'?",
                "answer": s_clean
            })
            used_sentences.add(s_clean)
            if len(flashcards) >= 8:
                break

    return flashcards