import logging

from django.shortcuts import render
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework.views import APIView

from .config import UPLOAD_SETTINGS
from .models import UploadDocument
from .services import ServiceError, process_document, summarize_text as summarize_content

logger = logging.getLogger(__name__)


class UploadDocumentView(APIView):
    # Endpoint to upload document and get summary/flashcards.
    def post(self, request, format=None):
        action = request.data.get("action", "summary")
        file_obj = request.FILES.get("file")
        document_id = request.data.get("document_id")

        try:
            data = process_document(action, file_obj=file_obj, document_id=document_id)
        except ServiceError as exc:
            return Response({"error": str(exc)}, status=exc.status_code)

        logger.info("Processed doc %s via %s", data["file"].get("id"), action)
        return Response(data, status=status.HTTP_201_CREATED)


@api_view(["POST"])
def summarize_text(request):
    """Quick endpoint to summarize raw text."""
    text = request.data.get("text", "").strip()
    if not text:
        return Response({"error": "Provide text to summarize."}, status=status.HTTP_400_BAD_REQUEST)

    try:
        summary = summarize_content(text)
    except ServiceError as exc:
        return Response({"error": str(exc)}, status=exc.status_code)

    return Response({"summary": summary})


def upload_page(request):
    """Upload page plus summary/flashcard results."""
    document_id = request.session.get("document_id")
    doc = _get_document(document_id)

    summary = None
    extracted_text = None
    flashcards = []
    document_name = None

    if request.method == "GET" and doc:
        summary, extracted_text, flashcards, document_name = _document_payload(doc)
    elif request.method == "GET":
        request.session.pop("document_id", None)

    if request.method == "POST":
        action = request.POST.get("action", "summary")
        file_obj = request.FILES.get("file")
        document_id = request.POST.get("document_id") or document_id

        try:
            data = process_document(action, file_obj=file_obj, document_id=document_id)
        except ServiceError as exc:
            summary = str(exc)
            extracted_text = None
            flashcards = []
            document_id = None
            document_name = None
        else:
            summary = data.get("summary")
            extracted_text = data.get("extracted_text")
            flashcards = data.get("flashcards", [])
            document_id = data.get("file", {}).get("id")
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


def _get_document(document_id):
    if not document_id:
        return None
    try:
        return UploadDocument.objects.get(id=document_id)
    except UploadDocument.DoesNotExist:
        return None


def _document_payload(doc: UploadDocument):
    summary = doc.summary or None
    text_preview = doc.extracted_text[: UPLOAD_SETTINGS["preview_chars"]] if doc.extracted_text else None
    flashcards = doc.flashcards or []
    name = doc.original_name or doc.file.name
    return summary, text_preview, flashcards, name
