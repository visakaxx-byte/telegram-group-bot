"""
Telegram 群组智能客服系统 - 数据库 CRUD 操作封装
提供常用的数据库操作方法
"""

from typing import Optional, List, Dict, Any
from datetime import datetime
import logging

from database.database import Database

logger = logging.getLogger(__name__)


# ============================================================================
# 群组相关操作
# ============================================================================

class GroupRepository:
    """群组数据仓库"""

    def __init__(self, db: Database):
        self.db = db

    async def create(
        self,
        telegram_group_id: int,
        title: str,
        description: Optional[str] = None,
        invite_link: Optional[str] = None
    ) -> Optional[int]:
        """
        创建群组

        Returns:
            群组 ID
        """
        try:
            result = await self.db.fetchrow(
                """
                INSERT INTO groups (telegram_group_id, title, description, invite_link)
                VALUES ($1, $2, $3, $4)
                ON CONFLICT (telegram_group_id) DO UPDATE
                SET title = EXCLUDED.title,
                    description = EXCLUDED.description,
                    invite_link = EXCLUDED.invite_link,
                    updated_at = NOW()
                RETURNING id
                """,
                telegram_group_id, title, description, invite_link
            )
            return result["id"] if result else None
        except Exception as e:
            logger.error(f"Failed to create group: {e}")
            return None

    async def get_by_id(self, group_id: int) -> Optional[Dict[str, Any]]:
        """根据 ID 获取群组"""
        result = await self.db.fetchrow(
            "SELECT * FROM groups WHERE id = $1",
            group_id
        )
        return dict(result) if result else None

    async def get_by_telegram_id(self, telegram_group_id: int) -> Optional[Dict[str, Any]]:
        """根据 Telegram ID 获取群组"""
        result = await self.db.fetchrow(
            "SELECT * FROM groups WHERE telegram_group_id = $1",
            telegram_group_id
        )
        return dict(result) if result else None

    async def list_all(
        self,
        status: Optional[str] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """获取群组列表"""
        if status:
            results = await self.db.fetch(
                """
                SELECT * FROM groups
                WHERE status = $1
                ORDER BY created_at DESC
                LIMIT $2 OFFSET $3
                """,
                status, limit, offset
            )
        else:
            results = await self.db.fetch(
                """
                SELECT * FROM groups
                ORDER BY created_at DESC
                LIMIT $1 OFFSET $2
                """,
                limit, offset
            )
        return [dict(r) for r in results]

    async def update(
        self,
        group_id: int,
        **kwargs
    ) -> bool:
        """更新群组信息"""
        if not kwargs:
            return False

        set_clauses = []
        values = []
        param_count = 1

        for key, value in kwargs.items():
            set_clauses.append(f"{key} = ${param_count}")
            values.append(value)
            param_count += 1

        set_clauses.append(f"updated_at = ${param_count}")
        values.append(datetime.now())
        values.append(group_id)

        query = f"""
            UPDATE groups
            SET {', '.join(set_clauses)}
            WHERE id = ${param_count + 1}
        """

        try:
            await self.db.execute(query, *values)
            return True
        except Exception as e:
            logger.error(f"Failed to update group: {e}")
            return False

    async def update_member_count(self, group_id: int, count: int) -> bool:
        """更新群组成员数量"""
        try:
            await self.db.execute(
                "UPDATE groups SET member_count = $1, updated_at = NOW() WHERE id = $2",
                count, group_id
            )
            return True
        except Exception as e:
            logger.error(f"Failed to update member count: {e}")
            return False

    async def set_bot_admin_status(self, group_id: int, is_admin: bool) -> bool:
        """设置 Bot 管理员状态"""
        try:
            await self.db.execute(
                "UPDATE groups SET bot_is_admin = $1, updated_at = NOW() WHERE id = $2",
                is_admin, group_id
            )
            return True
        except Exception as e:
            logger.error(f"Failed to set bot admin status: {e}")
            return False

    async def delete(self, group_id: int) -> bool:
        """删除群组（软删除）"""
        try:
            await self.db.execute(
                "UPDATE groups SET status = 'deleted', updated_at = NOW() WHERE id = $1",
                group_id
            )
            return True
        except Exception as e:
            logger.error(f"Failed to delete group: {e}")
            return False


# ============================================================================
# 商家相关操作
# ============================================================================

class MerchantRepository:
    """商家数据仓库"""

    def __init__(self, db: Database):
        self.db = db

    async def create(
        self,
        telegram_user_id: int,
        username: Optional[str] = None,
        first_name: Optional[str] = None,
        last_name: Optional[str] = None,
        phone: Optional[str] = None,
        language_code: str = "ru"
    ) -> Optional[int]:
        """创建商家"""
        try:
            result = await self.db.fetchrow(
                """
                INSERT INTO merchants (telegram_user_id, username, first_name, last_name, phone, language_code)
                VALUES ($1, $2, $3, $4, $5, $6)
                ON CONFLICT (telegram_user_id) DO UPDATE
                SET username = EXCLUDED.username,
                    first_name = EXCLUDED.first_name,
                    last_name = EXCLUDED.last_name,
                    phone = EXCLUDED.phone,
                    language_code = EXCLUDED.language_code,
                    updated_at = NOW()
                RETURNING id
                """,
                telegram_user_id, username, first_name, last_name, phone, language_code
            )
            return result["id"] if result else None
        except Exception as e:
            logger.error(f"Failed to create merchant: {e}")
            return None

    async def get_by_id(self, merchant_id: int) -> Optional[Dict[str, Any]]:
        """根据 ID 获取商家"""
        result = await self.db.fetchrow(
            "SELECT * FROM merchants WHERE id = $1",
            merchant_id
        )
        return dict(result) if result else None

    async def get_by_telegram_id(self, telegram_user_id: int) -> Optional[Dict[str, Any]]:
        """根据 Telegram ID 获取商家"""
        result = await self.db.fetchrow(
            "SELECT * FROM merchants WHERE telegram_user_id = $1",
            telegram_user_id
        )
        return dict(result) if result else None

    async def list_all(
        self,
        status: Optional[str] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """获取商家列表"""
        if status:
            results = await self.db.fetch(
                """
                SELECT * FROM merchants
                WHERE status = $1
                ORDER BY created_at DESC
                LIMIT $2 OFFSET $3
                """,
                status, limit, offset
            )
        else:
            results = await self.db.fetch(
                """
                SELECT * FROM merchants
                ORDER BY created_at DESC
                LIMIT $1 OFFSET $2
                """,
                limit, offset
            )
        return [dict(r) for r in results]

    async def update(self, merchant_id: int, **kwargs) -> bool:
        """更新商家信息"""
        if not kwargs:
            return False

        set_clauses = []
        values = []
        param_count = 1

        for key, value in kwargs.items():
            set_clauses.append(f"{key} = ${param_count}")
            values.append(value)
            param_count += 1

        set_clauses.append(f"updated_at = ${param_count}")
        values.append(datetime.now())
        values.append(merchant_id)

        query = f"""
            UPDATE merchants
            SET {', '.join(set_clauses)}
            WHERE id = ${param_count + 1}
        """

        try:
            await self.db.execute(query, *values)
            return True
        except Exception as e:
            logger.error(f"Failed to update merchant: {e}")
            return False


# ============================================================================
# 群组成员相关操作
# ============================================================================

class GroupMemberRepository:
    """群组成员数据仓库"""

    def __init__(self, db: Database):
        self.db = db

    async def add_member(
        self,
        group_id: int,
        merchant_id: int,
        role: str = "member"
    ) -> Optional[int]:
        """添加群组成员"""
        try:
            result = await self.db.fetchrow(
                """
                INSERT INTO group_members (group_id, merchant_id, role, is_active)
                VALUES ($1, $2, $3, TRUE)
                ON CONFLICT (group_id, merchant_id) DO UPDATE
                SET is_active = TRUE,
                    role = EXCLUDED.role,
                    left_at = NULL
                RETURNING id
                """,
                group_id, merchant_id, role
            )
            return result["id"] if result else None
        except Exception as e:
            logger.error(f"Failed to add group member: {e}")
            return None

    async def remove_member(self, group_id: int, merchant_id: int) -> bool:
        """移除群组成员"""
        try:
            await self.db.execute(
                """
                UPDATE group_members
                SET is_active = FALSE, left_at = NOW()
                WHERE group_id = $1 AND merchant_id = $2
                """,
                group_id, merchant_id
            )
            return True
        except Exception as e:
            logger.error(f"Failed to remove group member: {e}")
            return False

    async def get_members(
        self,
        group_id: int,
        active_only: bool = True
    ) -> List[Dict[str, Any]]:
        """获取群组成员列表"""
        if active_only:
            results = await self.db.fetch(
                """
                SELECT gm.*, m.telegram_user_id, m.username, m.first_name, m.last_name
                FROM group_members gm
                JOIN merchants m ON gm.merchant_id = m.id
                WHERE gm.group_id = $1 AND gm.is_active = TRUE
                ORDER BY gm.joined_at DESC
                """,
                group_id
            )
        else:
            results = await self.db.fetch(
                """
                SELECT gm.*, m.telegram_user_id, m.username, m.first_name, m.last_name
                FROM group_members gm
                JOIN merchants m ON gm.merchant_id = m.id
                WHERE gm.group_id = $1
                ORDER BY gm.joined_at DESC
                """,
                group_id
            )
        return [dict(r) for r in results]

    async def is_member(self, group_id: int, merchant_id: int) -> bool:
        """检查是否为群组成员"""
        result = await self.db.fetchval(
            """
            SELECT EXISTS(
                SELECT 1 FROM group_members
                WHERE group_id = $1 AND merchant_id = $2 AND is_active = TRUE
            )
            """,
            group_id, merchant_id
        )
        return result


# ============================================================================
# 消息相关操作
# ============================================================================

class MessageRepository:
    """消息数据仓库"""

    def __init__(self, db: Database):
        self.db = db

    async def create(
        self,
        telegram_message_id: int,
        group_id: int,
        merchant_id: Optional[int],
        conversation_id: Optional[int],
        content: str,
        message_type: str = "text",
        is_bot_message: bool = False,
        is_reply: bool = False,
        reply_to_message_id: Optional[int] = None,
        metadata: Optional[Dict] = None
    ) -> Optional[int]:
        """创建消息记录"""
        try:
            result = await self.db.fetchrow(
                """
                INSERT INTO messages (
                    telegram_message_id, group_id, merchant_id, conversation_id,
                    content, message_type, is_bot_message, is_reply,
                    reply_to_message_id, metadata
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
                RETURNING id
                """,
                telegram_message_id, group_id, merchant_id, conversation_id,
                content, message_type, is_bot_message, is_reply,
                reply_to_message_id, metadata
            )
            return result["id"] if result else None
        except Exception as e:
            logger.error(f"Failed to create message: {e}")
            return None

    async def get_by_id(self, message_id: int) -> Optional[Dict[str, Any]]:
        """根据 ID 获取消息"""
        result = await self.db.fetchrow(
            "SELECT * FROM messages WHERE id = $1",
            message_id
        )
        return dict(result) if result else None

    async def get_conversation_messages(
        self,
        conversation_id: int,
        limit: int = 50,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """获取对话消息列表"""
        results = await self.db.fetch(
            """
            SELECT m.*, me.username, me.first_name, me.last_name
            FROM messages m
            LEFT JOIN merchants me ON m.merchant_id = me.id
            WHERE m.conversation_id = $1
            ORDER BY m.created_at DESC
            LIMIT $2 OFFSET $3
            """,
            conversation_id, limit, offset
        )
        return [dict(r) for r in results]

    async def get_group_messages(
        self,
        group_id: int,
        limit: int = 100,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """获取群组消息列表"""
        results = await self.db.fetch(
            """
            SELECT m.*, me.username, me.first_name, me.last_name
            FROM messages m
            LEFT JOIN merchants me ON m.merchant_id = me.id
            WHERE m.group_id = $1
            ORDER BY m.created_at DESC
            LIMIT $2 OFFSET $3
            """,
            group_id, limit, offset
        )
        return [dict(r) for r in results]


# ============================================================================
# 对话线程相关操作
# ============================================================================

class ConversationRepository:
    """对话线程数据仓库"""

    def __init__(self, db: Database):
        self.db = db

    async def create(
        self,
        group_id: int,
        merchant_id: int,
        mode: str = "auto"
    ) -> Optional[int]:
        """创建对话线程"""
        try:
            result = await self.db.fetchrow(
                """
                INSERT INTO conversations (group_id, merchant_id, mode, status)
                VALUES ($1, $2, $3, 'active')
                ON CONFLICT (group_id, merchant_id) DO UPDATE
                SET status = 'active',
                    mode = EXCLUDED.mode,
                    updated_at = NOW()
                RETURNING id
                """,
                group_id, merchant_id, mode
            )
            return result["id"] if result else None
        except Exception as e:
            logger.error(f"Failed to create conversation: {e}")
            return None

    async def get_by_id(self, conversation_id: int) -> Optional[Dict[str, Any]]:
        """根据 ID 获取对话"""
        result = await self.db.fetchrow(
            "SELECT * FROM conversations WHERE id = $1",
            conversation_id
        )
        return dict(result) if result else None

    async def get_by_group_and_merchant(
        self,
        group_id: int,
        merchant_id: int
    ) -> Optional[Dict[str, Any]]:
        """根据群组和商家获取对话"""
        result = await self.db.fetchrow(
            "SELECT * FROM conversations WHERE group_id = $1 AND merchant_id = $2",
            group_id, merchant_id
        )
        return dict(result) if result else None

    async def list_active(
        self,
        group_id: Optional[int] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """获取活跃对话列表"""
        if group_id:
            results = await self.db.fetch(
                """
                SELECT c.*, m.username, m.first_name, m.last_name, g.title as group_title
                FROM conversations c
                JOIN merchants m ON c.merchant_id = m.id
                JOIN groups g ON c.group_id = g.id
                WHERE c.status = 'active' AND c.group_id = $1
                ORDER BY c.last_message_at DESC
                LIMIT $2 OFFSET $3
                """,
                group_id, limit, offset
            )
        else:
            results = await self.db.fetch(
                """
                SELECT c.*, m.username, m.first_name, m.last_name, g.title as group_title
                FROM conversations c
                JOIN merchants m ON c.merchant_id = m.id
                JOIN groups g ON c.group_id = g.id
                WHERE c.status = 'active'
                ORDER BY c.last_message_at DESC
                LIMIT $1 OFFSET $2
                """,
                limit, offset
            )
        return [dict(r) for r in results]

    async def update_mode(self, conversation_id: int, mode: str) -> bool:
        """更新对话模式"""
        try:
            await self.db.execute(
                "UPDATE conversations SET mode = $1, updated_at = NOW() WHERE id = $2",
                mode, conversation_id
            )
            return True
        except Exception as e:
            logger.error(f"Failed to update conversation mode: {e}")
            return False

    async def update_status(self, conversation_id: int, status: str) -> bool:
        """更新对话状态"""
        try:
            await self.db.execute(
                "UPDATE conversations SET status = $1, updated_at = NOW() WHERE id = $2",
                status, conversation_id
            )
            return True
        except Exception as e:
            logger.error(f"Failed to update conversation status: {e}")
            return False

    async def increment_message_count(self, conversation_id: int) -> bool:
        """增加消息计数"""
        try:
            await self.db.execute(
                """
                UPDATE conversations
                SET message_count = message_count + 1,
                    last_message_at = NOW(),
                    updated_at = NOW()
                WHERE id = $1
                """,
                conversation_id
            )
            return True
        except Exception as e:
            logger.error(f"Failed to increment message count: {e}")
            return False


# ============================================================================
# 工单相关操作
# ============================================================================

class TicketRepository:
    """工单数据仓库"""

    def __init__(self, db: Database):
        self.db = db

    async def create(
        self,
        conversation_id: int,
        group_id: int,
        merchant_id: int,
        priority: str = "normal",
        category: Optional[str] = None,
        description: Optional[str] = None
    ) -> Optional[int]:
        """创建工单"""
        try:
            result = await self.db.fetchrow(
                """
                INSERT INTO tickets (
                    conversation_id, group_id, merchant_id,
                    priority, category, description, status
                )
                VALUES ($1, $2, $3, $4, $5, $6, 'pending')
                RETURNING id
                """,
                conversation_id, group_id, merchant_id,
                priority, category, description
            )
            return result["id"] if result else None
        except Exception as e:
            logger.error(f"Failed to create ticket: {e}")
            return None

    async def get_by_id(self, ticket_id: int) -> Optional[Dict[str, Any]]:
        """根据 ID 获取工单"""
        result = await self.db.fetchrow(
            """
            SELECT t.*, m.username, m.first_name, m.last_name, g.title as group_title
            FROM tickets t
            JOIN merchants m ON t.merchant_id = m.id
            JOIN groups g ON t.group_id = g.id
            WHERE t.id = $1
            """,
            ticket_id
        )
        return dict(result) if result else None

    async def list_pending(
        self,
        limit: int = 50,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """获取待处理工单列表"""
        results = await self.db.fetch(
            """
            SELECT t.*, m.username, m.first_name, m.last_name, g.title as group_title
            FROM tickets t
            JOIN merchants m ON t.merchant_id = m.id
            JOIN groups g ON t.group_id = g.id
            WHERE t.status = 'pending'
            ORDER BY t.priority DESC, t.created_at ASC
            LIMIT $1 OFFSET $2
            """,
            limit, offset
        )
        return [dict(r) for r in results]

    async def claim(self, ticket_id: int, claimed_by: str) -> bool:
        """认领工单"""
        try:
            await self.db.execute(
                """
                UPDATE tickets
                SET status = 'claimed',
                    claimed_by = $1,
                    claimed_at = NOW(),
                    updated_at = NOW()
                WHERE id = $2 AND status = 'pending'
                """,
                claimed_by, ticket_id
            )
            return True
        except Exception as e:
            logger.error(f"Failed to claim ticket: {e}")
            return False

    async def resolve(self, ticket_id: int, resolution: Optional[str] = None) -> bool:
        """解决工单"""
        try:
            await self.db.execute(
                """
                UPDATE tickets
                SET status = 'resolved',
                    resolved_at = NOW(),
                    resolution = $1,
                    updated_at = NOW()
                WHERE id = $2
                """,
                resolution, ticket_id
            )
            return True
        except Exception as e:
            logger.error(f"Failed to resolve ticket: {e}")
            return False

    async def check_timeout(self, timeout_minutes: int = 30) -> List[int]:
        """检查超时工单"""
        results = await self.db.fetch(
            """
            SELECT id FROM tickets
            WHERE status = 'pending'
            AND created_at < NOW() - INTERVAL '$1 minutes'
            """,
            timeout_minutes
        )
        return [r["id"] for r in results]


# ============================================================================
# 知识库相关操作
# ============================================================================

class KnowledgeRepository:
    """知识库数据仓库"""

    def __init__(self, db: Database):
        self.db = db

    async def create(
        self,
        title: str,
        content: str,
        category: Optional[str] = None,
        language: str = "ru",
        tags: Optional[List[str]] = None,
        vector_id: Optional[str] = None
    ) -> Optional[int]:
        """创建知识库文档"""
        try:
            result = await self.db.fetchrow(
                """
                INSERT INTO knowledge_docs (title, content, category, language, tags, vector_id, status)
                VALUES ($1, $2, $3, $4, $5, $6, 'active')
                RETURNING id
                """,
                title, content, category, language, tags or [], vector_id
            )
            return result["id"] if result else None
        except Exception as e:
            logger.error(f"Failed to create knowledge doc: {e}")
            return None

    async def get_by_id(self, doc_id: int) -> Optional[Dict[str, Any]]:
        """根据 ID 获取文档"""
        result = await self.db.fetchrow(
            "SELECT * FROM knowledge_docs WHERE id = $1",
            doc_id
        )
        return dict(result) if result else None

    async def list_active(
        self,
        category: Optional[str] = None,
        language: Optional[str] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """获取活跃文档列表"""
        conditions = ["status = 'active'"]
        params = []
        param_count = 1

        if category:
            conditions.append(f"category = ${param_count}")
            params.append(category)
            param_count += 1

        if language:
            conditions.append(f"language = ${param_count}")
            params.append(language)
            param_count += 1

        params.extend([limit, offset])

        query = f"""
            SELECT * FROM knowledge_docs
            WHERE {' AND '.join(conditions)}
            ORDER BY created_at DESC
            LIMIT ${param_count} OFFSET ${param_count + 1}
        """

        results = await self.db.fetch(query, *params)
        return [dict(r) for r in results]

    async def search_by_tags(self, tags: List[str]) -> List[Dict[str, Any]]:
        """根据标签搜索文档"""
        results = await self.db.fetch(
            """
            SELECT * FROM knowledge_docs
            WHERE status = 'active' AND tags && $1
            ORDER BY created_at DESC
            """,
            tags
        )
        return [dict(r) for r in results]

    async def update(self, doc_id: int, **kwargs) -> bool:
        """更新文档"""
        if not kwargs:
            return False

        set_clauses = []
        values = []
        param_count = 1

        for key, value in kwargs.items():
            set_clauses.append(f"{key} = ${param_count}")
            values.append(value)
            param_count += 1

        set_clauses.append(f"updated_at = ${param_count}")
        values.append(datetime.now())
        values.append(doc_id)

        query = f"""
            UPDATE knowledge_docs
            SET {', '.join(set_clauses)}
            WHERE id = ${param_count + 1}
        """

        try:
            await self.db.execute(query, *values)
            return True
        except Exception as e:
            logger.error(f"Failed to update knowledge doc: {e}")
            return False

    async def delete(self, doc_id: int) -> bool:
        """删除文档（软删除）"""
        try:
            await self.db.execute(
                "UPDATE knowledge_docs SET status = 'deleted', updated_at = NOW() WHERE id = $1",
                doc_id
            )
            return True
        except Exception as e:
            logger.error(f"Failed to delete knowledge doc: {e}")
            return False


# ============================================================================
# 系统配置相关操作
# ============================================================================

class ConfigRepository:
    """系统配置数据仓库"""

    def __init__(self, db: Database):
        self.db = db

    async def get(self, key: str) -> Optional[str]:
        """获取配置值"""
        result = await self.db.fetchrow(
            "SELECT value FROM system_config WHERE key = $1",
            key
        )
        return result["value"] if result else None

    async def set(self, key: str, value: str, description: Optional[str] = None) -> bool:
        """设置配置值"""
        try:
            await self.db.execute(
                """
                INSERT INTO system_config (key, value, description)
                VALUES ($1, $2, $3)
                ON CONFLICT (key) DO UPDATE
                SET value = EXCLUDED.value,
                    description = EXCLUDED.description,
                    updated_at = NOW()
                """,
                key, value, description
            )
            return True
        except Exception as e:
            logger.error(f"Failed to set config: {e}")
            return False

    async def get_all(self) -> Dict[str, str]:
        """获取所有配置"""
        results = await self.db.fetch("SELECT key, value FROM system_config")
        return {r["key"]: r["value"] for r in results}

    async def delete(self, key: str) -> bool:
        """删除配置"""
        try:
            await self.db.execute("DELETE FROM system_config WHERE key = $1", key)
            return True
        except Exception as e:
            logger.error(f"Failed to delete config: {e}")
            return False
