from django.test import TestCase, Client
from django.core.files.uploadedfile import SimpleUploadedFile
from unittest.mock import patch

from .views import MAX_TEXT_LENGTH, generate_flashcards


class UploadDocumentTests(TestCase):
    def setUp(self):
        self.client = Client()

    def test_flashcard_generation_limits(self):
        text = " ".join([f"Sentence {i} has more than six words." for i in range(15)])
        cards = generate_flashcards(text)
        self.assertLessEqual(len(cards), 8)
        for card in cards:
            self.assertIn("question", card)
            self.assertIn("answer", card)

    def test_summarize_text_endpoint_length_guards(self):
        resp_short = self.client.post("/api/summarize/", {"text": "too short"})
        self.assertEqual(resp_short.status_code, 200)
        self.assertIn("too short", resp_short.json().get("summary", ""))

        long_text = "word " * (MAX_TEXT_LENGTH + 10)
        resp_long = self.client.post("/api/summarize/", {"text": long_text})
        self.assertEqual(resp_long.status_code, 200)
        self.assertIn("too long", resp_long.json().get("summary", "").lower())

    @patch("core.views.summarize_full_text", return_value="stub summary")
    def test_upload_txt_generates_summary(self, mock_sum):
        content = b"This is a simple text document that should generate a summary because it has enough words to pass the minimum threshold."
        upload = SimpleUploadedFile("test.txt", content, content_type="text/plain")
        resp = self.client.post("/api/upload/", {"action": "summary", "file": upload})
        self.assertEqual(resp.status_code, 201)
        data = resp.json()
        self.assertEqual(data.get("summary"), "stub summary")
        self.assertTrue(data.get("file", {}).get("id"))

    @patch("core.views.summarize_full_text", return_value="cached summary")
    def test_reuse_document_for_flashcards_and_summary(self, mock_sum):
        content = b"This text is long enough to create both summary and flashcards. It contains multiple sentences so flashcards can be generated."
        upload = SimpleUploadedFile("test2.txt", content, content_type="text/plain")
        first = self.client.post("/api/upload/", {"action": "summary", "file": upload})
        self.assertEqual(first.status_code, 201)
        doc_id = first.json()["file"]["id"]
        second = self.client.post("/api/upload/", {"action": "flashcards", "document_id": doc_id})
        self.assertEqual(second.status_code, 201)
        data = second.json()
        self.assertEqual(data.get("summary"), "cached summary")
        self.assertTrue(data.get("flashcards"))
