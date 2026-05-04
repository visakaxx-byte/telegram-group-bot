"""
Bot 客户端核心模块

负责：
- Telethon 客户端初始化
- Bot Token 认证
- 连接管理
- 事件注册
"""

import asyncio
import logging
from typing import Optional, Callable, Dict, Any
from telethon import TelegramClient, events
from telethon.tl.types import User, Chat, Channel

logger = logging.getLogger(__name__)


class BotClient:
    """Telegram Bot 客户端"""

    def __init__(
        self,
        bot_token: str,
        api_id: int,
        api_hash: str,
        session_name: str = "bot_session",
    ):
        """
        初始化 Bot 客户端

        Args:
            bot_token: Telegram Bot Token (从 @BotFather 获取)
            api_id: Telegram API ID
            api_hash: Telegram API Hash
            session_name: Session 文件名
        """
        self.bot_token = bot_token
        self.api_id = api_id
        self.api_hash = api_hash
        self.session_name = session_name

        # 创建 Telethon 客户端
        self.client = TelegramClient(
            session_name,
            api_id,
            api_hash,
            device_model="Telegram Group Bot",
            system_version="1.0",
            app_version="1.0.0",
        )

        # Bot 信息
        self.bot_user: Optional[User] = None
        self.bot_id: Optional[int] = None
        self.bot_username: Optional[str] = None

        # 事件处理器
        self._event_handlers: Dict[str, list] = {
            "message": [],
            "chat_action": [],
            "user_update": [],
        }

        # 运行状态
        self._running = False

    async def start(self) -> bool:
        """
        启动 Bot 客户端

        Returns:
            bool: 启动是否成功
        """
        try:
            logger.info("Starting Bot client...")

            # 使用 Bot Token 登录
            await self.client.start(bot_token=self.bot_token)

            # 获取 Bot 信息
            self.bot_user = await self.client.get_me()
            self.bot_id = self.bot_user.id
            self.bot_username = self.bot_user.username

            logger.info(
                f"Bot started successfully: @{self.bot_username} (ID: {self.bot_id})"
            )

            self._running = True
            return True

        except Exception as e:
            logger.error(f"Failed to start Bot client: {e}", exc_info=True)
            return False

    async def stop(self):
        """停止 Bot 客户端"""
        try:
            logger.info("Stopping Bot client...")
            self._running = False
            await self.client.disconnect()
            logger.info("Bot client stopped")
        except Exception as e:
            logger.error(f"Error stopping Bot client: {e}", exc_info=True)

    def is_running(self) -> bool:
        """检查 Bot 是否运行中"""
        return self._running and self.client.is_connected()

    async def get_bot_info(self) -> Dict[str, Any]:
        """
        获取 Bot 信息

        Returns:
            Dict: Bot 信息字典
        """
        if not self.bot_user:
            return {}

        return {
            "id": self.bot_id,
            "username": self.bot_username,
            "first_name": self.bot_user.first_name,
            "is_bot": self.bot_user.bot,
            "is_verified": getattr(self.bot_user, "verified", False),
        }

    def register_message_handler(self, handler: Callable):
        """
        注册消息事件处理器

        Args:
            handler: 异步处理函数 async def handler(event)
        """
        self._event_handlers["message"].append(handler)
        self.client.add_event_handler(
            handler,
            events.NewMessage(incoming=True),
        )
        logger.info(f"Registered message handler: {handler.__name__}")

    def register_chat_action_handler(self, handler: Callable):
        """
        注册群组动作事件处理器（成员加入/离开）

        Args:
            handler: 异步处理函数 async def handler(event)
        """
        self._event_handlers["chat_action"].append(handler)
        self.client.add_event_handler(
            handler,
            events.ChatAction(),
        )
        logger.info(f"Registered chat action handler: {handler.__name__}")

    def register_user_update_handler(self, handler: Callable):
        """
        注册用户状态更新处理器（正在输入等）

        Args:
            handler: 异步处理函数 async def handler(event)
        """
        self._event_handlers["user_update"].append(handler)
        self.client.add_event_handler(
            handler,
            events.UserUpdate(),
        )
        logger.info(f"Registered user update handler: {handler.__name__}")

    async def get_entity(self, entity_id):
        """
        获取实体信息（用户/群组/频道）

        Args:
            entity_id: 实体 ID 或 username

        Returns:
            User/Chat/Channel 对象
        """
        try:
            return await self.client.get_entity(entity_id)
        except Exception as e:
            logger.error(f"Failed to get entity {entity_id}: {e}")
            return None

    async def run_until_disconnected(self):
        """保持 Bot 运行直到断开连接"""
        try:
            logger.info("Bot is now running. Press Ctrl+C to stop.")
            await self.client.run_until_disconnected()
        except KeyboardInterrupt:
            logger.info("Received stop signal")
        finally:
            await self.stop()

    async def __aenter__(self):
        """异步上下文管理器入口"""
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """异步上下文管理器退出"""
        await self.stop()
