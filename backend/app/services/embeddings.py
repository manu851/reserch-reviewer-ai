import logging
from functools import lru_cache

from app.core.config import get_settings

logger = logging.getLogger(__name__)
EMBEDDING_DIMENSIONS = 384


@lru_cache(maxsize=1)
def _load_model():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(get_settings().embedding_model_name, device="cpu")


def embed_texts(texts: list[str]) -> list[list[float]] | None:
    if not texts or not get_settings().use_sentence_transformers:
        return None
    try:
        model = _load_model()
        vectors = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return [[float(value) for value in vector] for vector in vectors]
    except Exception as exc:
        logger.warning("Sentence Transformer embeddings are unavailable: %s", type(exc).__name__)
        return None
