"""Text embeddings from Gemini: gemini-embedding-001, cut to 768 dimensions (D5).

Passages are embedded as RETRIEVAL_DOCUMENT; questions will be embedded as RETRIEVAL_QUERY with
the same model, so the two land in the same vector space.
"""

from google import genai
from google.genai import types

from parakh.db import EMBEDDING_DIM

MODEL = "gemini-embedding-001"
# Texts per request. About 16k tokens at ~1,300 characters a chunk, so one request fits in the
# free tier's per-minute token budget.
BATCH = 50


def client(api_key: str) -> genai.Client:
    # The SDK retries 429 (rate limit) and 5xx with exponential backoff; wait long enough for a
    # per-minute quota to refill before giving up.
    retry = types.HttpRetryOptions(attempts=8, initial_delay=5, max_delay=90)
    return genai.Client(api_key=api_key, http_options=types.HttpOptions(retry_options=retry))


def embed_documents(gemini: genai.Client, texts: list[str]) -> list[list[float]]:
    response = gemini.models.embed_content(
        model=MODEL,
        contents=texts,
        config=types.EmbedContentConfig(
            task_type="RETRIEVAL_DOCUMENT", output_dimensionality=EMBEDDING_DIM
        ),
    )
    return [e.values for e in response.embeddings]
