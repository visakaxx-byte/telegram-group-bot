"""
消息处理器
协调各个模块处理消息
"""

from typing import Optional, Dict, Any, List
from datetime import datetime
import logging

from .reply_detector import ReplyDetector, ReplyDecision
from .context_tracker import ContextTracker
from .question_detector import QuestionDetector


logger = logging.getLogger(__name__)


class MessageProcessor:
    """消息处理器"""

    def __init__(
        self,
        db_pool,
        bot_user_id: int,
        bot_username: str,
        rag_engine=None,
        conversation_manager=None,
        ticket_manager=None
    ):
        """
        初始化消息处理器

        Args:
            db_pool: 数据库连接池
            bot_user_id: Bot的Telegram用户ID
            bot_username: Bot的用户名
            rag_engine: RAG引擎（可选）
            conversation_manager: 对话管理器（可选）
            ticket_manager: 工单管理器（可选）
        """
        self.db = db_pool
        self.bot_user_id = bot_user_id
        self.bot_username = bot_username

        # 初始化子模块
        self.reply_detector = ReplyDetector(bot_user_id, bot_username)
        self.context_tracker = ContextTracker(db_pool)
        self.question_detector = QuestionDetector()

        # 外部依赖（可选）
        self.rag_engine = rag_engine
        self.conversation_manager = conversation_manager
        self.ticket_manager = ticket_manager

    async def process_message(
        self,
        message_data: Dict[str, Any],
        channel: str = 'group'
    ) -> Optional[str]:
        """
        处理消息并决定是否回复

        Args:
            message_data: 消息数据
                - message_id: 消息ID
                - telegram_user_id: 发送者ID
                - group_id: 群组ID（群组消息）
                - content: 消息内容
                - reply_to_message_id: 回复的消息ID
                - mentioned_user_ids: 被@的用户ID列表
                - sent_at: 发送时间
            channel: 渠道类型 ('group' 或 'private')

        Returns:
            Optional[str]: 回复内容（如果需要回复）
        """
        try:
            # 1. 保存消息到数据库
            message_id = await self.context_tracker.save_message(message_data, channel)
            logger.info(f"Message saved: {message_id}, channel: {channel}")

            # 2. 获取或创建对话线程
            thread = await self._get_or_create_thread(message_data, channel)
            if not thread:
                logger.error("Failed to get or create conversation thread")
                return None

            # 3. 判断是否回复Bot的消息
            is_reply_to_bot = False
            if message_data.get('reply_to_message_id'):
                is_reply_to_bot = await self.context_tracker.is_reply_to_bot(
                    message_data['reply_to_message_id'],
                    group_id=message_data.get('group_id'),
                    telegram_user_id=message_data.get('telegram_user_id')
                )

            # 4. 判断是否需要回复
            decision = await self.reply_detector.should_reply(
                message_content=message_data.get('content', ''),
                mentioned_user_ids=message_data.get('mentioned_user_ids', []),
                reply_to_message_id=message_data.get('reply_to_message_id'),
                is_reply_to_bot=is_reply_to_bot,
                thread_transferred=thread.get('transferred_to_human', False),
                telegram_user_id=message_data['telegram_user_id']
            )

            logger.info(
                f"Reply decision: {decision.should_reply}, "
                f"reason: {decision.reason}, "
                f"create_ticket: {decision.create_ticket}"
            )

            # 5. 处理人工服务请求
            if decision.create_ticket:
                await self._create_service_ticket(thread['id'], message_data, channel)
                return None

            # 6. 不需要回复
            if not decision.should_reply:
                return None

            # 7. 生成回复
            reply_content = await self._generate_reply(
                thread_id=thread['id'],
                message_data=message_data,
                channel=channel
            )

            # 8. 更新对话线程
            if self.conversation_manager:
                await self.conversation_manager.update_thread(
                    thread['id'],
                    last_message_at=message_data['sent_at'],
                    last_bot_reply_at=datetime.now()
                )

            return reply_content

        except Exception as e:
            logger.error(f"Error processing message: {e}", exc_info=True)
            return None

    async def _get_or_create_thread(
        self,
        message_data: Dict[str, Any],
        channel: str
    ) -> Optional[Dict[str, Any]]:
        """获取或创建对话线程"""
        if self.conversation_manager:
            return await self.conversation_manager.get_or_create_thread(
                telegram_user_id=message_data['telegram_user_id'],
                group_id=message_data.get('group_id'),
                channel=channel
            )
        else:
            # 简化版：直接查询数据库
            query = """
                SELECT * FROM conversation_threads
                WHERE telegram_user_id = $1 AND channel = $2
                AND ($3::int IS NULL OR group_id = $3)
                ORDER BY created_at DESC
                LIMIT 1
            """
            result = await self.db.fetchrow(
                query,
                message_data['telegram_user_id'],
                channel,
                message_data.get('group_id')
            )

            if result:
                return dict(result)

            # 创建新线程
            insert_query = """
                INSERT INTO conversation_threads (
                    telegram_user_id, group_id, channel, status, created_at, updated_at
                ) VALUES ($1, $2, $3, 'active', NOW(), NOW())
                RETURNING *
            """
            new_thread = await self.db.fetchrow(
                insert_query,
                message_data['telegram_user_id'],
                message_data.get('group_id'),
                channel
            )
            return dict(new_thread) if new_thread else None

    async def _create_service_ticket(
        self,
        thread_id: int,
        message_data: Dict[str, Any],
        channel: str
    ):
        """创建人工服务工单"""
        if self.ticket_manager:
            await self.ticket_manager.create_ticket(
                thread_id=thread_id,
                telegram_user_id=message_data['telegram_user_id'],
                channel=channel
            )
            logger.info(f"Service ticket created for thread: {thread_id}")
        else:
            # 简化版：直接插入数据库
            query = """
                INSERT INTO service_tickets (
                    thread_id, telegram_user_id, channel, status, created_at
                ) VALUES ($1, $2, $3, 'pending', NOW())
            """
            await self.db.execute(
                query,
                thread_id,
                message_data['telegram_user_id'],
                channel
            )
            logger.info(f"Service ticket created (simple) for thread: {thread_id}")

    async def _generate_reply(
        self,
        thread_id: int,
        message_data: Dict[str, Any],
        channel: str
    ) -> Optional[str]:
        """生成回复内容"""
        try:
            # 获取对话上下文
            context_messages = await self.context_tracker.get_conversation_context(
                telegram_user_id=message_data['telegram_user_id'],
                group_id=message_data.get('group_id'),
                limit=10
            )

            # 如果有RAG引擎，使用RAG生成回复
            if self.rag_engine:
                reply = await self.rag_engine.generate_response(
                    query=message_data.get('content', ''),
                    context_messages=context_messages,
                    user_id=message_data['telegram_user_id']
                )
                return reply

            # 否则返回默认回复
            return "收到您的消息，我们会尽快回复您。"

        except Exception as e:
            logger.error(f"Error generating reply: {e}", exc_info=True)
            return "抱歉，处理您的消息时出现了问题，请稍后再试。"

    async def get_conversation_context(
        self,
        telegram_user_id: int,
        group_id: Optional[int] = None,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """
        获取对话上下文（供外部调用）

        Args:
            telegram_user_id: 用户ID
            group_id: 群组ID（可选）
            limit: 返回消息数量

        Returns:
            List[Dict]: 消息列表
        """
        return await self.context_tracker.get_conversation_context(
            telegram_user_id, group_id, limit
        )

    def detect_human_request(self, content: str) -> bool:
        """
        检测是否请求人工服务（供外部调用）

        Args:
            content: 消息内容

        Returns:
            bool: 是否请求人工服务
        """
        return self.reply_detector._detect_human_request(content)

    def is_question(self, text: str) -> bool:
        """
        判断是否为提问（供外部调用）

        Args:
            text: 消息文本

        Returns:
            bool: 是否为提问
        """
        return self.question_detector.is_question(text)
