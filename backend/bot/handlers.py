"""
事件处理器模块

负责处理：
- 群组消息事件
- 私聊消息事件
- 成员加入/离开事件
- 用户正在输入事件
"""

import logging
from typing import Callable, Optional, Dict, Any
from datetime import datetime
from telethon import events
from telethon.tl.types import (
    User,
    Chat,
    Channel,
    MessageEntityMention,
    MessageEntityTextUrl,
)

logger = logging.getLogger(__name__)


class EventHandler:
    """事件处理器"""

    def __init__(self, bot_client):
        """
        初始化事件处理器

        Args:
            bot_client: BotClient 实例
        """
        self.bot_client = bot_client
        self.client = bot_client.client

        # 回调函数
        self.on_group_message: Optional[Callable] = None
        self.on_private_message: Optional[Callable] = None
        self.on_member_joined: Optional[Callable] = None
        self.on_member_left: Optional[Callable] = None
        self.on_user_typing: Optional[Callable] = None

    def register_handlers(self):
        """注册所有事件处理器"""
        self.bot_client.register_message_handler(self._handle_message)
        self.bot_client.register_chat_action_handler(self._handle_chat_action)
        self.bot_client.register_user_update_handler(self._handle_user_update)
        logger.info("All event handlers registered")

    async def _handle_message(self, event: events.NewMessage.Event):
        """
        处理新消息事件

        Args:
            event: NewMessage 事件对象
        """
        try:
            message = event.message
            sender = await event.get_sender()
            chat = await event.get_chat()

            # 忽略 Bot 自己发送的消息
            if sender.id == self.bot_client.bot_id:
                return

            # 提取消息信息
            message_data = {
                "message_id": message.id,
                "text": message.text or "",
                "sender_id": sender.id,
                "sender_username": getattr(sender, "username", None),
                "sender_first_name": getattr(sender, "first_name", ""),
                "sender_last_name": getattr(sender, "last_name", ""),
                "chat_id": chat.id,
                "chat_title": getattr(chat, "title", None),
                "chat_username": getattr(chat, "username", None),
                "date": message.date,
                "is_reply": message.reply_to is not None,
                "reply_to_msg_id": message.reply_to.reply_to_msg_id if message.reply_to else None,
                "has_media": message.media is not None,
                "media_type": type(message.media).__name__ if message.media else None,
            }

            # 判断是群组消息还是私聊消息
            is_group = isinstance(chat, (Chat, Channel))

            if is_group:
                # 群组消息
                message_data["is_group"] = True
                message_data["mentioned_bot"] = self._is_bot_mentioned(message)

                logger.info(
                    f"Group message from @{message_data['sender_username']} "
                    f"in {message_data['chat_title']}: {message_data['text'][:50]}"
                )

                if self.on_group_message:
                    await self.on_group_message(message_data, event)
            else:
                # 私聊消息
                message_data["is_group"] = False

                logger.info(
                    f"Private message from @{message_data['sender_username']}: "
                    f"{message_data['text'][:50]}"
                )

                if self.on_private_message:
                    await self.on_private_message(message_data, event)

        except Exception as e:
            logger.error(f"Error handling message event: {e}", exc_info=True)

    async def _handle_chat_action(self, event: events.ChatAction.Event):
        """
        处理群组动作事件（成员加入/离开）

        Args:
            event: ChatAction 事件对象
        """
        try:
            chat = await event.get_chat()
            user = await event.get_user()

            if not user:
                return

            action_data = {
                "chat_id": chat.id,
                "chat_title": getattr(chat, "title", None),
                "user_id": user.id,
                "user_username": getattr(user, "username", None),
                "user_first_name": getattr(user, "first_name", ""),
                "user_last_name": getattr(user, "last_name", ""),
                "date": event.action_message.date if event.action_message else datetime.now(),
            }

            # 成员加入
            if event.user_joined or event.user_added:
                logger.info(
                    f"Member joined: @{action_data['user_username']} "
                    f"in {action_data['chat_title']}"
                )

                if self.on_member_joined:
                    await self.on_member_joined(action_data, event)

            # 成员离开
            elif event.user_left or event.user_kicked:
                logger.info(
                    f"Member left: @{action_data['user_username']} "
                    f"from {action_data['chat_title']}"
                )

                if self.on_member_left:
                    await self.on_member_left(action_data, event)

        except Exception as e:
            logger.error(f"Error handling chat action event: {e}", exc_info=True)

    async def _handle_user_update(self, event: events.UserUpdate.Event):
        """
        处理用户状态更新事件（正在输入）

        Args:
            event: UserUpdate 事件对象
        """
        try:
            # 只处理正在输入事件
            if not event.typing:
                return

            user_id = event.user_id
            chat_id = event.chat_id if hasattr(event, "chat_id") else user_id

            typing_data = {
                "user_id": user_id,
                "chat_id": chat_id,
                "timestamp": datetime.now(),
            }

            logger.debug(f"User {user_id} is typing in chat {chat_id}")

            if self.on_user_typing:
                await self.on_user_typing(typing_data, event)

        except Exception as e:
            logger.error(f"Error handling user update event: {e}", exc_info=True)

    def _is_bot_mentioned(self, message) -> bool:
        """
        检查消息是否提及了 Bot

        Args:
            message: Message 对象

        Returns:
            bool: 是否提及 Bot
        """
        if not message.text:
            return False

        # 检查 @username 提及
        if self.bot_client.bot_username:
            if f"@{self.bot_client.bot_username}" in message.text:
                return True

        # 检查消息实体中的提及
        if message.entities:
            for entity in message.entities:
                if isinstance(entity, MessageEntityMention):
                    mention_text = message.text[
                        entity.offset : entity.offset + entity.length
                    ]
                    if mention_text == f"@{self.bot_client.bot_username}":
                        return True

        return False

    def set_group_message_callback(self, callback: Callable):
        """设置群组消息回调"""
        self.on_group_message = callback

    def set_private_message_callback(self, callback: Callable):
        """设置私聊消息回调"""
        self.on_private_message = callback

    def set_member_joined_callback(self, callback: Callable):
        """设置成员加入回调"""
        self.on_member_joined = callback

    def set_member_left_callback(self, callback: Callable):
        """设置成员离开回调"""
        self.on_member_left = callback

    def set_user_typing_callback(self, callback: Callable):
        """设置用户正在输入回调"""
        self.on_user_typing = callback
