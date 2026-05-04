"""
Translator service for bidirectional Chinese-Russian translation.
Uses Doubao LLM API for high-quality business translation.
"""
import asyncio
import re
from dataclasses import dataclass
from typing import Optional, Dict, Any
from loguru import logger

from .prompts import (
    LANGUAGE_DETECTION_PROMPT,
    TRANSLATION_PROMPT,
    LANGUAGE_NAMES,
    BUSINESS_TERMS_CONTEXT
)


@dataclass
class TranslationResult:
    """Result of a translation operation."""
    translated_text: str
    confidence: float
    detected_lang: str
    source_lang: str
    target_lang: str


class Translator:
    """
    Translation service using Doubao LLM API.

    Supports:
    - Language detection
    - Bidirectional Chinese-Russian translation
    - Context-aware business translation
    - Translation caching for efficiency
    """

    def __init__(
        self,
        api_key: str,
        base_url: str,
        model: str = "Doubao-Seed-2.0-pro",
        temperature: float = 0.3,
        cache_enabled: bool = True
    ):
        """
        Initialize Translator.

        Args:
            api_key: API key for LLM service
            base_url: Base URL for API
            model: Model to use for translation
            temperature: Generation temperature (lower for more consistent translation)
            cache_enabled: Whether to enable translation caching
        """
        self.api_key = api_key
        self.base_url = base_url
        self.model = model
        self.temperature = temperature
        self.cache_enabled = cache_enabled

        # Initialize translation cache
        self._cache: Dict[str, TranslationResult] = {}

        # Initialize LLM client
        self._init_client()

        logger.info(
            f"Translator initialized: model={model}, "
            f"cache_enabled={cache_enabled}, base_url={base_url}"
        )

    def _init_client(self):
        """Initialize the appropriate LLM client based on base_url."""
        if "anthropic" in self.base_url:
            from anthropic import Anthropic
            self.client = Anthropic(api_key=self.api_key, base_url=self.base_url)
            self.client_type = "anthropic"
        else:
            from openai import OpenAI
            self.client = OpenAI(api_key=self.api_key, base_url=self.base_url)
            self.client_type = "openai"

    async def detect_language(self, text: str) -> str:
        """
        Detect the language of the given text.

        Args:
            text: Text to detect language for

        Returns:
            Language code (zh, ru, en, etc.)
        """
        try:
            # Quick heuristic check first
            lang = self._quick_detect(text)
            if lang:
                logger.debug(f"Quick detected language: {lang}")
                return lang

            # Fall back to LLM detection for ambiguous cases
            prompt = LANGUAGE_DETECTION_PROMPT.format(text=text[:200])
            response = await self._call_llm_async(prompt, max_tokens=10)

            # Extract language code from response
            lang_code = response.strip().lower()
            # Validate and normalize
            if lang_code in ["zh", "chinese", "中文"]:
                return "zh"
            elif lang_code in ["ru", "russian", "русский"]:
                return "ru"
            elif lang_code in ["en", "english"]:
                return "en"
            else:
                # Default to Chinese if uncertain
                logger.warning(f"Uncertain language detection: {lang_code}, defaulting to zh")
                return "zh"

        except Exception as e:
            logger.error(f"Error detecting language: {e}")
            # Default to Chinese on error
            return "zh"

    def _quick_detect(self, text: str) -> Optional[str]:
        """
        Quick heuristic language detection.

        Args:
            text: Text to detect

        Returns:
            Language code or None if uncertain
        """
        if not text:
            return "zh"

        # Count character types
        chinese_chars = len(re.findall(r'[\u4e00-\u9fff]', text))
        cyrillic_chars = len(re.findall(r'[\u0400-\u04ff]', text))
        latin_chars = len(re.findall(r'[a-zA-Z]', text))

        total_chars = len(text)
        if total_chars == 0:
            return "zh"

        # Calculate ratios
        chinese_ratio = chinese_chars / total_chars
        cyrillic_ratio = cyrillic_chars / total_chars
        latin_ratio = latin_chars / total_chars

        # Determine language based on dominant character set
        if chinese_ratio > 0.3:
            return "zh"
        elif cyrillic_ratio > 0.3:
            return "ru"
        elif latin_ratio > 0.5:
            return "en"

        return None

    async def translate(
        self,
        text: str,
        source_lang: str,
        target_lang: str,
        context: Optional[str] = None
    ) -> TranslationResult:
        """
        Translate text from source language to target language.

        Args:
            text: Text to translate
            source_lang: Source language code (zh, ru, en)
            target_lang: Target language code (zh, ru, en)
            context: Optional conversation context for better translation

        Returns:
            TranslationResult with translated text and metadata
        """
        try:
            # Check cache first
            if self.cache_enabled:
                cache_key = self._get_cache_key(text, source_lang, target_lang)
                if cache_key in self._cache:
                    logger.debug(f"Translation cache hit for: {text[:50]}...")
                    return self._cache[cache_key]

            # Skip translation if source and target are the same
            if source_lang == target_lang:
                return TranslationResult(
                    translated_text=text,
                    confidence=1.0,
                    detected_lang=source_lang,
                    source_lang=source_lang,
                    target_lang=target_lang
                )

            # Build context
            full_context = BUSINESS_TERMS_CONTEXT
            if context:
                full_context += f"\n\n对话上下文:\n{context}"

            # Format prompt
            prompt = TRANSLATION_PROMPT.format(
                source_lang=LANGUAGE_NAMES.get(source_lang, source_lang),
                target_lang=LANGUAGE_NAMES.get(target_lang, target_lang),
                context=full_context,
                text=text
            )

            # Call LLM
            translated = await self._call_llm_async(prompt, max_tokens=1000)

            # Clean up response - extract only the translation
            translated = translated.strip()

            # Remove markdown formatting and explanations
            # If response contains "翻译：" or "翻译结果", extract the part after it
            if "翻译：" in translated:
                translated = translated.split("翻译：", 1)[1].strip()
            elif "翻译结果" in translated:
                translated = translated.split("翻译结果", 1)[1].strip()

            # Remove markdown headers (# ## ###)
            lines = translated.split('\n')
            clean_lines = []
            skip_next = False
            for line in lines:
                line = line.strip()
                # Skip markdown headers
                if line.startswith('#'):
                    continue
                # Skip separator lines
                if line in ['---', '***', '___']:
                    continue
                # Skip table headers and separators
                if line.startswith('|') or line.startswith('-'):
                    continue
                # Skip explanation sections
                if '说明' in line or '注释' in line or '备注' in line:
                    skip_next = True
                    continue
                if skip_next and not line:
                    skip_next = False
                    continue
                if skip_next:
                    continue
                # Keep non-empty lines
                if line:
                    clean_lines.append(line)

            # Join cleaned lines
            if clean_lines:
                translated = '\n'.join(clean_lines)

            # If still too long or contains markdown, take first paragraph
            if len(translated) > 500 or '**' in translated:
                # Extract text between ** markers if present
                if '**' in translated:
                    parts = translated.split('**')
                    if len(parts) >= 3:
                        translated = parts[1].strip()
                # Otherwise take first non-empty paragraph
                else:
                    paragraphs = [p.strip() for p in translated.split('\n\n') if p.strip()]
                    if paragraphs:
                        translated = paragraphs[0]

            # Create result
            result = TranslationResult(
                translated_text=translated,
                confidence=0.9,  # High confidence for LLM translation
                detected_lang=source_lang,
                source_lang=source_lang,
                target_lang=target_lang
            )

            # Cache result
            if self.cache_enabled:
                self._cache[cache_key] = result

            logger.info(
                f"Translated {source_lang}->{target_lang}: "
                f"{text[:50]}... -> {translated[:50]}..."
            )

            return result

        except Exception as e:
            logger.error(f"Translation error: {e}")
            # Return original text on error
            return TranslationResult(
                translated_text=text,
                confidence=0.0,
                detected_lang=source_lang,
                source_lang=source_lang,
                target_lang=target_lang
            )

    async def translate_auto(
        self,
        text: str,
        target_lang: str,
        context: Optional[str] = None
    ) -> TranslationResult:
        """
        Auto-detect source language and translate to target language.

        Args:
            text: Text to translate
            target_lang: Target language code
            context: Optional conversation context

        Returns:
            TranslationResult with translated text and metadata
        """
        source_lang = await self.detect_language(text)
        return await self.translate(text, source_lang, target_lang, context)

    async def _call_llm_async(self, prompt: str, max_tokens: int = 500) -> str:
        """
        Call LLM API asynchronously.

        Args:
            prompt: Prompt to send
            max_tokens: Maximum tokens to generate

        Returns:
            Generated text
        """
        return await asyncio.to_thread(self._call_llm, prompt, max_tokens)

    def _call_llm(self, prompt: str, max_tokens: int = 500) -> str:
        """
        Call LLM API synchronously.

        Args:
            prompt: Prompt to send
            max_tokens: Maximum tokens to generate

        Returns:
            Generated text
        """
        try:
            if self.client_type == "anthropic":
                response = self.client.messages.create(
                    model=self.model,
                    max_tokens=max_tokens,
                    temperature=self.temperature,
                    messages=[
                        {"role": "user", "content": prompt}
                    ]
                )
                # Extract text from response
                generated_text = ""
                for block in response.content:
                    if hasattr(block, 'text'):
                        generated_text += block.text
                return generated_text.strip()
            else:
                # OpenAI-compatible API
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "user", "content": prompt}
                    ],
                    temperature=self.temperature,
                    max_tokens=max_tokens
                )
                return response.choices[0].message.content.strip()

        except Exception as e:
            logger.error(f"LLM API call failed: {e}")
            raise

    def _get_cache_key(self, text: str, source_lang: str, target_lang: str) -> str:
        """
        Generate cache key for translation.

        Args:
            text: Text to translate
            source_lang: Source language
            target_lang: Target language

        Returns:
            Cache key string
        """
        import hashlib
        content = f"{source_lang}:{target_lang}:{text}"
        return hashlib.md5(content.encode()).hexdigest()

    def clear_cache(self):
        """Clear translation cache."""
        self._cache.clear()
        logger.info("Translation cache cleared")

    def get_cache_stats(self) -> Dict[str, Any]:
        """
        Get translation cache statistics.

        Returns:
            Dictionary with cache stats
        """
        return {
            "enabled": self.cache_enabled,
            "size": len(self._cache),
            "entries": list(self._cache.keys())[:10]  # First 10 keys
        }
