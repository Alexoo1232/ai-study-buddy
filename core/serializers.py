from rest_framework import serializers
from .models import UploadDocument

class UploadedDocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = UploadDocument
        fields = ['id', 'file', 'original_name', 'uploaded_at', 'summary', 'flashcards', 'extracted_text']
        read_only_fields = ['id', 'uploaded_at', 'summary', 'flashcards', 'extracted_text']
