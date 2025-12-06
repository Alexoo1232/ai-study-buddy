import tempfile
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from .models import UploadDocument
from .services import ServiceError, generate_flashcards, process_document, summarize_text


class ServiceTests(TestCase):
    def _text_file(self, content=b"A" * 200, name="test.txt"):
        return SimpleUploadedFile(name, content, content_type="text/plain")

    def test_summarize_text_rejects_short_input(self):
        with self.assertRaises(ServiceError):
            summarize_text("too short")

    @override_settings(MEDIA_ROOT=tempfile.gettempdir())
    @mock.patch("core.services.generate_flashcards", return_value=[{"q": "a", "answer": "b"}])
    @mock.patch("core.services.summarize_text", return_value="stub summary")
    def test_process_document_stores_summary_and_flashcards(self, mock_summary, mock_cards):
        result = process_document("both", file_obj=self._text_file())

        doc_id = result["file"]["id"]
        saved = UploadDocument.objects.get(id=doc_id)
        self.assertEqual(saved.summary, "stub summary")
        self.assertEqual(saved.flashcards, [{"q": "a", "answer": "b"}])
        self.assertIn("extracted_text", result)
        mock_summary.assert_called_once()
        mock_cards.assert_called_once()

    def test_generate_flashcards_returns_entries(self):
        text = (
            "Python is a popular programming language. "
            "It emphasizes readability and clear syntax. "
            "Developers use Python for web development and data science."
        )
        cards = generate_flashcards(text)
        self.assertTrue(cards)
        self.assertIn("question", cards[0])
        self.assertIn("answer", cards[0])
