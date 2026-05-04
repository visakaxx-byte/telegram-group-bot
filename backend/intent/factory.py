"""
Factory function for creating IntentAnalyzer with configuration.
"""
from typing import Optional
from config.settings import settings
from config.loader import load_config
from .analyzer import IntentAnalyzer


def create_intent_analyzer(
    api_key: Optional[str] = None,
    model: Optional[str] = None,
    base_url: Optional[str] = None
) -> IntentAnalyzer:
    """
    Create IntentAnalyzer with configuration from settings and config files.

    Args:
        api_key: Override API key (defaults to settings/config)
        model: Override model name (defaults to config)
        base_url: Override base URL (defaults to settings)

    Returns:
        Configured IntentAnalyzer instance
    """
    # Load LLM configuration
    config = load_config()
    llm_config = config.get("llm", {})

    # Determine API key
    final_api_key = api_key or llm_config.get("api_key") or settings.OPENAI_API_KEY
    if not final_api_key:
        raise ValueError("API key is required. Set OPENAI_API_KEY in .env or config/llm.yaml")

    # Determine base URL first
    final_base_url = base_url or llm_config.get("base_url") or settings.OPENAI_BASE_URL

    # Determine model - prioritize settings.OPENAI_MODEL for environment-based config
    final_model = model or settings.OPENAI_MODEL or llm_config.get("model") or "Doubao-Seed-2.0-pro"

    # Create IntentAnalyzer
    analyzer = IntentAnalyzer(
        api_key=final_api_key,
        model=final_model,
        base_url=final_base_url
    )

    return analyzer
