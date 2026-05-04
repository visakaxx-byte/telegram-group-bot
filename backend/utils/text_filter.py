"""
Text filtering utilities for cleaning LLM responses.
"""
import re
from typing import Optional


def remove_think_tags(text: str) -> str:
    """
    Remove <think>...</think> tags and their content from text.

    Args:
        text: Input text that may contain think tags

    Returns:
        Text with think tags removed
    """
    # Remove <think>...</think> blocks (including multiline)
    cleaned = re.sub(r'<think>.*?</think>', '', text, flags=re.DOTALL | re.IGNORECASE)

    # Remove any remaining standalone tags
    cleaned = re.sub(r'</?think>', '', cleaned, flags=re.IGNORECASE)

    # Clean up extra whitespace
    cleaned = re.sub(r'\n\s*\n\s*\n', '\n\n', cleaned)  # Max 2 consecutive newlines
    cleaned = cleaned.strip()

    return cleaned


def clean_llm_response(text: str, remove_think: bool = False) -> str:
    """
    Clean LLM response text.

    Args:
        text: Raw LLM response
        remove_think: Whether to remove <think> tags (default: False for debugging)

    Returns:
        Cleaned text
    """
    if remove_think:
        text = remove_think_tags(text)

    return text.strip()
