from django.shortcuts import render
import os
import requests
from dotenv import load_dotenv
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.decorators import api_view
from rest_framework import status
from .models import UploadDocument
from .serializers import UploadedDocumentSerializer
from .utils.extract import extract_text_from_pdf

# Load environment variables
load_dotenv()
HEADERS = {"Authorization": f"Bearer {os.getenv('HF_API_TOKEN')}"}

MAX_TEXT_LENGTH = 16000

# Helper function to summarize text using Hugging Face API
def _summarize_text(text: str, headers: dict):
    """Summarize text in a single pass - no chunking"""
    API_URL = "https://router.huggingface.co/hf-inference/models/facebook/bart-large-cnn"
   # Calculate adaptive summary length (roughly 20-30% of input)
    input_length = len(text.split())  # Word count
    min_length = max(30, int(input_length * 0.15))  # At least 30 words, ~15% of input
    max_length = max(min_length + 50, int(input_length * 0.30))  # ~30% of input
    
    # Cap at reasonable limits
    min_length = min(min_length, 100)
    max_length = min(max_length, 300)
    
    print(f"Input: {input_length} words | Summary range: {min_length}-{max_length} words")
    
    payload = {
        "inputs": text,
        "parameters": {
            "max_length": max_length,
            "min_length": min_length,
            "do_sample": False,  # Deterministic (most accurate)
            "early_stopping": True
        }
    }
    try:
        response = requests.post(API_URL, headers=headers, json=payload, timeout=60)
        if response.status_code == 200:
            data = response.json()
            return data[0].get("summary_text", "")
        else:
            print(f"Summarization failed: {response.status_code} - {response.text}")
            return None
    except Exception as e:
        print(f"Error calling HF API: {e}")
        return None


# API View for handling file uploads
class UploadDocumentView(APIView):

    # Handle file upload and processing
    def post(self, request, format=None):
        file_obj = request.FILES.get('file')
        if not file_obj:
            return Response({"error": "No file uploaded"}, status=status.HTTP_400_BAD_REQUEST)
        
        # Save file
        document = UploadDocument.objects.create(file=file_obj, original_name=file_obj.name)
        serializer = UploadedDocumentSerializer(document)

        # Extract text
        if file_obj.name.lower().endswith(".pdf"):
            text = extract_text_from_pdf(document.file)
        elif file_obj.name.lower().endswith(".txt"):
            text = document.file.read().decode("utf-8")
        else:
            return Response({"error": "Unsupported file type"}, status=status.HTTP_400_BAD_REQUEST)
        
        print(f"Extracted {len(text)} characters")
        
        # Check length
        if len(text) < 100:
            summary = "Text too short to summarize (minimum 100 characters)."
        elif len(text) > MAX_TEXT_LENGTH:
            summary = f"Text too long to summarize accurately (maximum {MAX_TEXT_LENGTH} characters, got {len(text)}). Please upload a shorter document."
        else:
            summary = _summarize_text(text, HEADERS)
            if not summary:
                summary = "Summarization failed. Please try again."
        flashcards = generate_flashcards(text)
        
        # Return response
        return Response({
            "file": serializer.data,
            "extracted_text": text[:3000],
            "summary": summary,
            "flashcards": flashcards
        }, status=status.HTTP_201_CREATED)


# Method for summarizing raw text input
@api_view(["POST"])
def summarize_text(request):
    text = request.data.get("text", "").strip()
    if not text:
        return Response({"error": "No text provided"}, status=status.HTTP_400_BAD_REQUEST)
    
    if len(text) < 100:
        return Response({"summary": "Text too short to summarize (minimum 100 characters)."}, status=status.HTTP_200_OK)
    
    if len(text) > MAX_TEXT_LENGTH:
        return Response({"summary": f"Text too long (maximum {MAX_TEXT_LENGTH} characters)."}, status=status.HTTP_200_OK)
    
    summary = _summarize_text(text, HEADERS)
    if not summary:
        return Response({"error": "Summarization failed"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    return Response({"summary": summary})


# Method for handling file upload via web interface
def upload_page(request):
    summary = None
    extracted_text = None
    flashcards = []

    if request.method == "POST" and request.FILES.get("file"):
        file_obj = request.FILES["file"]
        response = requests.post(
            "http://127.0.0.1:8000/api/upload/",
            files={"file": (file_obj.name, file_obj, file_obj.content_type)},
        )

        if response.status_code == 201:
            data = response.json()
            summary = data.get("summary", "No summary returned")
            extracted_text = data.get("extracted_text", "")
            flashcards = data.get("flashcards", [])
        else:
            summary = f"Error: {response.text}"
    
    return render(request, "core/upload.html", {"summary": summary, "extracted_text": extracted_text, "flashcards": flashcards})


# Method for generating flashcards from extracted text
def generate_flashcards(text):
    sentences = text.split(".")
    flashcards = []

    for s in sentences:
        s = s.strip()
        if len(s.split()) > 6:
            flashcards.append({
                "question": f"What is the key idea of: '{s[:50]}...'?",
                "answer": s
            })
            if len(flashcards) == 8:
                break
    return flashcards