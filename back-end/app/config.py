from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    chat_base_url: str = Field(default="https://opencode.ai/zen/go/v1", alias="CHAT_BASE_URL")
    chat_api_key: str = Field(default="", alias="CHAT_API_KEY")
    chat_model: str = Field(default="deepseek-v4-flash", alias="CHAT_MODEL")
    chat_temperature: float = Field(default=0, alias="CHAT_TEMPERATURE")

    embedding_provider: str = Field(default="fastembed", alias="EMBEDDING_PROVIDER")
    embedding_model: str = Field(default="BAAI/bge-small-en-v1.5", alias="EMBEDDING_MODEL")
    embedding_dimension: int = Field(default=384, alias="EMBEDDING_DIMENSION")

    qdrant_url: str = Field(default="http://localhost:6333", alias="QDRANT_URL")
    qdrant_collection: str = Field(default="code_research_chunks", alias="QDRANT_COLLECTION")

    max_key_files: int = Field(default=40, alias="MAX_KEY_FILES")
    max_file_chars: int = Field(default=12000, alias="MAX_FILE_CHARS")
    max_chunk_chars: int = Field(default=2500, alias="MAX_CHUNK_CHARS")
    chunk_overlap_chars: int = Field(default=250, alias="CHUNK_OVERLAP_CHARS")
    output_dir: str = Field(default="output", alias="OUTPUT_DIR")


@lru_cache
def get_settings() -> Settings:
    return Settings()
