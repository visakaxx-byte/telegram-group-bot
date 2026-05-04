"""
Factory functions for creating RAG components with configuration.
"""
from typing import Optional
from config.settings import settings
from config.loader import load_config
from .chroma_client import ChromaClient
from .engine import RAGEngine


def create_rag_engine(
    api_key: Optional[str] = None,
    model: Optional[str] = None,
    base_url: Optional[str] = None,
    persist_directory: Optional[str] = None,
    embedding_api_key: Optional[str] = None,
    embedding_base_url: Optional[str] = None,
    embedding_model: Optional[str] = None,
    force_keyword_mode: bool = False
) -> RAGEngine:
    """
    Create RAG engine with configuration from settings and config files.

    Args:
        api_key: Override API key (defaults to settings/config)
        model: Override model name (defaults to config)
        base_url: Override base URL (defaults to settings)
        persist_directory: Override ChromaDB directory (defaults to settings)
        embedding_api_key: Override embedding API key
        embedding_base_url: Override embedding base URL
        embedding_model: Override embedding model
        force_keyword_mode: Force keyword-based search instead of embeddings

    Returns:
        Configured RAGEngine instance
    """
    # Load LLM configuration
    config = load_config()
    llm_config = config.get("llm", {})
    embedding_config = config.get("embedding", {})
    fallback_config = llm_config.get("fallback", {})

    # Determine API key
    final_api_key = api_key or llm_config.get("api_key") or settings.OPENAI_API_KEY
    if not final_api_key:
        raise ValueError("API key is required. Set OPENAI_API_KEY in .env or config/llm.yaml")

    # Determine base URL first
    final_base_url = base_url or llm_config.get("base_url") or settings.OPENAI_BASE_URL

    # Determine model - prioritize settings.OPENAI_MODEL for environment-based config
    final_model = model or settings.OPENAI_MODEL or llm_config.get("model") or "Doubao-Seed-2.0-pro"

    # Determine ChromaDB directory
    final_persist_dir = persist_directory or settings.CHROMA_PERSIST_DIR

    # Determine embeddings configuration
    final_embedding_api_key = (
        embedding_api_key
        or settings.EMBEDDING_API_KEY
        or embedding_config.get("api_key")
        or final_api_key
    )
    final_embedding_base_url = (
        embedding_base_url
        or settings.EMBEDDING_BASE_URL
        or embedding_config.get("base_url")
    )
    final_embedding_model = (
        embedding_model
        or settings.EMBEDDING_MODEL
        or embedding_config.get("model")
    )

    # Create ChromaDB client
    chroma_client = ChromaClient(
        persist_directory=final_persist_dir,
        openai_api_key=final_embedding_api_key,
        embedding_base_url=final_embedding_base_url,
        embedding_model=final_embedding_model,
        force_keyword_mode=force_keyword_mode
    )

    # Prepare fallback configuration if available
    final_fallback_config = None
    if fallback_config and fallback_config.get("api_key"):
        final_fallback_config = {
            "provider": fallback_config.get("provider"),
            "api_key": fallback_config.get("api_key"),
            "base_url": fallback_config.get("base_url"),
            "model": fallback_config.get("model"),
            "temperature": fallback_config.get("temperature", 0.7),
            "max_tokens": fallback_config.get("max_tokens", 500)
        }

    # Create RAG engine
    rag_engine = RAGEngine(
        chroma_client=chroma_client,
        openai_api_key=final_api_key,
        model=final_model,
        temperature=llm_config.get("temperature", 0.7),
        base_url=final_base_url,
        fallback_config=final_fallback_config
    )

    return rag_engine
