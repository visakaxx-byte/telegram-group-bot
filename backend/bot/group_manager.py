"""
群组管理器模块

负责：
- 获取群组成员列表
- 获取群组信息
- 置顶消息
- 管理员权限检查
- 成员权限管理
"""

import logging
from typing import Optional, List, Dict, Any
from telethon.tl.types import (
    User,
    Chat,
    Channel,
    ChatParticipant,
    ChannelParticipant,
    ChatParticipantAdmin,
    ChatParticipantCreator,
    ChannelParticipantAdmin,
    ChannelParticipantCreator,
)
from telethon.tl.functions.channels import GetParticipantsRequest
from telethon.tl.types import ChannelParticipantsSearch
from telethon.errors import ChatAdminRequiredError, UserNotParticipantError

logger = logging.getLogger(__name__)


class GroupManager:
    """群组管理器"""

    def __init__(self, bot_client):
        """
        初始化群组管理器

        Args:
            bot_client: BotClient 实例
        """
        self.bot_client = bot_client
        self.client = bot_client.client

    async def get_group_info(self, chat_id: int) -> Optional[Dict[str, Any]]:
        """
        获取群组信息

        Args:
            chat_id: 群组 ID

        Returns:
            Dict: 群组信息字典
        """
        try:
            entity = await self.client.get_entity(chat_id)

            if isinstance(entity, Channel):
                # 超级群组或频道
                info = {
                    "id": entity.id,
                    "title": entity.title,
                    "username": entity.username,
                    "type": "supergroup" if entity.megagroup else "channel",
                    "members_count": getattr(entity, "participants_count", None),
                    "description": getattr(entity, "about", None),
                    "is_verified": getattr(entity, "verified", False),
                    "is_restricted": getattr(entity, "restricted", False),
                }
            elif isinstance(entity, Chat):
                # 普通群组
                info = {
                    "id": entity.id,
                    "title": entity.title,
                    "type": "group",
                    "members_count": getattr(entity, "participants_count", None),
                    "is_creator": getattr(entity, "creator", False),
                }
            else:
                logger.warning(f"Entity {chat_id} is not a group/channel")
                return None

            logger.info(f"Got group info for {info['title']} (ID: {chat_id})")
            return info

        except Exception as e:
            logger.error(f"Failed to get group info for {chat_id}: {e}", exc_info=True)
            return None

    async def get_members(
        self,
        chat_id: int,
        limit: int = 100,
        search: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        获取群组成员列表

        Args:
            chat_id: 群组 ID
            limit: 返回成员数量限制
            search: 搜索关键词（用户名/姓名）

        Returns:
            List[Dict]: 成员信息列表
        """
        try:
            entity = await self.client.get_entity(chat_id)
            members = []

            if isinstance(entity, Channel):
                # 超级群组 - 使用 GetParticipantsRequest
                participants = await self.client(
                    GetParticipantsRequest(
                        channel=entity,
                        filter=ChannelParticipantsSearch(search or ""),
                        offset=0,
                        limit=limit,
                        hash=0,
                    )
                )

                for participant in participants.users:
                    member_info = self._extract_user_info(participant)
                    members.append(member_info)

            elif isinstance(entity, Chat):
                # 普通群组 - 使用 get_participants
                async for user in self.client.iter_participants(entity, limit=limit):
                    member_info = self._extract_user_info(user)
                    members.append(member_info)

            logger.info(f"Got {len(members)} members from group {chat_id}")
            return members

        except Exception as e:
            logger.error(f"Failed to get members for {chat_id}: {e}", exc_info=True)
            return []

    async def get_member_info(
        self,
        chat_id: int,
        user_id: int,
    ) -> Optional[Dict[str, Any]]:
        """
        获取特定成员信息

        Args:
            chat_id: 群组 ID
            user_id: 用户 ID

        Returns:
            Dict: 成员信息
        """
        try:
            # 获取用户实体
            user = await self.client.get_entity(user_id)
            member_info = self._extract_user_info(user)

            # 获取成员在群组中的权限
            try:
                participant = await self.client.get_permissions(chat_id, user_id)
                member_info["is_admin"] = participant.is_admin
                member_info["is_creator"] = participant.is_creator
                member_info["can_post_messages"] = participant.post_messages
                member_info["can_edit_messages"] = participant.edit_messages
                member_info["can_delete_messages"] = participant.delete_messages
                member_info["can_ban_users"] = participant.ban_users
                member_info["can_invite_users"] = participant.invite_users
                member_info["can_pin_messages"] = participant.pin_messages
            except Exception as e:
                logger.warning(f"Failed to get permissions for user {user_id}: {e}")

            return member_info

        except UserNotParticipantError:
            logger.warning(f"User {user_id} is not a member of group {chat_id}")
            return None
        except Exception as e:
            logger.error(
                f"Failed to get member info for user {user_id} in group {chat_id}: {e}",
                exc_info=True,
            )
            return None

    async def pin_message(
        self,
        chat_id: int,
        message_id: int,
        notify: bool = False,
    ) -> bool:
        """
        置顶消息

        Args:
            chat_id: 群组 ID
            message_id: 消息 ID
            notify: 是否通知所有成员

        Returns:
            bool: 是否置顶成功
        """
        try:
            await self.client.pin_message(
                chat_id,
                message_id,
                notify=notify,
            )

            logger.info(f"Pinned message {message_id} in group {chat_id}")
            return True

        except ChatAdminRequiredError:
            logger.error(f"Bot is not admin in group {chat_id}, cannot pin message")
            return False
        except Exception as e:
            logger.error(
                f"Failed to pin message {message_id} in group {chat_id}: {e}",
                exc_info=True,
            )
            return False

    async def unpin_message(
        self,
        chat_id: int,
        message_id: Optional[int] = None,
    ) -> bool:
        """
        取消置顶消息

        Args:
            chat_id: 群组 ID
            message_id: 消息 ID（None 表示取消所有置顶）

        Returns:
            bool: 是否取消成功
        """
        try:
            await self.client.unpin_message(chat_id, message_id)

            logger.info(
                f"Unpinned message {message_id or 'all'} in group {chat_id}"
            )
            return True

        except ChatAdminRequiredError:
            logger.error(f"Bot is not admin in group {chat_id}, cannot unpin message")
            return False
        except Exception as e:
            logger.error(
                f"Failed to unpin message in group {chat_id}: {e}",
                exc_info=True,
            )
            return False

    async def is_bot_admin(self, chat_id: int) -> bool:
        """
        检查 Bot 是否是群组管理员

        Args:
            chat_id: 群组 ID

        Returns:
            bool: 是否是管理员
        """
        try:
            permissions = await self.client.get_permissions(
                chat_id,
                self.bot_client.bot_id,
            )
            return permissions.is_admin

        except Exception as e:
            logger.error(f"Failed to check admin status in group {chat_id}: {e}")
            return False

    async def get_admins(self, chat_id: int) -> List[Dict[str, Any]]:
        """
        获取群组管理员列表

        Args:
            chat_id: 群组 ID

        Returns:
            List[Dict]: 管理员信息列表
        """
        try:
            entity = await self.client.get_entity(chat_id)
            admins = []

            async for user in self.client.iter_participants(
                entity,
                filter=ChannelParticipantsSearch(""),
            ):
                permissions = await self.client.get_permissions(chat_id, user.id)
                if permissions.is_admin or permissions.is_creator:
                    admin_info = self._extract_user_info(user)
                    admin_info["is_creator"] = permissions.is_creator
                    admin_info["admin_rights"] = {
                        "can_change_info": permissions.change_info,
                        "can_post_messages": permissions.post_messages,
                        "can_edit_messages": permissions.edit_messages,
                        "can_delete_messages": permissions.delete_messages,
                        "can_ban_users": permissions.ban_users,
                        "can_invite_users": permissions.invite_users,
                        "can_pin_messages": permissions.pin_messages,
                        "can_add_admins": permissions.add_admins,
                    }
                    admins.append(admin_info)

            logger.info(f"Got {len(admins)} admins from group {chat_id}")
            return admins

        except Exception as e:
            logger.error(f"Failed to get admins for {chat_id}: {e}", exc_info=True)
            return []

    def _extract_user_info(self, user: User) -> Dict[str, Any]:
        """
        提取用户信息

        Args:
            user: User 对象

        Returns:
            Dict: 用户信息字典
        """
        return {
            "id": user.id,
            "username": user.username,
            "first_name": user.first_name or "",
            "last_name": user.last_name or "",
            "full_name": f"{user.first_name or ''} {user.last_name or ''}".strip(),
            "is_bot": user.bot,
            "is_verified": getattr(user, "verified", False),
            "is_premium": getattr(user, "premium", False),
            "phone": getattr(user, "phone", None),
        }
