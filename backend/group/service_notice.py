"""
Service Notice Manager - 服务通知管理
负责发送和置顶服务说明消息
"""
import logging
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from telethon import TelegramClient
from telethon.tl.types import Message

from database.models import Group

logger = logging.getLogger(__name__)


# 服务说明消息模板
SERVICE_NOTICE_TEMPLATE = """📌 **客服服务指南**

🤖 **AI 客服**：24小时在线
👨‍💼 **人工客服**：周一至周五 9:00-18:00

**需要人工服务？**
• 在群内 @bot 输入 "人工客服"
• 或私聊 @bot 输入 "人工客服"

有问题随时提问，我会尽力帮助您！"""


class ServiceNoticeManager:
    """服务通知管理器"""

    def __init__(self, db_session: AsyncSession, telegram_client: TelegramClient):
        """
        初始化服务通知管理器

        Args:
            db_session: 数据库会话
            telegram_client: Telegram 客户端
        """
        self.db = db_session
        self.client = telegram_client

    async def send_service_notice(
        self,
        group: Group,
        custom_message: Optional[str] = None
    ) -> Optional[int]:
        """
        发送服务说明消息

        Args:
            group: Group 对象
            custom_message: 自定义消息内容（可选，默认使用模板）

        Returns:
            消息 ID，如果失败返回 None
        """
        try:
            # 使用自定义消息或默认模板
            message_text = custom_message or SERVICE_NOTICE_TEMPLATE

            # 发送消息
            entity = await self.client.get_entity(group.telegram_group_id)
            message: Message = await self.client.send_message(
                entity,
                message_text,
                parse_mode='markdown'
            )

            logger.info(
                f"Sent service notice to group {group.title} "
                f"(message_id: {message.id})"
            )

            # 更新数据库中的消息 ID
            group.service_notice_message_id = message.id
            await self.db.commit()

            return message.id

        except Exception as e:
            logger.error(
                f"Failed to send service notice to group {group.id}: {e}",
                exc_info=True
            )
            await self.db.rollback()
            return None

    async def pin_service_notice(
        self,
        group: Group,
        message_id: Optional[int] = None,
        notify: bool = False
    ) -> bool:
        """
        置顶服务说明消息

        Args:
            group: Group 对象
            message_id: 消息 ID（可选，默认使用数据库中保存的 ID）
            notify: 是否通知群成员（默认 False，静默置顶）

        Returns:
            是否成功
        """
        try:
            # 使用提供的 message_id 或数据库中保存的 ID
            msg_id = message_id or group.service_notice_message_id

            if not msg_id:
                logger.error(f"No service notice message ID for group {group.id}")
                return False

            # 获取群组实体
            entity = await self.client.get_entity(group.telegram_group_id)

            # 置顶消息
            await self.client.pin_message(
                entity,
                msg_id,
                notify=notify
            )

            logger.info(
                f"Pinned service notice (message_id: {msg_id}) "
                f"in group {group.title}"
            )

            return True

        except Exception as e:
            logger.error(
                f"Failed to pin service notice in group {group.id}: {e}",
                exc_info=True
            )
            return False

    async def send_and_pin_service_notice(
        self,
        group: Group,
        custom_message: Optional[str] = None,
        notify: bool = False
    ) -> bool:
        """
        发送并置顶服务说明消息（组合操作）

        Args:
            group: Group 对象
            custom_message: 自定义消息内容（可选）
            notify: 是否通知群成员（默认 False）

        Returns:
            是否成功
        """
        try:
            # 发送消息
            message_id = await self.send_service_notice(group, custom_message)

            if not message_id:
                logger.error(f"Failed to send service notice to group {group.id}")
                return False

            # 置顶消息
            success = await self.pin_service_notice(group, message_id, notify)

            if success:
                logger.info(
                    f"Successfully sent and pinned service notice "
                    f"in group {group.title}"
                )
            else:
                logger.warning(
                    f"Sent service notice but failed to pin "
                    f"in group {group.title}"
                )

            return success

        except Exception as e:
            logger.error(
                f"Failed to send and pin service notice in group {group.id}: {e}",
                exc_info=True
            )
            return False

    async def unpin_service_notice(self, group: Group) -> bool:
        """
        取消置顶服务说明消息

        Args:
            group: Group 对象

        Returns:
            是否成功
        """
        try:
            if not group.service_notice_message_id:
                logger.warning(f"No service notice message to unpin for group {group.id}")
                return False

            # 获取群组实体
            entity = await self.client.get_entity(group.telegram_group_id)

            # 取消置顶
            await self.client.unpin_message(
                entity,
                group.service_notice_message_id
            )

            logger.info(
                f"Unpinned service notice (message_id: {group.service_notice_message_id}) "
                f"in group {group.title}"
            )

            return True

        except Exception as e:
            logger.error(
                f"Failed to unpin service notice in group {group.id}: {e}",
                exc_info=True
            )
            return False

    async def update_service_notice(
        self,
        group: Group,
        new_message: str,
        pin: bool = True,
        notify: bool = False
    ) -> bool:
        """
        更新服务说明消息（删除旧消息，发送新消息）

        Args:
            group: Group 对象
            new_message: 新的消息内容
            pin: 是否置顶新消息（默认 True）
            notify: 是否通知群成员（默认 False）

        Returns:
            是否成功
        """
        try:
            # 删除旧消息（如果存在）
            if group.service_notice_message_id:
                try:
                    entity = await self.client.get_entity(group.telegram_group_id)
                    await self.client.delete_messages(
                        entity,
                        [group.service_notice_message_id]
                    )
                    logger.info(
                        f"Deleted old service notice (message_id: {group.service_notice_message_id}) "
                        f"in group {group.title}"
                    )
                except Exception as e:
                    logger.warning(f"Failed to delete old service notice: {e}")

            # 发送新消息
            if pin:
                success = await self.send_and_pin_service_notice(
                    group,
                    new_message,
                    notify
                )
            else:
                message_id = await self.send_service_notice(group, new_message)
                success = message_id is not None

            return success

        except Exception as e:
            logger.error(
                f"Failed to update service notice in group {group.id}: {e}",
                exc_info=True
            )
            return False

    def get_service_notice_template(self) -> str:
        """
        获取默认服务说明消息模板

        Returns:
            消息模板字符串
        """
        return SERVICE_NOTICE_TEMPLATE

    def customize_service_notice(
        self,
        ai_hours: str = "24小时在线",
        human_hours: str = "周一至周五 9:00-18:00",
        request_methods: Optional[list] = None
    ) -> str:
        """
        自定义服务说明消息

        Args:
            ai_hours: AI 客服工作时间
            human_hours: 人工客服工作时间
            request_methods: 请求人工服务的方法列表

        Returns:
            自定义消息字符串
        """
        if request_methods is None:
            request_methods = [
                '在群内 @bot 输入 "人工客服"',
                '或私聊 @bot 输入 "人工客服"'
            ]

        methods_text = "\n".join([f"• {method}" for method in request_methods])

        return f"""📌 **客服服务指南**

🤖 **AI 客服**：{ai_hours}
👨‍💼 **人工客服**：{human_hours}

**需要人工服务？**
{methods_text}

有问题随时提问，我会尽力帮助您！"""
