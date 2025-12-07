# AI Study Buddy

A light weight Django & Django REST Framework app that enables uploading PDF/TXT files, extracts the text, uses a Hugging Face AI model for summarization, and locally generates flashcards. Comes together with a simple UI and JSON APIs.

## Features
- Upload a document once, reuse it across requests (session-based).
- Summarize long text (auto-chunks when it's big).
- Generate flashcards from key terms and sentences.
- Provide a simple Bootstrap UI for manual testing alongside JSON endpoints for integrations.

## Requirements
- Python 3.11+
- Poetry or `pip` for dependency management
- Hugging Face API token with access to `facebook/bart-large-cnn`

## Setup
```bash
cp .env.example .env   # add your Hugging Face token
poetry install         # or: pip install -r requirements.txt
python manage.py migrate
```

### Environment
Set the following in `.env` (copied from `.env.example`):
```
HF_API_TOKEN=your_hf_token_here
DEBUG=True
```

## How to Run
```bash
python manage.py runserver
```
- Web UI: http://localhost:8000/
- API endpoints (JSON):
  - `POST /summarize/` with `text`
  - `POST /upload/` with `file` and `action` (`summary` | `flashcards` | `both`)

## Project structure
- `backend/` — Django project configuration (settings, URLs, ASGI/WSGI).
- `core/` — main app with models, serializers, views, services, and templates.
  - `services.py` — orchestrates document processing, summarization, and flashcard generation.
  - `utils/extract.py` — handles PDF/TXT text extraction.
  - `templates/core/upload.html` — minimal UI for uploads and quick checks.
- `static/` — shared static assets (including `favicon.ico`).

## Tests
```bash
python manage.py test core
```

## Extra notes
- Uploads are stored under `media/uploads/` by default; adjust `MEDIA_ROOT`/`STATICFILES_DIRS` in `backend/settings.py` to customize.
- The summarization pipeline relies on the configured Hugging Face model; ensure your token has access and that network access is available when running summaries.
