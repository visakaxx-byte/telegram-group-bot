"""
Member Synchronizer - 成员同步器
负责同步群组成员列表和更新成员活跃度
"""
import logging
from datetime import datetime
from typing import List, Optional, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from telethon import TelegramClient
from telethon.tl.types import User, ChannelParticipantsSearch
from telethon.tl.functions.channels import GetParticipantsRequest

from database.models import Group, GroupMember

logger = logging.getLogger(__name__)


class MemberSynchronizer:
    """成员同步器"""

    def __init__(self, db_session: AsyncSession, telegram_client: TelegramClient):
        """
        初始化成员同步器

        Args:
            db_session: 数据库会话
            telegram_client: Telegram 客户端
        """
        self.db = db_session
        self.client = telegram_client

    async def sync_all_members(self, group: Group) -> int:
        """
        同步群组的所有成员

        Args:
            group: Group 对象

        Returns:
            同步的成员数量
        """
        try:
            logger.info(f"Starting member sync for group {group.title} (ID: {group.telegram_group_id})")

            # 获取群组实体
            entity = await self.client.get_entity(group.telegram_group_id)

            # 获取所有成员
            members = []
            offset = 0
            limit = 200  # 每次获取 200 个成员

            while True:
                try:
                    participants = await self.client.get_participants(
                        entity,
                        limit=limit,
                        offset=offset
                    )

                    if not participants:
                        break

                    members.extend(participants)
                    offset += len(participants)

                    # 如果获取的成员数少于 limit，说明已经获取完毕
                    if len(participants) < limit:
                        break

                except Exception as e:
                    logger.error(f"Failed to get participants at offset {offset}: {e}")
                    break

            logger.info(f"Retrieved {len(members)} members from Telegram")

            # 同步成员到数据库
            synced_count = 0
            for member in members:
                if isinstance(member, User):
                    success = await self._sync_member(group.id, member)
                    if success:
                        synced_count += 1

            # 更新群组成员数量
            group.member_count = synced_count
            group.last_synced_at = datetime.utcnow()
            group.updated_at = datetime.utcnow()
            await self.db.commit()

            logger.info(f"Synced {synced_count} members for group {group.title}")
            return synced_count

        except Exception as e:
            logger.error(f"Failed to sync members for group {group.id}: {e}", exc_info=True)
            await self.db.rollback()
            return 0

    async def _sync_member(self, group_id: int, user: User) -> bool:
        """
        同步单个成员

        Args:
            group_id: 群组 ID
            user: Telegram User 对象

        Returns:
            是否成功
        """
        try:
            telegram_user_id = user.id
            username = user.username
            first_name = user.first_name
            last_name = user.last_name
            is_bot = user.bot if hasattr(user, 'bot') else False

            # 查询是否已存在
            stmt = select(GroupMember).where(
                GroupMember.group_id == group_id,
                GroupMember.telegram_user_id == telegram_user_id
            )
            result = await self.db.execute(stmt)
            existing_member = result.scalar_one_or_none()

            if existing_member:
                # 更新现有成员
                existing_member.username = username
                existing_member.first_name = first_name
                existing_member.last_name = last_name
                existing_member.is_bot = is_bot
                existing_member.updated_at = datetime.utcnow()
            else:
                # 创建新成员
                new_member = GroupMember(
                    group_id=group_id,
                    telegram_user_id=telegram_user_id,
                    username=username,
                    first_name=first_name,
                    last_name=last_name,
                    is_bot=is_bot,
                    joined_at=datetime.utcnow()
                )
                self.db.add(new_member)

            await self.db.commit()
            return True

        except Exception as e:
            logger.error(f"Failed to sync member {user.id}: {e}")
            await self.db.rollback()
            return False

    async def update_member_activity(
        self,
        group_id: int,
        telegram_user_id: int
    ) -> bool:
        """
        更新成员活跃度（当成员发送消息时调用）

        Args:
            group_id: 群组 ID
            telegram_user_id: Telegram 用户 ID

        Returns:
            是否成功
        """
        try:
            stmt = select(GroupMember).where(
                GroupMember.group_id == group_id,
                GroupMember.telegram_user_id == telegram_user_id
            )
            result = await self.db.execute(stmt)
            member = result.scalar_one_or_none()

            if member:
                # 更新活跃时间和消息计数
                member.last_active_at = datetime.utcnow()
                member.message_count += 1
                member.updated_at = datetime.utcnow()

                await self.db.commit()
                return True
            else:
                logger.warning(
                    f"Member not found: group_id={group_id}, "
                    f"telegram_user_id={telegram_user_id}"
                )
                return False

        except Exception as e:
            logger.error(f"Failed to update member activity: {e}")
            await self.db.rollback()
            return False

    async def get_member(
        self,
        group_id: int,
        telegram_user_id: int
    ) -> Optional[GroupMember]:
        """
        获取群组成员

        Args:
            group_id: 群组 ID
            telegram_user_id: Telegram 用户 ID

        Returns:
            GroupMember 对象，如果不存在返回 None
        """
        try:
            stmt = select(GroupMember).where(
                GroupMember.group_id == group_id,
                GroupMember.telegram_user_id == telegram_user_id
            )
            result = await self.db.execute(stmt)
            return result.scalar_one_or_none()
        except Exception as e:
            logger.error(f"Failed to get member: {e}")
            return None

    async def get_all_members(self, group_id: int) -> List[GroupMember]:
        """
        获取群组的所有成员

        Args:
            group_id: 群组 ID

        Returns:
            GroupMember 列表
        """
        try:
            stmt = select(GroupMember).where(GroupMember.group_id == group_id)
            result = await self.db.execute(stmt)
            return list(result.scalars().all())
        except Exception as e:
            logger.error(f"Failed to get all members: {e}")
            return []

    async def update_admin_status(
        self,
        group_id: int,
        telegram_user_id: int,
        is_admin: bool
    ) -> bool:
        """
        更新成员的管理员状态

        Args:
            group_id: 群组 ID
            telegram_user_id: Telegram 用户 ID
            is_admin: 是否是管理员

        Returns:
            是否成功
        """
        try:
            stmt = (
                update(GroupMember)
                .where(
                    GroupMember.group_id == group_id,
                    GroupMember.telegram_user_id == telegram_user_id
                )
                .values(is_admin=is_admin, updated_at=datetime.utcnow())
            )
            await self.db.execute(stmt)
            await self.db.commit()

            logger.info(
                f"Updated admin status for user {telegram_user_id} "
                f"in group {group_id}: {is_admin}"
            )
            return True

        except Exception as e:
            logger.error(f"Failed to update admin status: {e}")
            await self.db.rollback()
            return False

    async def remove_member(
        self,
        group_id: int,
        telegram_user_id: int
    ) -> bool:
        """
        移除成员（当成员离开群组时调用）

        Args:
            group_id: 群组 ID
            telegram_user_id: Telegram 用户 ID

        Returns:
            是否成功
        """
        try:
            stmt = select(GroupMember).where(
                GroupMember.group_id == group_id,
                GroupMember.telegram_user_id == telegram_user_id
            )
            result = await self.db.execute(stmt)
            member = result.scalar_one_or_none()

            if member:
                await self.db.delete(member)
                await self.db.commit()

                logger.info(
                    f"Removed member {telegram_user_id} from group {group_id}"
                )
                return True
            else:
                logger.warning(
                    f"Member not found for removal: group_id={group_id}, "
                    f"telegram_user_id={telegram_user_id}"
                )
                return False

        except Exception as e:
            logger.error(f"Failed to remove member: {e}")
            await self.db.rollback()
            return False

    async def get_active_members(
        self,
        group_id: int,
        days: int = 7
    ) -> List[GroupMember]:
        """
        获取活跃成员（最近 N 天有活动）

        Args:
            group_id: 群组 ID
            days: 天数

        Returns:
            活跃成员列表
        """
        try:
            from datetime import timedelta

            cutoff_date = datetime.utcnow() - timedelta(days=days)

            stmt = select(GroupMember).where(
                GroupMember.group_id == group_id,
                GroupMember.last_active_at >= cutoff_date
            ).order_by(GroupMember.last_active_at.desc())

            result = await self.db.execute(stmt)
            return list(result.scalars().all())

        except Exception as e:
            logger.error(f"Failed to get active members: {e}")
            return []

    async def get_member_stats(self, group_id: int) -> Dict[str, Any]:
        """
        获取成员统计信息

        Args:
            group_id: 群组 ID

        Returns:
            统计信息字典
        """
        try:
            stmt = select(GroupMember).where(GroupMember.group_id == group_id)
            result = await self.db.execute(stmt)
            members = list(result.scalars().all())

            total_members = len(members)
            bot_count = sum(1 for m in members if m.is_bot)
            admin_count = sum(1 for m in members if m.is_admin)
            active_count = sum(1 for m in members if m.message_count > 0)

            return {
                "total_members": total_members,
                "human_members": total_members - bot_count,
                "bot_count": bot_count,
                "admin_count": admin_count,
                "active_members": active_count,
                "inactive_members": total_members - active_count
            }

        except Exception as e:
            logger.error(f"Failed to get member stats: {e}")
            return {
                "total_members": 0,
                "human_members": 0,
                "bot_count": 0,
                "admin_count": 0,
                "active_members": 0,
                "inactive_members": 0
            }
