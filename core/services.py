import logging
import os
import re
from collections import Counter
from typing import Iterable, List

import requests
from dotenv import load_dotenv
from rest_framework import status

from .config import (
    FLASHCARD_QUESTION_TEMPLATES,
    FLASHCARD_SETTINGS,
    FLASHCARD_STOPWORDS,
    SUMMARY_SETTINGS,
    UPLOAD_SETTINGS,
)
from .models import UploadDocument
from .serializers import UploadedDocumentSerializer
from .utils.extract import extract_text_from_pdf

load_dotenv()
HF_API_HEADERS = {"Authorization": f"Bearer {os.getenv('HF_API_TOKEN')}"}

logger = logging.getLogger(__name__)


class ServiceError(Exception):
    def __init__(self, message: str, status_code: int = status.HTTP_400_BAD_REQUEST):
        super().__init__(message)
        self.status_code = status_code


def process_document(action: str, file_obj=None, document_id=None):
    """
    Main entry point for handling uploaded documents.
    Fetches or extracts text, then summarizes and/or generates flashcards.
    Returns a dictionary with results.
    Args:
        action: "summary", "flashcards", or "both".
        file_obj: Uploaded file object (Django FileField).
        document_id: ID of an existing UploadDocument.
    Returns:
        dict with keys: file, extracted_text, summary, flashcards, document_name.
    """
    action = action if action in {"summary", "flashcards", "both"} else "summary"
    document = _resolve_document(file_obj, document_id)
    text = _get_document_text(document)

    summary = document.summary
    flashcards = document.flashcards or []
    updated_fields = []

    wants_summary = action in {"summary", "both"}
    wants_flashcards = action in {"flashcards", "both"}

    if wants_summary and not summary:
        summary = document.summary = summarize_text(text)
        updated_fields.append("summary")

    if wants_flashcards and not flashcards:
        flashcards = document.flashcards = generate_flashcards(text)
        updated_fields.append("flashcards")

    if updated_fields:
        document.save(update_fields=updated_fields)

    serializer = UploadedDocumentSerializer(document)
    return {
        "file": serializer.data,
        "extracted_text": text[: UPLOAD_SETTINGS["preview_chars"]],
        "summary": document.summary or summary,
        "flashcards": document.flashcards or flashcards,
        "document_name": document.original_name or document.file.name,
    }


def summarize_text(text: str) -> str:
    """
    Starts the summarizer with initial size checks.
    If input text is longer, falls back to chunking since Hugging Face tends to struggle with big payloads.
    Args:
        text: The full text to summarize.
    Returns:
        The summarized text.
    Raises:
        ServiceError: If text is too short, too long, or summarization fails.
    """
    if len(text) < SUMMARY_SETTINGS["min_chars"]:
        raise ServiceError(f"Text too short (min {SUMMARY_SETTINGS['min_chars']} characters).")
    if len(text) > SUMMARY_SETTINGS["max_chars"]:
        raise ServiceError(f"Text exceeds limit of {SUMMARY_SETTINGS['max_chars']} characters.")

    summary = _summarize_in_chunks(text) if len(text.split()) > SUMMARY_SETTINGS["chunk_threshold_words"] else _summarize_full_text(text)

    if not summary:
        raise ServiceError("Summary unavailable right now.", status.HTTP_503_SERVICE_UNAVAILABLE)
    return summary


def generate_flashcards(text: str):
    """
    Uses simple keyword and sentence matching to create flashcards.
    Currently does not use an external API, but there is future possibility.
    Args:
        text: The full text to generate flashcards from.
    Returns:
        A list of flashcards, each as a dict with 'question' and 'answer'
    """
    if not text:
        return []

    keywords = _keywords(text)
    sentences = _sentences(text)
    flashcards: List[dict] = []
    used_sentences = set()

    for kw_i, kw in enumerate(keywords):
        for cleaned in _candidate_sentences(sentences, used_sentences):
            if re.search(rf"\b{re.escape(kw)}\b", cleaned, re.IGNORECASE):
                template = FLASHCARD_QUESTION_TEMPLATES[kw_i % len(FLASHCARD_QUESTION_TEMPLATES)]
                flashcards.append({"question": template.format(kw=kw), "answer": cleaned})
                used_sentences.add(cleaned)
                break
        if len(flashcards) >= FLASHCARD_SETTINGS["max_cards"]:
            break

    if len(flashcards) < FLASHCARD_SETTINGS["max_cards"]:
        for cleaned in _candidate_sentences(sentences, used_sentences):
            flashcards.append({"question": f"Key idea: {cleaned[:60]}...", "answer": cleaned})
            used_sentences.add(cleaned)
            if len(flashcards) >= FLASHCARD_SETTINGS["max_cards"]:
                break

    return flashcards

def _resolve_document(file_obj, document_id):
    if file_obj:
        _validate_upload(file_obj)
        return UploadDocument.objects.create(file=file_obj, original_name=file_obj.name)
    if not document_id:
        raise ServiceError("Add a file to upload.")
    try:
        return UploadDocument.objects.get(id=document_id)
    except UploadDocument.DoesNotExist:
        raise ServiceError("Document not found.")


def _validate_upload(file_obj):
    ext = os.path.splitext(file_obj.name)[1].lower()
    allowed_ext = ext in UPLOAD_SETTINGS["allowed_extensions"]
    allowed_mime = file_obj.content_type in UPLOAD_SETTINGS["allowed_mime_types"]
    if not (allowed_ext or allowed_mime):
        raise ServiceError("Unsupported file type. Use PDF or TXT.")
    if file_obj.size and file_obj.size > UPLOAD_SETTINGS["max_size_bytes"]:
        max_mb = UPLOAD_SETTINGS["max_size_bytes"] // (1024 * 1024)
        raise ServiceError(f"File too large (max {max_mb} MB).")


def _get_document_text(document: UploadDocument) -> str:
    if document.extracted_text:
        return document.extracted_text

    filename = document.file.name.lower()
    if filename.endswith(".pdf"):
        text = extract_text_from_pdf(document.file)
    elif filename.endswith(".txt"):
        with document.file.open("rb") as raw:
            text = raw.read().decode("utf-8")
    else:
        raise ServiceError("Unsupported file type.")

    document.extracted_text = text or ""
    document.save(update_fields=["extracted_text"])
    return document.extracted_text


def _summarize_full_text(text: str):
    """
    Responsible for calling Hugging Face summarization endpoint for a single block of text.
    The length parameters are flexibly set based on input size.
    Args:
        text: The full text to summarize.
    Returns:
        The summarized text, or None if summarization failed.
    """
    word_count = len(text.split())
    min_length, max_length = _length_bounds(word_count)

    payload = {
        "inputs": text,
        "parameters": {
            "max_length": max_length,
            "min_length": min_length,
            "do_sample": False,
            "early_stopping": True,
        },
    }

    try:
        return _post_summary(payload, word_count)
    except requests.HTTPError as exc:
        if exc.response is not None and exc.response.status_code == 400 and word_count > SUMMARY_SETTINGS["retry_truncate_words"]:
            truncated_words = text.split()[: SUMMARY_SETTINGS["retry_truncate_words"]]
            truncated = " ".join(truncated_words)
            logger.info("Retrying summary with a trimmed chunk (%s words)", len(truncated_words))
            payload["inputs"] = truncated
            return _post_summary(payload, len(truncated_words))
        logger.warning("Summarization failed: %s", exc)
    except requests.RequestException as exc:
        logger.exception("Summary API call failed: %s", exc)
    return None


def _length_bounds(word_count: int):
    base_min = max(SUMMARY_SETTINGS["min_length_floor"], int(word_count * SUMMARY_SETTINGS["min_ratio"]))
    base_max = max(base_min + SUMMARY_SETTINGS["max_length_offset"], int(word_count * SUMMARY_SETTINGS["max_ratio"]))
    min_length = min(base_min, SUMMARY_SETTINGS["min_length_cap"])
    max_length = min(base_max, SUMMARY_SETTINGS["max_length_cap"])
    return min_length, max_length


def _post_summary(payload, word_count: int):
    logger.info(
        "Sending summary request for ~%s words (aiming for %s-%s chars)",
        word_count,
        payload["parameters"]["min_length"],
        payload["parameters"]["max_length"],
    )
    response = requests.post(
        SUMMARY_SETTINGS["api_url"],
        headers=HF_API_HEADERS,
        json=payload,
        timeout=SUMMARY_SETTINGS["request_timeout"],
    )
    response.raise_for_status()
    data = response.json()
    if not data or not isinstance(data, list):
        logger.warning("Unexpected summarization payload back: %s", data)
        return None
    summary = data[0].get("summary_text")
    if not summary:
        logger.warning("Summarization missing summary_text: %s", data)
    return summary


def _summarize_in_chunks(text: str):
    """
    Helper function for breaking down larger texts into smaller parts for summarization.
    Each chunk is summarized individually, then combined.
    Args:
        text: The full text to summarize.
    Returns:
        The combined summarized text, or None if all chunks failed.
    """
    words = text.split()
    partials = []
    chunk_size = SUMMARY_SETTINGS["chunk_size_words"]
    total_chunks = (len(words) + chunk_size - 1) // chunk_size
    for idx, start in enumerate(range(0, len(words), chunk_size)):
        chunk = " ".join(words[start : start + chunk_size])
        summary = _summarize_full_text(chunk)
        if summary:
            partials.append(summary)
        # keeping track in case we need to retry specific parts later
        logger.info("Chunk %s/%s done (~%s words)", idx + 1, total_chunks, len(chunk.split()))

    if not partials:
        return None
    return " ".join(partials)


def _keywords(text: str) -> List[str]:
    words = re.findall(r"[A-Za-z][A-Za-z\-']+", text.lower())
    keywords = [
        word
        for word in words
        if word not in FLASHCARD_STOPWORDS and len(word) >= FLASHCARD_SETTINGS["keyword_min_len"]
    ]
    keyword_counts = Counter(keywords)
    primary = [
        kw
        for kw, count in keyword_counts.most_common(FLASHCARD_SETTINGS["keyword_candidates"])
        if count >= FLASHCARD_SETTINGS["keyword_min_count"]
    ]
    fallback = [kw for kw, _ in keyword_counts.most_common(FLASHCARD_SETTINGS["fallback_candidates"])]
    return primary or fallback


def _sentences(text: str) -> List[str]:
    return re.split(r"(?<=[\.\?!])\s+", text)


def _candidate_sentences(sentences: Iterable[str], used: set) -> Iterable[str]:
    for sentence in sentences:
        cleaned = sentence.strip()
        if not cleaned or cleaned in used:
            continue
        word_len = len(cleaned.split())
        if FLASHCARD_SETTINGS["sentence_min_words"] <= word_len <= FLASHCARD_SETTINGS["sentence_max_words"]:
            yield cleaned
