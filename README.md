# AI Study Buddy

AI Study Buddy is a lightweight Django and Django REST Framework app for uploading PDF/TXT study material, extracting text, generating summaries with Hugging Face, and creating flashcards locally.

## Features

- Upload a PDF or TXT document and reuse it during the session.
- Extract text from uploaded study material.
- Summarize longer text using the Hugging Face `facebook/bart-large-cnn` model.
- Generate simple flashcards from key terms and sentences.
- Use either the Bootstrap web UI or JSON API endpoints.

## Requirements

- Python 3.11+
- Poetry for dependency management
- A Hugging Face API token with access to `facebook/bart-large-cnn`

## Setup

Clone the repository, then install the Python dependencies:

```bash
poetry install
```

Create your local environment file:

```bash
cp .env.example .env
```

Open `.env` and fill in your real local values:

```env
DJANGO_SECRET_KEY=your-generated-django-secret-key
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
HF_API_TOKEN=your-hugging-face-token
```

Never commit your real `.env` file. It should stay local only.

To generate a new Django secret key, run:

```bash
poetry run python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Run database migrations:

```bash
poetry run python manage.py migrate
```

## How to Run

Start the development server:

```bash
poetry run python manage.py runserver
```

Open the web UI:

```text
http://localhost:8000/
```

## API Endpoints

- `POST /summarize/` with `text`
- `POST /upload/` with `file` and `action` set to `summary`, `flashcards`, or `both`

## Project Structure

- `backend/` — Django project configuration, URLs, ASGI, and WSGI.
- `core/` — main app with models, serializers, views, services, utilities, and templates.
  - `services.py` — document processing, summarization, and flashcard generation.
  - `utils/extract.py` — PDF/TXT text extraction helpers.
  - `templates/core/upload.html` — minimal upload UI.
- `static/` — shared static assets, including `favicon.ico`.

## Tests

```bash
poetry run python manage.py test core
```

## Notes

- Uploaded files are stored under `media/uploads/` by default.
- The summarization feature requires network access and a valid Hugging Face token.
- This project is configured for local development. For production, use `DEBUG=False`, set a proper `ALLOWED_HOSTS` value, and configure a production-ready database and static/media file handling.
