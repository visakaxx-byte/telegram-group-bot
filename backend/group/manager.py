"""
Group Manager - 群组管理器
负责群组信息的同步和管理
"""
import logging
from datetime import datetime
from typing import Optional, Dict, Any, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from telethon import TelegramClient
from telethon.tl.types import Chat, Channel, User

from database.models import Group, GroupMember

logger = logging.getLogger(__name__)


class GroupManager:
    """群组管理器"""

    def __init__(self, db_session: AsyncSession, telegram_client: TelegramClient):
        """
        初始化群组管理器

        Args:
            db_session: 数据库会话
            telegram_client: Telegram 客户端
        """
        self.db = db_session
        self.client = telegram_client

    async def sync_group_info(self, telegram_group_id: int) -> Optional[Group]:
        """
        同步群组信息（当 Bot 加入群组时调用）

        Args:
            telegram_group_id: Telegram 群组 ID

        Returns:
            Group 对象，如果失败返回 None
        """
        try:
            # 获取群组实体
            entity = await self.client.get_entity(telegram_group_id)

            # 检查是否是群组或频道
            if not isinstance(entity, (Chat, Channel)):
                logger.error(f"Entity {telegram_group_id} is not a group or channel")
                return None

            # 获取群组标题
            title = getattr(entity, 'title', 'Unknown Group')
            username = getattr(entity, 'username', None)

            # 检查 Bot 是否是管理员
            bot_is_admin = False
            if isinstance(entity, Channel):
                try:
                    me = await self.client.get_me()
                    participant = await self.client.get_permissions(entity, me)
                    bot_is_admin = participant.is_admin
                except Exception as e:
                    logger.warning(f"Failed to check admin status: {e}")

            # 获取成员数量
            member_count = 0
            if isinstance(entity, Channel):
                member_count = getattr(entity, 'participants_count', 0)
            elif isinstance(entity, Chat):
                member_count = getattr(entity, 'participants_count', 0)

            # 查询数据库中是否已存在该群组
            stmt = select(Group).where(Group.telegram_group_id == telegram_group_id)
            result = await self.db.execute(stmt)
            existing_group = result.scalar_one_or_none()

            if existing_group:
                # 更新现有群组
                existing_group.title = title
                existing_group.username = username
                existing_group.member_count = member_count
                existing_group.bot_is_admin = bot_is_admin
                existing_group.last_synced_at = datetime.utcnow()
                existing_group.updated_at = datetime.utcnow()

                await self.db.commit()
                await self.db.refresh(existing_group)

                logger.info(f"Updated group: {title} (ID: {telegram_group_id})")
                return existing_group
            else:
                # 创建新群组
                new_group = Group(
                    telegram_group_id=telegram_group_id,
                    title=title,
                    username=username,
                    member_count=member_count,
                    bot_is_admin=bot_is_admin,
                    status="active",
                    last_synced_at=datetime.utcnow()
                )

                self.db.add(new_group)
                await self.db.commit()
                await self.db.refresh(new_group)

                logger.info(f"Created new group: {title} (ID: {telegram_group_id})")
                return new_group

        except Exception as e:
            logger.error(f"Failed to sync group info for {telegram_group_id}: {e}", exc_info=True)
            await self.db.rollback()
            return None

    async def get_group_by_telegram_id(self, telegram_group_id: int) -> Optional[Group]:
        """
        根据 Telegram 群组 ID 获取群组

        Args:
            telegram_group_id: Telegram 群组 ID

        Returns:
            Group 对象，如果不存在返回 None
        """
        try:
            stmt = select(Group).where(Group.telegram_group_id == telegram_group_id)
            result = await self.db.execute(stmt)
            return result.scalar_one_or_none()
        except Exception as e:
            logger.error(f"Failed to get group {telegram_group_id}: {e}")
            return None

    async def get_group_by_id(self, group_id: int) -> Optional[Group]:
        """
        根据数据库 ID 获取群组

        Args:
            group_id: 数据库群组 ID

        Returns:
            Group 对象，如果不存在返回 None
        """
        try:
            stmt = select(Group).where(Group.id == group_id)
            result = await self.db.execute(stmt)
            return result.scalar_one_or_none()
        except Exception as e:
            logger.error(f"Failed to get group by id {group_id}: {e}")
            return None

    async def update_group_status(self, group_id: int, status: str) -> bool:
        """
        更新群组状态

        Args:
            group_id: 群组 ID
            status: 新状态 (active/inactive/archived)

        Returns:
            是否成功
        """
        try:
            stmt = (
                update(Group)
                .where(Group.id == group_id)
                .values(status=status, updated_at=datetime.utcnow())
            )
            await self.db.execute(stmt)
            await self.db.commit()

            logger.info(f"Updated group {group_id} status to {status}")
            return True
        except Exception as e:
            logger.error(f"Failed to update group status: {e}")
            await self.db.rollback()
            return False

    async def update_service_notice_message_id(
        self,
        group_id: int,
        message_id: int
    ) -> bool:
        """
        更新群组的服务说明消息 ID

        Args:
            group_id: 群组 ID
            message_id: 消息 ID

        Returns:
            是否成功
        """
        try:
            stmt = (
                update(Group)
                .where(Group.id == group_id)
                .values(
                    service_notice_message_id=message_id,
                    updated_at=datetime.utcnow()
                )
            )
            await self.db.execute(stmt)
            await self.db.commit()

            logger.info(f"Updated service notice message ID for group {group_id}: {message_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to update service notice message ID: {e}")
            await self.db.rollback()
            return False

    async def list_groups(
        self,
        status: Optional[str] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[Group]:
        """
        获取群组列表

        Args:
            status: 筛选状态
            limit: 返回数量限制
            offset: 偏移量

        Returns:
            群组列表
        """
        try:
            stmt = select(Group)

            if status:
                stmt = stmt.where(Group.status == status)

            stmt = stmt.limit(limit).offset(offset).order_by(Group.created_at.desc())

            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except Exception as e:
            logger.error(f"Failed to list groups: {e}")
            return []

    async def get_group_stats(self, group_id: int) -> Dict[str, Any]:
        """
        获取群组统计信息

        Args:
            group_id: 群组 ID

        Returns:
            统计信息字典
        """
        try:
            group = await self.get_group_by_id(group_id)
            if not group:
                return {}

            # 获取成员数量
            stmt = select(GroupMember).where(GroupMember.group_id == group_id)
            result = await self.db.execute(stmt)
            members = list(result.scalars().all())

            # 统计活跃成员（最近有消息的）
            active_members = [m for m in members if m.last_active_at is not None]

            return {
                "group_id": group_id,
                "title": group.title,
                "total_members": len(members),
                "active_members": len(active_members),
                "bot_is_admin": group.bot_is_admin,
                "status": group.status,
                "last_synced_at": group.last_synced_at.isoformat() if group.last_synced_at else None,
            }
        except Exception as e:
            logger.error(f"Failed to get group stats: {e}")
            return {}
