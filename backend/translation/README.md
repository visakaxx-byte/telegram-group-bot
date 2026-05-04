# Translation Module

Copied from telegram-automation project without modifications.

## Purpose
Bidirectional Chinese-Russian translation using Doubao LLM.

## Core Files
- `translator.py` - Translation service with caching
- `prompts.py` - Translation prompt templates

## Features
- Language detection
- Context-aware business translation
- Translation caching for efficiency
- Support for both OpenAI and Anthropic APIs

## Usage
```python
from translation import Translator

translator = Translator(
    api_key="...",
    base_url="...",
    model="Doubao-Seed-2.0-pro"
)

result = await translator.translate(
    text="你好",
    target_lang="ru"
)
# Returns: TranslationResult(translated_text="Привет", ...)
```
