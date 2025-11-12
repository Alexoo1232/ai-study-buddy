from django.shortcuts import render
import os, requests
from dotenv import load_dotenv

# Create your views here.
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.decorators import api_view
from rest_framework import status
from .models import UploadDocument
from .serializers import UploadedDocumentSerializer
from .utils.extract import extract_text_from_pdf

load_dotenv()
HEADERS = {"Authorization": f"Bearer {os.getenv('HF_API_TOKEN')}"}

class UploadDocumentView(APIView):
    def post(self, request, format=None):
        file_obj = request.FILES.get('file')
        if not file_obj:
            return Response({"error": "No file uploaded"}, status=status.HTTP_400_BAD_REQUEST)
        

        # Save uploaded file
        document = UploadDocument.objects.create(file=file_obj, original_name=file_obj.name)
        serializer = UploadedDocumentSerializer(document)

        # Extract text

        text = ""
        if file_obj.name.lower().endswith(".pdf"):
            text = extract_text_from_pdf(document.file)
        elif file_obj.name.lower().endswith(".txt"):
            text = document.file.read().decode("utf-8")
        else:
            return Response({"error": "Unsuported file type"}, status=status.HTTP_400_BAD_REQUEST)
        
        clean_text = " ".join(text.split())

        if len(clean_text.strip()) >= 100:
            API_URL = "https://router.huggingface.co/hf-inference/models/facebook/bart-large-cnn"
            payload = {"inputs": clean_text[:4000]} # limit text size temporary
            response = requests.post(API_URL, headers=HEADERS, json=payload)

            print("HF status:", response.status_code)
            print("HF response:", response.text)
            if response.status_code != 200:
                return Response({"error": "AI summarization failed"}, status=response.status_code)
                
            data = response.json()
            summary = data[0].get("summary_text", "No summary returned")
        else:
            summary = "Extracted text too short to summarize."
        # Return response
        return Response({
            "file": serializer.data,
            "extracted_text": text[:3000], # Limit size temporary
            "summary": summary
        }, status=status.HTTP_201_CREATED)
    

@api_view(["POST"])
def summarize_text(request):
    text = request.data.get("text", "").strip()
    if not text:
        return Response({"error": "No text provided"}, status=status.HTTP_400_BAD_REQUEST)

    if len(text) < 20:
        return Response({"Summary": "Text too short to summarize"}, status=status.HTTP_200_OK)
    if len(text) > 8000:
        text = text[:8000]  # Truncate to max length

    # Call Hugging Face summarization model
    API_URL = "https://router.huggingface.co/hf-inference/models/facebook/bart-large-cnn"
    payload = {"inputs": text[:4000]} # limit text size temporary
    response = requests.post(API_URL, headers=HEADERS, json=payload)

    print("HF status:", response.status_code)
    print("HF response:", response.text)
    if response.status_code != 200:
        return Response({"error": "AI summarization failed"}, status=response.status_code)
        
        
    try:
        data = response.json()
        summary = data[0].get("summary_text", "No summary returned")
    except Exception as e:
        return Response({"error": "Invalid response format"}, status=500)

    return Response({"summary": summary})

def upload_page(request):
    summary = None
    extracted_text = None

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
        else:
            summary = "Error: Could not summarize file."
    return render(request, "core/upload.html", {"summary": summary, "extracted_text": extracted_text})