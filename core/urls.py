from django.urls import path
from .views import UploadDocumentView, summarize_text, upload_page

# Url patterns for the core app
urlpatterns = [
    path("", upload_page, name="upload-page"),
    path('upload/', UploadDocumentView.as_view(), name='upload-document'),
    path("summarize/", summarize_text, name="summarize"),
]