"""
Thread Tracker for conversation context management.

Tracks message history, context windows, and conversation flow.
"""
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from sqlalchemy import select, desc, and_, func
from sqlalchemy.ext.asyncio import AsyncSession
from loguru import logger


class ThreadTracker:
    """
    Tracks conversation threads and manages context windows.

    Responsibilities:
    - Retrieve conversation history
    - Manage context windows (last N messages)
    - Track message counts and timestamps
    - Merge group and private chat contexts
    - Provide formatted history for LLM
    """

    def __init__(self, db: AsyncSession, default_context_limit: int = 10):
        """
        Initialize ThreadTracker.

        Args:
            db: Database session
            default_context_limit: Default number of messages to include in context
        """
        self.db = db
        self.default_context_limit = default_context_limit

    async def get_conversation_history(
        self,
        conversation_id: int,
        limit: Optional[int] = None,
        include_bot_messages: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Get conversation history for a thread.

        Args:
            conversation_id: Conversation ID
            limit: Maximum number of messages to retrieve (default: use default_context_limit)
            include_bot_messages: Whether to include bot messages

        Returns:
            List of message dictionaries with content, sender, timestamp, etc.
        """
        try:
            limit = limit or self.default_context_limit

            logger.debug(f"Fetching conversation history: id={conversation_id}, limit={limit}")

            # Build query
            query = """
                SELECT m.id, m.content, m.is_bot_message, m.message_type,
                       m.created_at, m.merchant_id, m.is_reply, m.reply_to_message_id,
                       mer.username, mer.first_name, mer.last_name
                FROM messages m
                LEFT JOIN merchants mer ON m.merchant_id = mer.id
                WHERE m.conversation_id = :conversation_id
            """

            if not include_bot_messages:
                query += " AND m.is_bot_message = FALSE"

            query += " ORDER BY m.created_at DESC LIMIT :limit"

            result = await self.db.execute(
                query,
                {"conversation_id": conversation_id, "limit": limit}
            )
            rows = result.fetchall()

            # Format messages (reverse to chronological order)
            messages = []
            for row in reversed(rows):
                sender_name = "Bot" if row[2] else (
                    row[9] or row[10] or row[8] or f"User {row[5]}"
                )

                messages.append({
                    "id": row[0],
                    "content": row[1],
                    "is_bot_message": row[2],
                    "message_type": row[3],
                    "created_at": row[4],
                    "merchant_id": row[5],
                    "is_reply": row[6],
                    "reply_to_message_id": row[7],
                    "sender_name": sender_name,
                    "role": "assistant" if row[2] else "user"
                })

            logger.debug(f"Retrieved {len(messages)} messages")
            return messages

        except Exception as e:
            logger.error(f"Error fetching conversation history: {e}")
            raise

    async def get_formatted_history(
        self,
        conversation_id: int,
        limit: Optional[int] = None,
        format_type: str = "llm"
    ) -> str:
        """
        Get formatted conversation history for LLM or display.

        Args:
            conversation_id: Conversation ID
            limit: Maximum number of messages
            format_type: Format type (llm/display/json)

        Returns:
            Formatted conversation history string
        """
        try:
            messages = await self.get_conversation_history(conversation_id, limit)

            if format_type == "llm":
                # Format for LLM consumption
                formatted = []
                for msg in messages:
                    role = "Assistant" if msg["is_bot_message"] else msg["sender_name"]
                    timestamp = msg["created_at"].strftime("%Y-%m-%d %H:%M:%S")
                    formatted.append(f"[{timestamp}] {role}: {msg['content']}")
                return "\n".join(formatted)

            elif format_type == "display":
                # Format for human-readable display
                formatted = []
                for msg in messages:
                    sender = "🤖 Bot" if msg["is_bot_message"] else f"👤 {msg['sender_name']}"
                    time_str = msg["created_at"].strftime("%H:%M")
                    formatted.append(f"{sender} ({time_str}): {msg['content']}")
                return "\n".join(formatted)

            elif format_type == "json":
                # Return as JSON-serializable list
                import json
                return json.dumps([
                    {
                        "role": msg["role"],
                        "content": msg["content"],
                        "timestamp": msg["created_at"].isoformat(),
                        "sender": msg["sender_name"]
                    }
                    for msg in messages
                ], ensure_ascii=False, indent=2)

            else:
                raise ValueError(f"Invalid format_type: {format_type}")

        except Exception as e:
            logger.error(f"Error formatting conversation history: {e}")
            raise

    async def get_message_count(
        self,
        conversation_id: int,
        since: Optional[datetime] = None,
        is_bot_message: Optional[bool] = None
    ) -> int:
        """
        Get message count for a conversation.

        Args:
            conversation_id: Conversation ID
            since: Optional datetime to count messages since
            is_bot_message: Optional filter for bot/user messages

        Returns:
            Message count
        """
        try:
            query = "SELECT COUNT(*) FROM messages WHERE conversation_id = :conversation_id"
            params = {"conversation_id": conversation_id}

            if since:
                query += " AND created_at >= :since"
                params["since"] = since

            if is_bot_message is not None:
                query += " AND is_bot_message = :is_bot_message"
                params["is_bot_message"] = is_bot_message

            result = await self.db.execute(query, params)
            count = result.scalar()

            return count or 0

        except Exception as e:
            logger.error(f"Error getting message count: {e}")
            raise

    async def get_last_message(
        self,
        conversation_id: int,
        is_bot_message: Optional[bool] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Get the last message in a conversation.

        Args:
            conversation_id: Conversation ID
            is_bot_message: Optional filter for bot/user messages

        Returns:
            Last message dictionary or None
        """
        try:
            query = """
                SELECT id, content, is_bot_message, message_type, created_at, merchant_id
                FROM messages
                WHERE conversation_id = :conversation_id
            """
            params = {"conversation_id": conversation_id}

            if is_bot_message is not None:
                query += " AND is_bot_message = :is_bot_message"
                params["is_bot_message"] = is_bot_message

            query += " ORDER BY created_at DESC LIMIT 1"

            result = await self.db.execute(query, params)
            row = result.fetchone()

            if not row:
                return None

            return {
                "id": row[0],
                "content": row[1],
                "is_bot_message": row[2],
                "message_type": row[3],
                "created_at": row[4],
                "merchant_id": row[5]
            }

        except Exception as e:
            logger.error(f"Error getting last message: {e}")
            raise

    async def merge_contexts(
        self,
        group_conversation_id: int,
        private_conversation_id: Optional[int] = None,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Merge group and private chat contexts for a merchant.

        Args:
            group_conversation_id: Group conversation ID
            private_conversation_id: Optional private conversation ID
            limit: Total message limit across both contexts

        Returns:
            Merged and sorted message list
        """
        try:
            logger.debug(f"Merging contexts: group={group_conversation_id}, private={private_conversation_id}")

            # Get group messages
            group_messages = await self.get_conversation_history(
                group_conversation_id,
                limit=limit
            )

            if not private_conversation_id:
                return group_messages

            # Get private messages
            private_messages = await self.get_conversation_history(
                private_conversation_id,
                limit=limit
            )

            # Merge and sort by timestamp
            all_messages = group_messages + private_messages
            all_messages.sort(key=lambda m: m["created_at"])

            # Take most recent messages up to limit
            merged = all_messages[-limit:] if len(all_messages) > limit else all_messages

            logger.debug(f"Merged {len(merged)} messages from both contexts")
            return merged

        except Exception as e:
            logger.error(f"Error merging contexts: {e}")
            raise

    async def get_conversation_stats(
        self,
        conversation_id: int
    ) -> Dict[str, Any]:
        """
        Get statistics for a conversation.

        Args:
            conversation_id: Conversation ID

        Returns:
            Dictionary with stats (total_messages, bot_messages, user_messages, etc.)
        """
        try:
            query = """
                SELECT
                    COUNT(*) as total_messages,
                    COUNT(*) FILTER (WHERE is_bot_message = TRUE) as bot_messages,
                    COUNT(*) FILTER (WHERE is_bot_message = FALSE) as user_messages,
                    MIN(created_at) as first_message_at,
                    MAX(created_at) as last_message_at
                FROM messages
                WHERE conversation_id = :conversation_id
            """

            result = await self.db.execute(query, {"conversation_id": conversation_id})
            row = result.fetchone()

            if not row or row[0] == 0:
                return {
                    "total_messages": 0,
                    "bot_messages": 0,
                    "user_messages": 0,
                    "first_message_at": None,
                    "last_message_at": None,
                    "duration_minutes": 0
                }

            duration = None
            if row[3] and row[4]:
                duration = (row[4] - row[3]).total_seconds() / 60

            return {
                "total_messages": row[0],
                "bot_messages": row[1],
                "user_messages": row[2],
                "first_message_at": row[3],
                "last_message_at": row[4],
                "duration_minutes": duration
            }

        except Exception as e:
            logger.error(f"Error getting conversation stats: {e}")
            raise

    async def find_related_conversations(
        self,
        merchant_id: int,
        exclude_conversation_id: Optional[int] = None,
        limit: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Find related conversations for a merchant across all groups.

        Args:
            merchant_id: Merchant ID
            exclude_conversation_id: Optional conversation ID to exclude
            limit: Maximum number of conversations to return

        Returns:
            List of related conversation summaries
        """
        try:
            query = """
                SELECT c.id, c.group_id, c.status, c.mode,
                       c.last_message_at, c.created_at,
                       g.title as group_title,
                       COUNT(m.id) as message_count
                FROM conversations c
                JOIN groups g ON c.group_id = g.id
                LEFT JOIN messages m ON c.id = m.conversation_id
                WHERE c.merchant_id = :merchant_id
            """
            params = {"merchant_id": merchant_id, "limit": limit}

            if exclude_conversation_id:
                query += " AND c.id != :exclude_conversation_id"
                params["exclude_conversation_id"] = exclude_conversation_id

            query += """
                GROUP BY c.id, c.group_id, c.status, c.mode,
                         c.last_message_at, c.created_at, g.title
                ORDER BY c.last_message_at DESC NULLS LAST
                LIMIT :limit
            """

            result = await self.db.execute(query, params)
            rows = result.fetchall()

            conversations = []
            for row in rows:
                conversations.append({
                    "id": row[0],
                    "group_id": row[1],
                    "status": row[2],
                    "mode": row[3],
                    "last_message_at": row[4],
                    "created_at": row[5],
                    "group_title": row[6],
                    "message_count": row[7]
                })

            return conversations

        except Exception as e:
            logger.error(f"Error finding related conversations: {e}")
            raise
