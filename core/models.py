from django.db import models

# Condensed model for storing uploaded documents and their processed data.

class UploadDocument(models.Model):
    file = models.FileField(upload_to='uploads/')
    original_name = models.CharField(max_length=255, blank=True, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    extracted_text = models.TextField(blank=True, default="")
    summary = models.TextField(blank=True, default="")
    flashcards = models.JSONField(blank=True, default=list)

    def __str__(self):
        return self.original_name or self.file.name
    