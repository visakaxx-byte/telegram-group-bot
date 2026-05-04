"""
Human Reply Handler - 人工回复处理器
处理客服通过前端发送的人工回复
"""
from datetime import datetime
from typing import Optional, Dict, Any
from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


class HumanReplyHandler:
    """
    人工回复处理器

    核心功能：
    1. 接收客服的回复内容
    2. 通过 Bot 账号发送消息
    3. 记录消息到数据库
    4. 通知前端发送结果
    """

    def __init__(self, session: AsyncSession, bot_client=None):
        """
        初始化人工回复处理器

        Args:
            session: 数据库会话
            bot_client: Telegram Bot 客户端（Telethon）
        """
        self.session = session
        self.bot_client = bot_client

    def set_bot_client(self, bot_client):
        """
        设置 Bot 客户端

        Args:
            bot_client: Telegram Bot 客户端
        """
        self.bot_client = bot_client
        logger.info("Bot client registered for human reply handler")

    async def send_reply(
        self,
        ticket_id: int,
        staff_id: int,
        message_text: str,
        reply_to_message_id: Optional[int] = None
    ) -> Optional[Dict[str, Any]]:
        """
        发送人工回复

        Args:
            ticket_id: 工单ID
            staff_id: 客服ID
            message_text: 回复内容
            reply_to_message_id: 回复的消息ID（可选）

        Returns:
            发送结果字典，失败返回None
        """
        try:
            # 1. 获取工单信息
            from database.models import ServiceTicket, ConversationThread

            stmt = select(ServiceTicket).where(ServiceTicket.id == ticket_id)
            result = await self.session.execute(stmt)
            ticket = result.scalar_one_or_none()

            if not ticket:
                logger.error(f"Ticket {ticket_id} not found")
                return None

            if ticket.status not in ['assigned', 'pending']:
                logger.warning(
                    f"Ticket {ticket_id} is not active (status: {ticket.status})"
                )
                return None

            # 2. 获取对话线程信息
            stmt = select(ConversationThread).where(
                ConversationThread.id == ticket.thread_id
            )
            result = await self.session.execute(stmt)
            thread = result.scalar_one_or_none()

            if not thread:
                logger.error(f"Thread {ticket.thread_id} not found")
                return None

            # 3. 发送消息
            if not self.bot_client:
                logger.error("Bot client not initialized")
                return None

            sent_message = await self._send_telegram_message(
                chat_id=thread.group_id if ticket.channel == 'group' else ticket.telegram_user_id,
                text=message_text,
                reply_to_message_id=reply_to_message_id
            )

            if not sent_message:
                return None

            # 4. 记录消息到数据库
            message_record = await self._save_message(
                thread_id=ticket.thread_id,
                telegram_user_id=ticket.telegram_user_id,
                message_id=sent_message['message_id'],
                message_text=message_text,
                is_from_bot=True,
                staff_id=staff_id,
                channel=ticket.channel
            )

            # 5. 更新对话线程
            thread.last_message_at = datetime.now()
            thread.message_count += 1
            await self.session.commit()

            logger.info(
                f"Human reply sent for ticket {ticket_id} by staff {staff_id}, "
                f"message_id: {sent_message['message_id']}"
            )

            return {
                'success': True,
                'ticket_id': ticket_id,
                'message_id': sent_message['message_id'],
                'message_text': message_text,
                'sent_at': datetime.now().isoformat(),
                'staff_id': staff_id
            }

        except Exception as e:
            logger.error(f"Failed to send human reply for ticket {ticket_id}: {e}")
            await self.session.rollback()
            return None

    async def _send_telegram_message(
        self,
        chat_id: int,
        text: str,
        reply_to_message_id: Optional[int] = None
    ) -> Optional[Dict[str, Any]]:
        """
        通过 Bot 发送 Telegram 消息

        Args:
            chat_id: 聊天ID（群组ID或用户ID）
            text: 消息内容
            reply_to_message_id: 回复的消息ID

        Returns:
            发送结果字典
        """
        try:
            if not self.bot_client:
                logger.error("Bot client not available")
                return None

            # 使用 Telethon 发送消息
            message = await self.bot_client.send_message(
                entity=chat_id,
                message=text,
                reply_to=reply_to_message_id
            )

            return {
                'message_id': message.id,
                'chat_id': chat_id,
                'text': text,
                'date': message.date.isoformat() if message.date else None
            }

        except Exception as e:
            logger.error(f"Failed to send Telegram message to {chat_id}: {e}")
            return None

    async def _save_message(
        self,
        thread_id: int,
        telegram_user_id: int,
        message_id: int,
        message_text: str,
        is_from_bot: bool,
        staff_id: Optional[int] = None,
        channel: str = "group"
    ) -> Optional[Any]:
        """
        保存消息到数据库

        Args:
            thread_id: 对话线程ID
            telegram_user_id: Telegram用户ID
            message_id: 消息ID
            message_text: 消息内容
            is_from_bot: 是否来自Bot
            staff_id: 客服ID（人工回复时）
            channel: 渠道类型

        Returns:
            消息记录对象
        """
        try:
            from database.models import Message

            message = Message(
                thread_id=thread_id,
                telegram_user_id=telegram_user_id,
                message_id=message_id,
                message_text=message_text,
                is_from_bot=is_from_bot,
                is_human_takeover=True if staff_id else False,
                staff_id=staff_id,
                channel=channel,
                sent_at=datetime.now()
            )

            self.session.add(message)
            await self.session.commit()
            await self.session.refresh(message)

            return message

        except Exception as e:
            logger.error(f"Failed to save message: {e}")
            await self.session.rollback()
            return None

    async def send_timeout_message(
        self,
        ticket_info: Dict[str, Any],
        timeout_text: str = "抱歉，当前客服繁忙，请稍后再试或继续向我提问。"
    ) -> bool:
        """
        发送超时自动回复

        Args:
            ticket_info: 工单信息字典
            timeout_text: 超时回复文本

        Returns:
            是否发送成功
        """
        try:
            # 获取对话线程信息
            from database.models import ConversationThread

            stmt = select(ConversationThread).where(
                ConversationThread.id == ticket_info['thread_id']
            )
            result = await self.session.execute(stmt)
            thread = result.scalar_one_or_none()

            if not thread:
                logger.error(f"Thread {ticket_info['thread_id']} not found")
                return False

            # 发送超时消息
            chat_id = (
                thread.group_id
                if ticket_info['channel'] == 'group'
                else ticket_info['telegram_user_id']
            )

            sent_message = await self._send_telegram_message(
                chat_id=chat_id,
                text=timeout_text
            )

            if not sent_message:
                return False

            # 记录消息
            await self._save_message(
                thread_id=ticket_info['thread_id'],
                telegram_user_id=ticket_info['telegram_user_id'],
                message_id=sent_message['message_id'],
                message_text=timeout_text,
                is_from_bot=True,
                channel=ticket_info['channel']
            )

            logger.info(
                f"Timeout message sent for ticket {ticket_info['id']}, "
                f"message_id: {sent_message['message_id']}"
            )

            return True

        except Exception as e:
            logger.error(
                f"Failed to send timeout message for ticket {ticket_info['id']}: {e}"
            )
            return False

    async def get_conversation_history(
        self,
        thread_id: int,
        limit: int = 50
    ) -> list[Dict[str, Any]]:
        """
        获取对话历史

        Args:
            thread_id: 对话线程ID
            limit: 返回消息数量限制

        Returns:
            消息列表
        """
        try:
            from database.models import Message

            stmt = select(Message).where(
                Message.thread_id == thread_id
            ).order_by(Message.sent_at.desc()).limit(limit)

            result = await self.session.execute(stmt)
            messages = result.scalars().all()

            # 反转顺序（最早的在前）
            messages = list(reversed(messages))

            return [
                {
                    'id': msg.id,
                    'message_id': msg.message_id,
                    'message_text': msg.message_text,
                    'is_from_bot': msg.is_from_bot,
                    'is_human_takeover': msg.is_human_takeover,
                    'staff_id': msg.staff_id,
                    'sent_at': msg.sent_at.isoformat() if msg.sent_at else None,
                    'channel': msg.channel
                }
                for msg in messages
            ]

        except Exception as e:
            logger.error(f"Failed to get conversation history for thread {thread_id}: {e}")
            return []
