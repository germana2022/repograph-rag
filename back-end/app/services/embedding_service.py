from fastembed import TextEmbedding
from app.config import get_settings


class EmbeddingService:
    """Local embedding service using FastEmbed. No API key is required."""

    def __init__(self) -> None:
        settings = get_settings()
        if settings.embedding_provider.lower() != "fastembed":
            raise ValueError("This version supports only EMBEDDING_PROVIDER=fastembed")
        self.model = TextEmbedding(model_name=settings.embedding_model)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [vector.tolist() for vector in self.model.embed(texts)]

    def embed_query(self, text: str) -> list[float]:
        return next(self.model.embed([text])).tolist()
