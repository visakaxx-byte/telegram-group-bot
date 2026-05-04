"""
上下文追踪模块
追踪对话上下文和回复链
"""

from typing import Optional, List, Dict, Any
from datetime import datetime


class ContextTracker:
    """对话上下文追踪器"""

    def __init__(self, db_pool):
        """
        初始化上下文追踪器

        Args:
            db_pool: 数据库连接池
        """
        self.db = db_pool

    async def get_reply_chain(
        self,
        message_id: int,
        group_id: Optional[int] = None,
        telegram_user_id: Optional[int] = None,
        max_depth: int = 10
    ) -> List[Dict[str, Any]]:
        """
        获取回复链（通过 reply_to_message_id 追踪）

        Args:
            message_id: 当前消息ID
            group_id: 群组ID（群组消息）
            telegram_user_id: 用户ID（私聊消息）
            max_depth: 最大追踪深度

        Returns:
            List[Dict]: 回复链消息列表（从最早到最新）
        """
        chain = []
        current_message_id = message_id
        depth = 0

        while current_message_id and depth < max_depth:
            # 查询当前消息
            if group_id:
                message = await self._get_group_message(group_id, current_message_id)
            elif telegram_user_id:
                message = await self._get_private_message(telegram_user_id, current_message_id)
            else:
                break

            if not message:
                break

            chain.insert(0, message)  # 插入到开头，保持时间顺序

            # 继续追踪上一条消息
            current_message_id = message.get('reply_to_message_id')
            depth += 1

        return chain

    async def get_conversation_context(
        self,
        telegram_user_id: int,
        group_id: Optional[int] = None,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """
        获取对话上下文（最近N条消息）

        Args:
            telegram_user_id: 用户ID
            group_id: 群组ID（可选，群组消息）
            limit: 返回消息数量

        Returns:
            List[Dict]: 消息列表（按时间升序）
        """
        if group_id:
            # 群组消息
            query = """
                SELECT
                    id, message_id, telegram_user_id, content,
                    reply_to_message_id, message_type,
                    is_bot_message, is_human_reply, sent_at
                FROM group_messages
                WHERE group_id = $1 AND telegram_user_id = $2
                ORDER BY sent_at DESC
                LIMIT $3
            """
            messages = await self.db.fetch(query, group_id, telegram_user_id, limit)
        else:
            # 私聊消息
            query = """
                SELECT
                    id, message_id, telegram_user_id, content,
                    reply_to_message_id, message_type, direction,
                    is_bot_message, is_human_reply, sent_at
                FROM private_messages
                WHERE telegram_user_id = $1
                ORDER BY sent_at DESC
                LIMIT $2
            """
            messages = await self.db.fetch(query, telegram_user_id, limit)

        # 转换为字典列表并反转顺序（最早的在前）
        return [dict(msg) for msg in reversed(messages)]

    async def get_full_conversation_history(
        self,
        telegram_user_id: int,
        group_id: Optional[int] = None,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """
        获取完整对话历史（群组 + 私聊合并）

        Args:
            telegram_user_id: 用户ID
            group_id: 群组ID（可选）
            limit: 返回消息数量

        Returns:
            List[Dict]: 合并后的消息列表（按时间升序）
        """
        messages = []

        # 获取群组消息
        if group_id:
            group_query = """
                SELECT
                    id, message_id, telegram_user_id, content,
                    reply_to_message_id, message_type,
                    is_bot_message, is_human_reply, sent_at,
                    'group' as channel
                FROM group_messages
                WHERE group_id = $1 AND telegram_user_id = $2
                ORDER BY sent_at DESC
                LIMIT $3
            """
            group_messages = await self.db.fetch(group_query, group_id, telegram_user_id, limit)
            messages.extend([dict(msg) for msg in group_messages])

        # 获取私聊消息
        private_query = """
            SELECT
                id, message_id, telegram_user_id, content,
                reply_to_message_id, message_type, direction,
                is_bot_message, is_human_reply, sent_at,
                'private' as channel
            FROM private_messages
            WHERE telegram_user_id = $1
            ORDER BY sent_at DESC
            LIMIT $2
        """
        private_messages = await self.db.fetch(private_query, telegram_user_id, limit)
        messages.extend([dict(msg) for msg in private_messages])

        # 按时间排序（升序）
        messages.sort(key=lambda m: m['sent_at'])

        return messages[:limit]

    async def _get_group_message(
        self,
        group_id: int,
        message_id: int
    ) -> Optional[Dict[str, Any]]:
        """获取群组消息"""
        query = """
            SELECT
                id, message_id, telegram_user_id, content,
                reply_to_message_id, message_type,
                is_bot_message, is_human_reply, sent_at
            FROM group_messages
            WHERE group_id = $1 AND message_id = $2
        """
        result = await self.db.fetchrow(query, group_id, message_id)
        return dict(result) if result else None

    async def _get_private_message(
        self,
        telegram_user_id: int,
        message_id: int
    ) -> Optional[Dict[str, Any]]:
        """获取私聊消息"""
        query = """
            SELECT
                id, message_id, telegram_user_id, content,
                reply_to_message_id, message_type, direction,
                is_bot_message, is_human_reply, sent_at
            FROM private_messages
            WHERE telegram_user_id = $1 AND message_id = $2
        """
        result = await self.db.fetchrow(query, telegram_user_id, message_id)
        return dict(result) if result else None

    async def is_reply_to_bot(
        self,
        reply_to_message_id: int,
        group_id: Optional[int] = None,
        telegram_user_id: Optional[int] = None
    ) -> bool:
        """
        判断回复的消息是否为Bot发送的

        Args:
            reply_to_message_id: 回复的消息ID
            group_id: 群组ID（群组消息）
            telegram_user_id: 用户ID（私聊消息）

        Returns:
            bool: 是否回复Bot消息
        """
        if group_id:
            message = await self._get_group_message(group_id, reply_to_message_id)
        elif telegram_user_id:
            message = await self._get_private_message(telegram_user_id, reply_to_message_id)
        else:
            return False

        if not message:
            return False

        return message.get('is_bot_message', False) or message.get('is_human_reply', False)

    async def save_message(
        self,
        message_data: Dict[str, Any],
        channel: str = 'group'
    ) -> int:
        """
        保存消息到数据库

        Args:
            message_data: 消息数据
            channel: 渠道类型 ('group' 或 'private')

        Returns:
            int: 消息记录ID
        """
        if channel == 'group':
            return await self._save_group_message(message_data)
        else:
            return await self._save_private_message(message_data)

    async def _save_group_message(self, data: Dict[str, Any]) -> int:
        """保存群组消息"""
        query = """
            INSERT INTO group_messages (
                group_id, message_id, telegram_user_id, content,
                reply_to_message_id, message_type,
                is_bot_message, is_human_reply, staff_user_id, sent_at
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
            ON CONFLICT (group_id, message_id) DO UPDATE SET
                content = EXCLUDED.content,
                updated_at = NOW()
            RETURNING id
        """
        result = await self.db.fetchrow(
            query,
            data['group_id'],
            data['message_id'],
            data['telegram_user_id'],
            data.get('content'),
            data.get('reply_to_message_id'),
            data.get('message_type', 'text'),
            data.get('is_bot_message', False),
            data.get('is_human_reply', False),
            data.get('staff_user_id'),
            data['sent_at']
        )
        return result['id']

    async def _save_private_message(self, data: Dict[str, Any]) -> int:
        """保存私聊消息"""
        query = """
            INSERT INTO private_messages (
                telegram_user_id, message_id, direction, content,
                reply_to_message_id, message_type,
                is_bot_message, is_human_reply, staff_user_id, sent_at
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
            ON CONFLICT (telegram_user_id, message_id) DO UPDATE SET
                content = EXCLUDED.content,
                updated_at = NOW()
            RETURNING id
        """
        result = await self.db.fetchrow(
            query,
            data['telegram_user_id'],
            data['message_id'],
            data.get('direction', 'incoming'),
            data.get('content'),
            data.get('reply_to_message_id'),
            data.get('message_type', 'text'),
            data.get('is_bot_message', False),
            data.get('is_human_reply', False),
            data.get('staff_user_id'),
            data['sent_at']
        )
        return result['id']
