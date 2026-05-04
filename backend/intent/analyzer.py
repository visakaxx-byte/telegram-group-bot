"""
Intent Analyzer using LLM to evaluate merchant purchase intent.
Supports both OpenAI and Anthropic (MiniMax) APIs.
"""
import json
from typing import Dict, Any, Optional
from loguru import logger
from config.settings import settings


INTENT_ANALYSIS_PROMPT = """
你是一个专业的销售意向分析助手。请分析以下对话中商家的购买意向程度。

**重要：你必须只返回JSON格式，不要添加任何解释文字或其他内容。**

评分标准（0-10分）：
- 0-3分：无意向或拒绝（明确拒绝、不感兴趣）
- 4-6分：中等意向（询问基本信息、表示可能感兴趣）
- 7-10分：高意向（询问价格、合作方式、要求详细资料）

商家信息：
{merchant_context}

对话历史：
{conversation_history}

当前消息：
{message}

请严格按照以下JSON格式返回，不要在JSON前后添加任何文字说明：
{{"score": <0-10的整数>, "reasoning": "<分析原因>", "confidence": <0.0-1.0的浮点数>}}

示例输出：
{{"score": 7, "reasoning": "商家询问了具体价格和合作方式，表现出明确的购买意向", "confidence": 0.85}}
"""


class IntentAnalyzer:
    """
    Analyzes merchant messages to determine purchase intent level.

    Uses LLM to evaluate messages on a 0-10 scale:
    - 0-3: No interest / rejection / irrelevant
    - 4-6: Interested but needs more info
    - 7-8: Clear interest, asking about price/details
    - 9-10: Ready to order / requesting quote
    """

    def __init__(self, api_key: Optional[str] = None, model: str = "Doubao-Seed-2.0-pro", base_url: Optional[str] = None):
        """
        Initialize the Intent Analyzer.

        Args:
            api_key: API key (defaults to settings.OPENAI_API_KEY)
            model: Model to use (default: gpt-4)
            base_url: Custom API base URL (e.g., for MiniMax)
        """
        self.api_key = api_key or settings.OPENAI_API_KEY
        if not self.api_key:
            raise ValueError("API key is required")

        # Support custom base URL (e.g., MiniMax)
        self.base_url = base_url or settings.OPENAI_BASE_URL
        self.model = model
        self.high_intent_threshold = 8

        # Determine which client to use based on base_url
        if self.base_url and "anthropic" in self.base_url:
            # Use Anthropic SDK for MiniMax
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

    def analyze_intent(self, message: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Analyze merchant message and return intent score with reasoning.

        Args:
            message: The merchant's message to analyze
            context: Optional context including:
                - merchant_info: Dict with merchant details
                - conversation_history: List of previous messages

        Returns:
            Dict with:
                - score: Intent score (0-10)
                - reasoning: Explanation of the score
                - confidence: Confidence level (0.0-1.0)

        Raises:
            OpenAIError: If API call fails
            ValueError: If response parsing fails
        """
        context = context or {}
        merchant_info = context.get("merchant_info", {})
        conversation_history = context.get("conversation_history", [])

        # Format merchant context
        merchant_context = self._format_merchant_context(merchant_info)

        # Format conversation history
        history_text = self._format_conversation_history(conversation_history)

        # Build prompt
        prompt = INTENT_ANALYSIS_PROMPT.format(
            merchant_context=merchant_context,
            conversation_history=history_text,
            message=message
        )

        try:
            # Call LLM API
            if self.client_type == "anthropic":
                # Use Anthropic API format (MiniMax M2.7) with retry logic
                max_retries = 3
                retry_delay = 1

                for attempt in range(max_retries):
                    try:
                        response = self.client.messages.create(
                            model=self.model,
                            max_tokens=500,
                            system="你是一个专业的销售意向分析助手。",
                            messages=[
                                {"role": "user", "content": prompt}
                            ]
                        )

                        # Extract text from response (handle ThinkingBlock and TextBlock)
                        content = ""
                        for block in response.content:
                            if block.type == "thinking":
                                # MiniMax M2.7 thinking block (skip)
                                pass
                            elif block.type == "text":
                                content += block.text
                        content = content.strip()
                        break  # Success

                    except Exception as api_error:
                        error_msg = str(api_error)

                        # Check if it's a retryable error
                        if "rate_limit" in error_msg.lower() or "429" in error_msg:
                            if attempt < max_retries - 1:
                                logger.warning(f"Rate limit hit, retrying in {retry_delay}s...")
                                import time
                                time.sleep(retry_delay)
                                retry_delay *= 2
                                continue
                        elif any(code in error_msg for code in ["500", "502", "503", "504"]):
                            if attempt < max_retries - 1:
                                logger.warning(f"Server error, retrying in {retry_delay}s...")
                                import time
                                time.sleep(retry_delay)
                                retry_delay *= 2
                                continue

                        # Non-retryable error or max retries reached
                        raise
            else:
                # Use OpenAI API format with retry logic
                max_retries = 3
                retry_delay = 2
                response = None

                for attempt in range(max_retries):
                    try:
                        response = self.client.chat.completions.create(
                            model=self.model,
                            messages=[
                                {"role": "system", "content": "你是一个专业的销售意向分析助手。"},
                                {"role": "user", "content": prompt}
                            ],
                            temperature=0.3,
                            max_tokens=500
                        )

                        # Validate response structure
                        if not response or not response.choices or len(response.choices) == 0:
                            raise ValueError("API returned empty response")

                        message_content = response.choices[0].message.content
                        if not message_content:
                            raise ValueError("API returned empty message content")

                        content = message_content.strip()
                        break  # Success
                    except Exception as api_error:
                        if attempt < max_retries - 1:
                            error_str = str(api_error)
                            if "529" in error_str or "503" in error_str or "overloaded" in error_str or "empty" in error_str:
                                logger.warning(f"Intent API error (attempt {attempt + 1}/{max_retries}), retrying in {retry_delay}s...")
                                import time
                                time.sleep(retry_delay)
                                retry_delay *= 2
                                continue
                        raise

            # Parse JSON response
            result = self._parse_response(content)

            return result

        except Exception as e:
            raise ValueError(f"Failed to analyze intent: {str(e)}") from e

    def should_transfer_to_human(self, score: int) -> bool:
        """
        Determine if conversation should be transferred to human agent.

        Args:
            score: Intent score (0-10)

        Returns:
            True if score >= high_intent_threshold (default: 8)
        """
        return score >= self.high_intent_threshold

    def _format_merchant_context(self, merchant_info: Dict[str, Any]) -> str:
        """Format merchant information for prompt."""
        if not merchant_info:
            return "无商家信息"

        parts = []
        if "name" in merchant_info:
            parts.append(f"商家名称: {merchant_info['name']}")
        if "business_type" in merchant_info:
            parts.append(f"业务类型: {merchant_info['business_type']}")
        if "location" in merchant_info:
            parts.append(f"位置: {merchant_info['location']}")

        return "\n".join(parts) if parts else "无商家信息"

    def _format_conversation_history(self, history: list) -> str:
        """Format conversation history for prompt."""
        if not history:
            return "无对话历史"

        formatted = []
        for msg in history[-5:]:  # Last 5 messages
            role = msg.get("role", "unknown")
            content = msg.get("content", "")
            formatted.append(f"{role}: {content}")

        return "\n".join(formatted) if formatted else "无对话历史"

    def _parse_response(self, content: str) -> Dict[str, Any]:
        """
        Parse LLM response with multiple fallback strategies.

        Args:
            content: Raw response from LLM

        Returns:
            Dict with score, reasoning, and confidence
        """
        import re

        # Strategy 1: Try direct JSON parse (entire response is JSON)
        try:
            data = json.loads(content.strip())
            if "score" in data:
                return self._validate_and_format_result(data)
        except json.JSONDecodeError:
            pass

        # Strategy 2: Use regex to extract JSON object
        try:
            json_pattern = r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}'
            matches = re.findall(json_pattern, content)
            if matches:
                # Try each match until one parses successfully
                for match in matches:
                    try:
                        data = json.loads(match)
                        if "score" in data:  # Validate it's our expected JSON
                            return self._validate_and_format_result(data)
                    except json.JSONDecodeError:
                        continue
        except Exception as e:
            logger.warning(f"Regex extraction failed: {e}")

        # Strategy 3: Find first { to last } (original approach)
        try:
            start_idx = content.find("{")
            end_idx = content.rfind("}") + 1

            if start_idx != -1 and end_idx > start_idx:
                json_str = content[start_idx:end_idx]

                # Try to parse JSON, handling potential multiple objects
                try:
                    data = json.loads(json_str)
                except json.JSONDecodeError:
                    # If there are multiple JSON objects, try to find the first complete one
                    brace_count = 0
                    for i, char in enumerate(json_str):
                        if char == '{':
                            brace_count += 1
                        elif char == '}':
                            brace_count -= 1
                            if brace_count == 0:
                                # Found a complete JSON object
                                json_str = json_str[:i+1]
                                break
                    data = json.loads(json_str)

                if "score" in data:
                    return self._validate_and_format_result(data)
        except (json.JSONDecodeError, ValueError) as e:
            logger.warning(f"Bracket extraction failed: {e}")

        # Strategy 4: Fallback - return default intent
        logger.error(f"Failed to parse JSON from response. Content: {content[:200]}...")
        return {
            "score": 5,
            "reasoning": "无法解析LLM响应，使用默认中等意向分数",
            "confidence": 0.3
        }

    def _validate_and_format_result(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate and format the parsed result.

        Args:
            data: Parsed JSON data

        Returns:
            Validated and formatted result

        Raises:
            ValueError: If validation fails
        """
        # Validate required fields
        if "score" not in data:
            raise ValueError("Missing 'score' field in response")

        score = int(data["score"])
        if not 0 <= score <= 10:
            raise ValueError(f"Score {score} out of range [0, 10]")

        return {
            "score": score,
            "reasoning": data.get("reasoning", ""),
            "confidence": float(data.get("confidence", 0.8))
        }

