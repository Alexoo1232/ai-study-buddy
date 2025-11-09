from django.shortcuts import render

# Create your views here.
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import UploadDocument
from .serializers import UploadedDocumentSerializer
from .utils.extract import extract_text_from_pdf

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
        
        # Return response
        return Response({
            "file": serializer.data,
            "extracted_text": text[:3000] # Limit size temporary
        }, status=status.HTTP_201_CREATED)