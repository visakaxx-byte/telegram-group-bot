"""
回复判断逻辑模块
判断是否需要对消息进行回复
"""

import re
from typing import Optional, List
from dataclasses import dataclass


@dataclass
class ReplyDecision:
    """回复决策结果"""
    should_reply: bool
    reason: str
    create_ticket: bool = False


class ReplyDetector:
    """智能回复判断器"""

    def __init__(self, bot_user_id: int, bot_username: str):
        """
        初始化回复判断器

        Args:
            bot_user_id: Bot 的 Telegram User ID
            bot_username: Bot 的用户名（不含@）
        """
        self.bot_user_id = bot_user_id
        self.bot_username = bot_username.lstrip('@')

        # 人工服务请求关键词（中文 + 俄语）
        self.human_request_keywords = [
            # 中文
            '人工', '客服', '转人工', '真人', '联系客服',
            # 俄语
            'человек', 'оператор', 'менеджер', 'сотрудник',
            'живой человек', 'реальный человек',
            # 英文
            'human', 'agent', 'staff', 'real person', 'talk to human'
        ]

    async def should_reply(
        self,
        message_content: str,
        mentioned_user_ids: List[int],
        reply_to_message_id: Optional[int],
        is_reply_to_bot: bool,
        thread_transferred: bool,
        telegram_user_id: int
    ) -> ReplyDecision:
        """
        判断是否需要回复消息

        Args:
            message_content: 消息内容
            mentioned_user_ids: 被@的用户ID列表
            reply_to_message_id: 回复的消息ID
            is_reply_to_bot: 是否回复Bot的消息
            thread_transferred: 对话是否已转人工
            telegram_user_id: 发送者的Telegram用户ID

        Returns:
            ReplyDecision: 回复决策结果
        """

        # 规则1: 已转人工 → False
        if thread_transferred:
            return ReplyDecision(
                should_reply=False,
                reason="conversation_transferred_to_human"
            )

        # 规则2: 请求人工 → False（创建工单）
        if self._detect_human_request(message_content):
            return ReplyDecision(
                should_reply=False,
                reason="human_service_requested",
                create_ticket=True
            )

        # 规则3: 被 @ → True
        if self.bot_user_id in mentioned_user_ids:
            return ReplyDecision(
                should_reply=True,
                reason="bot_mentioned"
            )

        # 规则3.1: 消息中包含 @bot_username → True
        if self._is_bot_mentioned_in_text(message_content):
            return ReplyDecision(
                should_reply=True,
                reason="bot_username_in_message"
            )

        # 规则4: 回复 Bot 的消息 → True
        if reply_to_message_id and is_reply_to_bot:
            return ReplyDecision(
                should_reply=True,
                reason="reply_to_bot_message"
            )

        # 规则5: 检测到提问 → True
        from .question_detector import QuestionDetector
        question_detector = QuestionDetector()
        if question_detector.is_question(message_content):
            return ReplyDecision(
                should_reply=True,
                reason="question_detected"
            )

        # 默认: 不回复
        return ReplyDecision(
            should_reply=False,
            reason="no_trigger_condition"
        )

    def _detect_human_request(self, content: str) -> bool:
        """
        检测是否请求人工服务

        Args:
            content: 消息内容

        Returns:
            bool: 是否请求人工服务
        """
        if not content:
            return False

        content_lower = content.lower()

        # 检查关键词
        for keyword in self.human_request_keywords:
            if keyword.lower() in content_lower:
                return True

        return False

    def _is_bot_mentioned_in_text(self, content: str) -> bool:
        """
        检测消息文本中是否包含 @bot_username

        Args:
            content: 消息内容

        Returns:
            bool: 是否提及Bot
        """
        if not content:
            return False

        # 匹配 @username 格式
        pattern = r'@' + re.escape(self.bot_username)
        return bool(re.search(pattern, content, re.IGNORECASE))
