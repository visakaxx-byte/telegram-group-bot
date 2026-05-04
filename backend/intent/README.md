# Intent Module

Copied from telegram-automation project without modifications.

## Purpose
Analyzes user messages to determine intent level (0-10 scale).

## Core Files
- `analyzer.py` - Intent analysis using LLM
- `factory.py` - Factory for creating analyzer instances

## Usage
```python
from intent import IntentAnalyzer

analyzer = IntentAnalyzer(api_key="...", model="Doubao-Seed-2.0-pro")
result = await analyzer.analyze_intent(
    message="用户消息",
    context={"conversation_history": [...]}
)
# Returns: {"score": 7, "reasoning": "...", "confidence": 0.85}
```
