"""
Telegram Bot 客户端模块

基于 Telethon 实现的 Bot 客户端，支持：
- 官方 Bot Token 认证
- 事件监听（消息、成员变动）
- 消息发送（Reply Chain + @ Mention）
- 群组管理（成员列表、置顶消息）
"""

from .client import BotClient
from .handlers import EventHandler
from .sender import MessageSender
from .group_manager import GroupManager

__all__ = [
    "BotClient",
    "EventHandler",
    "MessageSender",
    "GroupManager",
]
