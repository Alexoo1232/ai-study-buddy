# AI Study Buddy

A light weight Django & Django REST Framework app that enables uploading PDF/TXT files, extracts the text, uses a Hugging Face AI model for summarization, and locally generates flashcards. Comes together with a simple UI and JSON APIs.

## What it does
- Upload a document once, reuse it across requests (session-based).
- Summarize long text (auto-chunks when it’s big).
- Generate flashcards from key terms and sentences.
- Serve a small Bootstrap page for quick manual testing.

## Requirements
- Python 3.11+
- Poetry or pip for dependencies
- Hugging Face token with access to `facebook/bart-large-cnn`

## Setup
```bash
cp .env.example .env   # ensure HF_API_TOKEN is set
poetry install         # or: pip install -r requirements.txt
python manage.py migrate
```

Environment:
```
HF_API_TOKEN=your_hf_token_here
DEBUG=True
```
- Copy `.env.example` to `.env` and fill in your own Hugging Face token. Don’t share or commit real keys.

## Run
```bash
python manage.py runserver
```
- Web UI: http://localhost:8000/
- API endpoints (JSON):
  - `POST /summarize/` with `text`
  - `POST /upload/` with `file` and `action` (summary|flashcards|both)

## Project structure
- `backend/` – Django project settings/urls/asgi/wsgi.
- `core/` – app with models, services, views, serializers, templates.
  - `services.py` – document processing, summarization, flashcards.
  - `utils/extract.py` – PDF/TXT extraction.
  - `templates/core/upload.html` – simple upload UI.

## Tests
```bash
python manage.py test core
```

## Notes
- Static `favicon.ico` lives in `static/`.
- Uploads are stored under `media/uploads/` by default. Adjust `MEDIA_ROOT`/`STATICFILES_DIRS` in `backend/settings.py` if needed.
