# RAG Module

Copied from telegram-automation project with modifications for group bot use case.

## Changes Made
- Removed merchant/account-specific logic
- Simplified prompts for general group bot conversations
- Kept core functionality: generate_response(), get_embedding()
- Removed: behavior simulation, scheduler integration, rate limiting

## Core Files
- `engine.py` - Main RAG engine with LLM integration
- `chroma_client.py` - Vector database client
- `retriever.py` - Knowledge base retrieval
- `prompts.py` - Simplified prompt templates
- `factory.py` - Factory for creating RAG instances
