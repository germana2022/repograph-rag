from langchain_openai import ChatOpenAI
from app.config import get_settings


def build_chat_model() -> ChatOpenAI:
    settings = get_settings()
    if not settings.chat_api_key:
        raise ValueError("CHAT_API_KEY is required for schema generation and answers.")
    return ChatOpenAI(
        model=settings.chat_model,
        api_key=settings.chat_api_key,
        base_url=settings.chat_base_url,
        temperature=settings.chat_temperature,
    )
