"""
Summary Generator for conversation context compression.

Uses LLM to generate concise summaries of long conversation threads.
"""
from datetime import datetime
from typing import Dict, Any, List, Optional
from loguru import logger


class SummaryGenerator:
    """
    Generates conversation summaries using LLM.

    Responsibilities:
    - Generate concise summaries of conversation threads
    - Compress long context windows
    - Extract key information (intent, topics, decisions)
    - Support multiple summary formats
    """

    def __init__(
        self,
        llm_client: Any,
        model: str = "Doubao-Seed-2.0-pro",
        temperature: float = 0.3
    ):
        """
        Initialize SummaryGenerator.

        Args:
            llm_client: LLM client (OpenAI-compatible or Anthropic)
            model: Model name for summary generation
            temperature: Generation temperature (lower = more focused)
        """
        self.llm_client = llm_client
        self.model = model
        self.temperature = temperature

    async def generate_summary(
        self,
        messages: List[Dict[str, Any]],
        summary_type: str = "brief",
        language: str = "zh"
    ) -> str:
        """
        Generate conversation summary from message history.

        Args:
            messages: List of message dictionaries with content, role, timestamp
            summary_type: Type of summary (brief/detailed/structured)
            language: Target language (zh/ru/en)

        Returns:
            Generated summary text

        Raises:
            ValueError: If messages list is empty or invalid
        """
        try:
            if not messages:
                raise ValueError("Messages list cannot be empty")

            logger.info(f"Generating {summary_type} summary for {len(messages)} messages")

            # Format conversation history
            conversation_text = self._format_messages(messages)

            # Build prompt based on summary type
            prompt = self._build_summary_prompt(
                conversation_text,
                summary_type,
                language
            )

            # Call LLM
            summary = await self._call_llm(prompt)

            logger.info(f"Generated summary: {len(summary)} chars")
            return summary

        except Exception as e:
            logger.error(f"Error generating summary: {e}")
            raise

    async def generate_context_summary(
        self,
        group_messages: List[Dict[str, Any]],
        private_messages: List[Dict[str, Any]],
        language: str = "zh"
    ) -> Dict[str, str]:
        """
        Generate merged summary from group and private chat contexts.

        Args:
            group_messages: Messages from group chat
            private_messages: Messages from private chat
            language: Target language

        Returns:
            Dictionary with group_summary, private_summary, and merged_summary
        """
        try:
            logger.info(
                f"Generating context summary: "
                f"group={len(group_messages)}, private={len(private_messages)}"
            )

            summaries = {}

            # Generate group summary
            if group_messages:
                summaries["group_summary"] = await self.generate_summary(
                    group_messages,
                    summary_type="brief",
                    language=language
                )
            else:
                summaries["group_summary"] = ""

            # Generate private summary
            if private_messages:
                summaries["private_summary"] = await self.generate_summary(
                    private_messages,
                    summary_type="brief",
                    language=language
                )
            else:
                summaries["private_summary"] = ""

            # Generate merged summary
            if group_messages or private_messages:
                all_messages = group_messages + private_messages
                # Sort by timestamp
                all_messages.sort(key=lambda x: x.get("created_at", datetime.min))

                summaries["merged_summary"] = await self.generate_summary(
                    all_messages,
                    summary_type="structured",
                    language=language
                )
            else:
                summaries["merged_summary"] = ""

            return summaries

        except Exception as e:
            logger.error(f"Error generating context summary: {e}")
            raise

    async def extract_key_points(
        self,
        messages: List[Dict[str, Any]],
        language: str = "zh"
    ) -> Dict[str, Any]:
        """
        Extract key points from conversation.

        Args:
            messages: List of message dictionaries
            language: Target language

        Returns:
            Dictionary with topics, questions, decisions, next_steps
        """
        try:
            if not messages:
                return {
                    "topics": [],
                    "questions": [],
                    "decisions": [],
                    "next_steps": []
                }

            logger.info(f"Extracting key points from {len(messages)} messages")

            conversation_text = self._format_messages(messages)

            prompt = self._build_extraction_prompt(conversation_text, language)

            # Call LLM
            response = await self._call_llm(prompt)

            # Parse structured response
            key_points = self._parse_key_points(response)

            return key_points

        except Exception as e:
            logger.error(f"Error extracting key points: {e}")
            raise

    def _format_messages(self, messages: List[Dict[str, Any]]) -> str:
        """Format messages for LLM consumption."""
        formatted = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            timestamp = msg.get("created_at")

            if timestamp:
                if isinstance(timestamp, datetime):
                    time_str = timestamp.strftime("%Y-%m-%d %H:%M:%S")
                else:
                    time_str = str(timestamp)
                formatted.append(f"[{time_str}] {role}: {content}")
            else:
                formatted.append(f"{role}: {content}")

        return "\n".join(formatted)

    def _build_summary_prompt(
        self,
        conversation_text: str,
        summary_type: str,
        language: str
    ) -> str:
        """Build prompt for summary generation."""
        language_names = {
            "zh": "中文",
            "ru": "русский",
            "en": "English"
        }
        lang_name = language_names.get(language, "中文")

        if summary_type == "brief":
            return f"""请用{lang_name}简要总结以下对话的核心内容（2-3句话）：

{conversation_text}

总结："""

        elif summary_type == "detailed":
            return f"""请用{lang_name}详细总结以下对话，包括：
1. 主要讨论的话题
2. 客户的需求和问题
3. 已提供的解决方案
4. 待解决的问题

对话内容：
{conversation_text}

详细总结："""

        elif summary_type == "structured":
            return f"""请用{lang_name}以结构化格式总结以下对话：

对话内容：
{conversation_text}

请按以下格式输出：
【话题】：
【客户需求】：
【已讨论内容】：
【待办事项】：

总结："""

        else:
            raise ValueError(f"Invalid summary_type: {summary_type}")

    def _build_extraction_prompt(self, conversation_text: str, language: str) -> str:
        """Build prompt for key point extraction."""
        language_names = {
            "zh": "中文",
            "ru": "русский",
            "en": "English"
        }
        lang_name = language_names.get(language, "中文")

        return f"""请从以下对话中提取关键信息，用{lang_name}输出：

对话内容：
{conversation_text}

请按以下JSON格式输出：
{{
  "topics": ["话题1", "话题2"],
  "questions": ["问题1", "问题2"],
  "decisions": ["决定1", "决定2"],
  "next_steps": ["下一步1", "下一步2"]
}}

输出："""

    async def _call_llm(self, prompt: str) -> str:
        """
        Call LLM API to generate response.

        Args:
            prompt: Input prompt

        Returns:
            Generated text
        """
        try:
            # Check client type
            if hasattr(self.llm_client, 'chat') and hasattr(self.llm_client.chat, 'completions'):
                # OpenAI-compatible client
                response = self.llm_client.chat.completions.create(
                    model=self.model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=self.temperature,
                    max_tokens=1000
                )
                return response.choices[0].message.content.strip()

            elif hasattr(self.llm_client, 'messages') and hasattr(self.llm_client.messages, 'create'):
                # Anthropic client
                response = self.llm_client.messages.create(
                    model=self.model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=self.temperature,
                    max_tokens=1000
                )
                return response.content[0].text.strip()

            else:
                raise ValueError("Unsupported LLM client type")

        except Exception as e:
            logger.error(f"LLM API call failed: {e}")
            raise

    def _parse_key_points(self, response: str) -> Dict[str, Any]:
        """Parse structured key points from LLM response."""
        try:
            import json
            import re

            # Try to extract JSON from response
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                data = json.loads(json_match.group())
                return {
                    "topics": data.get("topics", []),
                    "questions": data.get("questions", []),
                    "decisions": data.get("decisions", []),
                    "next_steps": data.get("next_steps", [])
                }
            else:
                # Fallback: return empty structure
                logger.warning("Could not parse JSON from LLM response")
                return {
                    "topics": [],
                    "questions": [],
                    "decisions": [],
                    "next_steps": []
                }

        except Exception as e:
            logger.error(f"Error parsing key points: {e}")
            return {
                "topics": [],
                "questions": [],
                "decisions": [],
                "next_steps": []
            }
