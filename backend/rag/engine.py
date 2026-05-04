"""
RAG Engine for AI-powered response generation.
Supports both OpenAI and Anthropic (Doubao) APIs.
"""
import asyncio
import re
from typing import Dict, Any, List, Optional
from loguru import logger

from .retriever import Retriever
from .chroma_client import ChromaClient
from .prompts import (
    RESPONSE_PROMPT,
    format_conversation_history,
    format_knowledge_context,
    format_user_info
)
from utils.text_filter import clean_llm_response
from config.settings import settings


class RAGEngine:
    """
    RAG (Retrieval-Augmented Generation) Engine.

    Combines retrieval from knowledge base with LLM generation
    to create context-aware responses.
    """

    def __init__(
        self,
        chroma_client: ChromaClient,
        openai_api_key: str,
        model: str = "Doubao-Seed-2.0-pro",
        temperature: float = 0.7,
        base_url: Optional[str] = None,
        fallback_config: Optional[Dict[str, Any]] = None
    ):
        """
        Initialize RAG engine.

        Args:
            chroma_client: ChromaDB client instance
            openai_api_key: API key
            model: Model to use (default: Doubao-Seed-2.0-pro)
            temperature: Generation temperature (0-1)
            base_url: Custom API base URL
            fallback_config: Fallback LLM configuration (optional)
        """
        self.retriever = Retriever(chroma_client)
        self.api_key = openai_api_key
        self.base_url = base_url
        self.model = model
        self.temperature = temperature
        self.fallback_config = fallback_config

        # Initialize primary client
        if self.base_url and "anthropic" in self.base_url:
            # Use Anthropic SDK for Doubao
            from anthropic import Anthropic
            self.client = Anthropic(api_key=self.api_key, base_url=self.base_url)
            self.client_type = "anthropic"
        else:
            # Use OpenAI SDK
            from openai import OpenAI
            client_kwargs = {"api_key": self.api_key}
            if self.base_url:
                client_kwargs["base_url"] = self.base_url
            self.client = OpenAI(**client_kwargs)
            self.client_type = "openai"

        # Initialize fallback client if configured
        self.fallback_client = None
        self.fallback_client_type = None
        self.fallback_model = None

        if fallback_config:
            try:
                fallback_base_url = fallback_config.get("base_url")
                fallback_api_key = fallback_config.get("api_key")
                self.fallback_model = fallback_config.get("model")

                if fallback_base_url and "anthropic" in fallback_base_url:
                    from anthropic import Anthropic
                    self.fallback_client = Anthropic(api_key=fallback_api_key, base_url=fallback_base_url)
                    self.fallback_client_type = "anthropic"
                else:
                    from openai import OpenAI
                    client_kwargs = {"api_key": fallback_api_key}
                    if fallback_base_url:
                        client_kwargs["base_url"] = fallback_base_url
                    self.fallback_client = OpenAI(**client_kwargs)
                    self.fallback_client_type = "openai"

                logger.info(f"Fallback LLM initialized: {self.fallback_model} ({self.fallback_client_type})")
            except Exception as e:
                logger.warning(f"Failed to initialize fallback LLM: {e}")
                self.fallback_client = None

        logger.info(f"RAG Engine initialized with model: {model}, client: {self.client_type}, base_url: {base_url or 'default'}")

    async def generate_response(
        self,
        message: str,
        context: Dict[str, Any]
    ) -> str:
        """
        Generate response to user message.

        Args:
            message: User's message
            context: Conversation context
                {
                    "user_info": Dict[str, Any],
                    "conversation_history": List[Dict[str, str]],
                    "intent_score": int (optional)
                }

        Returns:
            Generated response message
        """
        try:
            user_info = context.get("user_info", {})
            conversation_history = context.get("conversation_history", [])
            intent_score = context.get("intent_score", 5)

            # Retrieve relevant knowledge (run in thread pool)
            docs = []
            try:
                # Check if user is asking for contact information
                contact_keywords = ['联系', '电话', '号码', 'phone', '微信', 'wechat', '邮箱', 'email', '怎么联系', '如何联系']
                is_asking_contact = any(keyword in message.lower() for keyword in contact_keywords)

                if is_asking_contact:
                    # Force retrieve contact information with higher priority
                    logger.info("Detected contact information query, forcing contact info retrieval")
                    contact_docs = await asyncio.to_thread(
                        self.retriever.retrieve,
                        query="联系方式 电话 邮箱 contact",
                        top_k=5
                    )
                    # Filter for contact-related documents
                    contact_docs = [doc for doc in contact_docs if any(kw in doc.get('text', '').lower() for kw in ['电话', 'phone', '邮箱', 'email', '+86', '@'])]

                    # Also get regular query results
                    regular_docs = await asyncio.to_thread(
                        self.retriever.retrieve,
                        query=message,
                        top_k=2
                    )

                    # Combine: prioritize contact docs
                    docs = contact_docs[:2] + regular_docs[:1]
                    logger.info(f"Retrieved {len(docs)} documents for contact query")
                else:
                    # Normal retrieval
                    docs = await asyncio.to_thread(
                        self.retriever.retrieve,
                        query=message,
                        top_k=3
                    )
            except Exception as retrieval_error:
                logger.warning(f"Failed to retrieve documents, continuing without RAG: {retrieval_error}")
                docs = []

            # Format prompt
            prompt = RESPONSE_PROMPT.format(
                user_info=format_user_info(user_info),
                conversation_history=format_conversation_history(conversation_history),
                user_message=message,
                knowledge_context=format_knowledge_context(docs)
            )

            # Generate with LLM (run in thread pool)
            response = await self._generate_async(prompt)

            logger.info(f"Generated response for intent_score: {intent_score}")
            return response

        except Exception as e:
            logger.error(f"Error generating response: {e}")
            raise

    async def _generate_async(self, prompt: str) -> str:
        """
        Generate text using LLM API (async wrapper).

        Args:
            prompt: Formatted prompt

        Returns:
            Generated text
        """
        return await asyncio.to_thread(self._generate, prompt)

    def _generate(self, prompt: str) -> str:
        """
        Generate text using LLM with fallback support.

        Args:
            prompt: Formatted prompt

        Returns:
            Generated text
        """
        try:
            try:
                return self._call_llm_sync(
                    client=self.client,
                    client_type=self.client_type,
                    model=self.model,
                    prompt=prompt,
                    is_fallback=False
                )
            except Exception as primary_error:
                logger.error(f"Primary LLM ({self.model}) failed: {primary_error}")

                if self.fallback_client:
                    logger.info(f"Attempting fallback LLM: {self.fallback_model}")
                    return self._call_llm_sync(
                        client=self.fallback_client,
                        client_type=self.fallback_client_type,
                        model=self.fallback_model,
                        prompt=prompt,
                        is_fallback=True
                    )
                else:
                    raise primary_error

        except Exception as e:
            logger.error(f"LLM generation failed: {e}")
            raise

    def _call_llm_sync(
        self,
        client: Any,
        client_type: str,
        model: str,
        prompt: str,
        is_fallback: bool = False
    ) -> str:
        """
        Call LLM API synchronously.

        Args:
            client: LLM client instance
            client_type: "openai" or "anthropic"
            model: Model name
            prompt: Formatted prompt
            is_fallback: Whether this is a fallback call

        Returns:
            Generated text
        """
        try:
            if client_type == "anthropic":
                # Use Anthropic SDK
                response = client.messages.create(
                    model=model,
                    max_tokens=self.fallback_config.get("max_tokens", 500) if is_fallback else 500,
                    temperature=self.fallback_config.get("temperature", 0.7) if is_fallback else self.temperature,
                    messages=[{"role": "user", "content": prompt}]
                )

                # Extract text from content blocks
                text = self._extract_text_blocks(response.content)

                # Clean response
                cleaned = clean_llm_response(text, remove_think=settings.REMOVE_THINK_TAGS)
                return cleaned

            else:
                # Use OpenAI SDK
                response = client.chat.completions.create(
                    model=model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=self.fallback_config.get("temperature", 0.7) if is_fallback else self.temperature,
                    max_tokens=self.fallback_config.get("max_tokens", 500) if is_fallback else 500
                )

                text = response.choices[0].message.content.strip()

                # Clean response
                cleaned = clean_llm_response(text, remove_think=settings.REMOVE_THINK_TAGS)
                return cleaned

        except Exception as e:
            logger.error(f"LLM API call failed: {e}")
            raise

    def _extract_text_blocks(self, content_blocks: List[Any]) -> str:
        """Extract text from Anthropic content blocks."""
        texts = []
        for block in content_blocks:
            if hasattr(block, 'text'):
                texts.append(block.text)
        return "\n".join(texts)

    def add_knowledge(self, documents: List[Dict[str, Any]]) -> None:
        """
        Add documents to knowledge base.

        Args:
            documents: List of documents to add
        """
        try:
            self.retriever.chroma_client.add_documents(documents)
            logger.info(f"Added {len(documents)} documents to knowledge base")
        except Exception as e:
            logger.error(f"Error adding knowledge: {e}")
            raise

    def get_embedding(self, text: str) -> List[float]:
        """
        Get embedding vector for text.

        Args:
            text: Text to embed

        Returns:
            Embedding vector
        """
        try:
            return self.retriever.chroma_client.get_embedding(text)
        except Exception as e:
            logger.error(f"Error getting embedding: {e}")
            raise

