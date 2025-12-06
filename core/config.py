
# Configuration file for specifying boundaries and limits:

SUMMARY_SETTINGS = {
    "api_url": "https://router.huggingface.co/hf-inference/models/facebook/bart-large-cnn",
    "min_chars": 100,
    "max_chars": 64000,
    "chunk_threshold_words": 1000,
    "chunk_size_words": 400,
    "min_ratio": 0.2,
    "max_ratio": 0.5,
    "min_length_floor": 30,
    "max_length_offset": 50,
    "min_length_cap": 200,
    "max_length_cap": 600,
    "retry_truncate_words": 800,
    "request_timeout": 60,
}

UPLOAD_SETTINGS = {
    "max_size_bytes": 10 * 1024 * 1024,     # 10 MB
    "allowed_extensions": (".pdf", ".txt"),
    "allowed_mime_types": ("application/pdf", "text/plain"),
    "preview_chars": 12000,
}

FLASHCARD_SETTINGS = {
    "max_cards": 8,
    "keyword_min_len": 5,
    "keyword_min_count": 2,
    "keyword_candidates": 20,
    "fallback_candidates": 12,
    "sentence_min_words": 8,
    "sentence_max_words": 40,
}

FLASHCARD_STOPWORDS = frozenset({
    "the","and","or","of","to","a","an","in","for","on","at","by",
    "with","is","are","was","were","be","being","been","this","that",
    "these","those","from","as","it","its","their","they","we","you",
    "your","i","he","she","them","his","her","our","ours","but","if",
    "so","can","could","should","would","may","might","will","just",
    "about","into","over","also","which","more","presented","group",
    "chapter","section","page","figure","table","like","than","most",
    "many","much","very","really","such","because",
})

FLASHCARD_QUESTION_TEMPLATES = (
    "What does the text say about {kw}?",
    "Why is {kw} important?",
    "How is {kw} described?",
    "What issue is connected to {kw}?",
    "What follows from {kw}?",
    "What role does {kw} play?",
)
