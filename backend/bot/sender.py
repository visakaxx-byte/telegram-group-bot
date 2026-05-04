"""
消息发送器模块

负责：
- 发送文本消息
- Reply Chain（回复链）
- @ Mention（提及用户）
- 发送媒体消息
- 消息编辑/删除
"""

import logging
from typing import Optional, Union, List
from telethon.tl.types import (
    InputMediaPhoto,
    InputMediaDocument,
    MessageMediaPhoto,
    MessageMediaDocument,
)
from telethon.tl.custom import Message

logger = logging.getLogger(__name__)


class MessageSender:
    """消息发送器"""

    def __init__(self, bot_client):
        """
        初始化消息发送器

        Args:
            bot_client: BotClient 实例
        """
        self.bot_client = bot_client
        self.client = bot_client.client

    async def send_text(
        self,
        chat_id: Union[int, str],
        text: str,
        reply_to: Optional[int] = None,
        mention_user_id: Optional[int] = None,
        mention_username: Optional[str] = None,
        parse_mode: str = "markdown",
    ) -> Optional[Message]:
        """
        发送文本消息

        Args:
            chat_id: 目标聊天 ID 或 username
            text: 消息文本
            reply_to: 回复的消息 ID（Reply Chain）
            mention_user_id: 要提及的用户 ID
            mention_username: 要提及的用户名
            parse_mode: 解析模式 (markdown/html/None)

        Returns:
            Message: 发送的消息对象
        """
        try:
            # 构建消息文本（添加 @ Mention）
            message_text = text
            if mention_username:
                message_text = f"@{mention_username} {text}"
            elif mention_user_id:
                # 如果只有 user_id，尝试获取 username
                try:
                    user = await self.client.get_entity(mention_user_id)
                    if hasattr(user, "username") and user.username:
                        message_text = f"@{user.username} {text}"
                except Exception as e:
                    logger.warning(f"Failed to get username for user {mention_user_id}: {e}")

            # 发送消息
            message = await self.client.send_message(
                chat_id,
                message_text,
                reply_to=reply_to,
                parse_mode=parse_mode,
            )

            logger.info(
                f"Sent message to {chat_id}"
                + (f" (reply to {reply_to})" if reply_to else "")
                + f": {text[:50]}"
            )

            return message

        except Exception as e:
            logger.error(f"Failed to send message to {chat_id}: {e}", exc_info=True)
            return None

    async def send_reply(
        self,
        chat_id: Union[int, str],
        reply_to_msg_id: int,
        text: str,
        mention_user_id: Optional[int] = None,
        mention_username: Optional[str] = None,
    ) -> Optional[Message]:
        """
        发送回复消息（Reply Chain）

        Args:
            chat_id: 目标聊天 ID
            reply_to_msg_id: 要回复的消息 ID
            text: 回复文本
            mention_user_id: 要提及的用户 ID
            mention_username: 要提及的用户名

        Returns:
            Message: 发送的消息对象
        """
        return await self.send_text(
            chat_id=chat_id,
            text=text,
            reply_to=reply_to_msg_id,
            mention_user_id=mention_user_id,
            mention_username=mention_username,
        )

    async def send_photo(
        self,
        chat_id: Union[int, str],
        photo_path: str,
        caption: Optional[str] = None,
        reply_to: Optional[int] = None,
    ) -> Optional[Message]:
        """
        发送图片消息

        Args:
            chat_id: 目标聊天 ID
            photo_path: 图片文件路径
            caption: 图片说明文字
            reply_to: 回复的消息 ID

        Returns:
            Message: 发送的消息对象
        """
        try:
            message = await self.client.send_file(
                chat_id,
                photo_path,
                caption=caption,
                reply_to=reply_to,
            )

            logger.info(f"Sent photo to {chat_id}: {photo_path}")
            return message

        except Exception as e:
            logger.error(f"Failed to send photo to {chat_id}: {e}", exc_info=True)
            return None

    async def send_document(
        self,
        chat_id: Union[int, str],
        document_path: str,
        caption: Optional[str] = None,
        reply_to: Optional[int] = None,
    ) -> Optional[Message]:
        """
        发送文档消息

        Args:
            chat_id: 目标聊天 ID
            document_path: 文档文件路径
            caption: 文档说明文字
            reply_to: 回复的消息 ID

        Returns:
            Message: 发送的消息对象
        """
        try:
            message = await self.client.send_file(
                chat_id,
                document_path,
                caption=caption,
                reply_to=reply_to,
                force_document=True,
            )

            logger.info(f"Sent document to {chat_id}: {document_path}")
            return message

        except Exception as e:
            logger.error(f"Failed to send document to {chat_id}: {e}", exc_info=True)
            return None

    async def edit_message(
        self,
        chat_id: Union[int, str],
        message_id: int,
        new_text: str,
        parse_mode: str = "markdown",
    ) -> bool:
        """
        编辑消息

        Args:
            chat_id: 聊天 ID
            message_id: 消息 ID
            new_text: 新的消息文本
            parse_mode: 解析模式

        Returns:
            bool: 是否编辑成功
        """
        try:
            await self.client.edit_message(
                chat_id,
                message_id,
                new_text,
                parse_mode=parse_mode,
            )

            logger.info(f"Edited message {message_id} in {chat_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to edit message {message_id}: {e}", exc_info=True)
            return False

    async def delete_message(
        self,
        chat_id: Union[int, str],
        message_id: int,
    ) -> bool:
        """
        删除消息

        Args:
            chat_id: 聊天 ID
            message_id: 消息 ID

        Returns:
            bool: 是否删除成功
        """
        try:
            await self.client.delete_messages(chat_id, [message_id])
            logger.info(f"Deleted message {message_id} from {chat_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to delete message {message_id}: {e}", exc_info=True)
            return False

    async def forward_message(
        self,
        from_chat_id: Union[int, str],
        to_chat_id: Union[int, str],
        message_id: int,
    ) -> Optional[Message]:
        """
        转发消息

        Args:
            from_chat_id: 源聊天 ID
            to_chat_id: 目标聊天 ID
            message_id: 要转发的消息 ID

        Returns:
            Message: 转发后的消息对象
        """
        try:
            message = await self.client.forward_messages(
                to_chat_id,
                message_id,
                from_chat_id,
            )

            logger.info(f"Forwarded message {message_id} from {from_chat_id} to {to_chat_id}")
            return message

        except Exception as e:
            logger.error(f"Failed to forward message {message_id}: {e}", exc_info=True)
            return None

    async def send_typing_action(self, chat_id: Union[int, str]):
        """
        发送"正在输入"状态

        Args:
            chat_id: 聊天 ID
        """
        try:
            await self.client.send_read_acknowledge(chat_id)
            async with self.client.action(chat_id, "typing"):
                pass
        except Exception as e:
            logger.error(f"Failed to send typing action to {chat_id}: {e}")
