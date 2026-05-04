"""
Conversation Manager for Telegram group bot.

Manages conversation threads, state transitions, and context tracking.
"""
from datetime import datetime
from typing import Dict, Any, List, Optional
from sqlalchemy import select, desc, and_, or_, func
from sqlalchemy.ext.asyncio import AsyncSession
from loguru import logger

from .thread_tracker import ThreadTracker
from .summary_generator import SummaryGenerator


class ConversationManager:
    """
    Manages conversation threads and state transitions.

    Responsibilities:
    - Create and track conversation threads
    - Update thread status (active/transferred/closed)
    - Transfer conversations to human agents
    - Resume auto-reply mode
    - Merge group and private chat contexts
    - Generate conversation summaries
    """

    def __init__(
        self,
        db: AsyncSession,
        thread_tracker: Optional[ThreadTracker] = None,
        summary_generator: Optional[SummaryGenerator] = None
    ):
        """
        Initialize ConversationManager.

        Args:
            db: Database session
            thread_tracker: Optional thread tracker for context management
            summary_generator: Optional summary generator for LLM-based summaries
        """
        self.db = db
        self.thread_tracker = thread_tracker or ThreadTracker(db)
        self.summary_generator = summary_generator

    async def get_or_create_thread(
        self,
        group_id: int,
        merchant_id: int,
        mode: str = "auto"
    ) -> Dict[str, Any]:
        """
        Get existing conversation thread or create a new one.

        Args:
            group_id: Group ID
            merchant_id: Merchant ID
            mode: Conversation mode (auto/manual/hybrid)

        Returns:
            Conversation thread data with id, status, mode, etc.

        Raises:
            ValueError: If group or merchant not found
        """
        try:
            logger.info(f"Getting or creating thread: group={group_id}, merchant={merchant_id}")

            # Check if active thread exists
            query = """
                SELECT id, group_id, merchant_id, status, mode,
                       last_message_at, created_at, updated_at
                FROM conversations
                WHERE group_id = :group_id
                  AND merchant_id = :merchant_id
                  AND status = 'active'
                ORDER BY created_at DESC
                LIMIT 1
            """

            result = await self.db.execute(
                query,
                {"group_id": group_id, "merchant_id": merchant_id}
            )
            row = result.fetchone()

            if row:
                logger.info(f"Found existing thread: id={row[0]}")
                return {
                    "id": row[0],
                    "group_id": row[1],
                    "merchant_id": row[2],
                    "status": row[3],
                    "mode": row[4],
                    "last_message_at": row[5],
                    "created_at": row[6],
                    "updated_at": row[7]
                }

            # Create new thread
            insert_query = """
                INSERT INTO conversations (group_id, merchant_id, status, mode, created_at, updated_at)
                VALUES (:group_id, :merchant_id, 'active', :mode, NOW(), NOW())
                RETURNING id, group_id, merchant_id, status, mode,
                          last_message_at, created_at, updated_at
            """

            result = await self.db.execute(
                insert_query,
                {"group_id": group_id, "merchant_id": merchant_id, "mode": mode}
            )
            await self.db.commit()

            row = result.fetchone()
            logger.info(f"Created new thread: id={row[0]}")

            return {
                "id": row[0],
                "group_id": row[1],
                "merchant_id": row[2],
                "status": row[3],
                "mode": row[4],
                "last_message_at": row[5],
                "created_at": row[6],
                "updated_at": row[7]
            }

        except Exception as e:
            logger.error(f"Error getting or creating thread: {e}")
            await self.db.rollback()
            raise

    async def update_thread_status(
        self,
        conversation_id: int,
        status: str,
        mode: Optional[str] = None
    ) -> bool:
        """
        Update conversation thread status.

        Args:
            conversation_id: Conversation ID
            status: New status (active/transferred/closed)
            mode: Optional new mode (auto/manual/hybrid)

        Returns:
            True if updated successfully

        Raises:
            ValueError: If conversation not found or invalid status
        """
        try:
            valid_statuses = ["active", "transferred", "closed"]
            if status not in valid_statuses:
                raise ValueError(f"Invalid status: {status}. Must be one of {valid_statuses}")

            logger.info(f"Updating thread status: id={conversation_id}, status={status}, mode={mode}")

            if mode:
                valid_modes = ["auto", "manual", "hybrid"]
                if mode not in valid_modes:
                    raise ValueError(f"Invalid mode: {mode}. Must be one of {valid_modes}")

                query = """
                    UPDATE conversations
                    SET status = :status, mode = :mode, updated_at = NOW()
                    WHERE id = :conversation_id
                """
                result = await self.db.execute(
                    query,
                    {"conversation_id": conversation_id, "status": status, "mode": mode}
                )
            else:
                query = """
                    UPDATE conversations
                    SET status = :status, updated_at = NOW()
                    WHERE id = :conversation_id
                """
                result = await self.db.execute(
                    query,
                    {"conversation_id": conversation_id, "status": status}
                )

            await self.db.commit()

            if result.rowcount == 0:
                raise ValueError(f"Conversation {conversation_id} not found")

            logger.info(f"Thread status updated successfully")
            return True

        except Exception as e:
            logger.error(f"Error updating thread status: {e}")
            await self.db.rollback()
            raise

    async def transfer_to_human(
        self,
        conversation_id: int,
        reason: Optional[str] = None,
        create_ticket: bool = True
    ) -> Dict[str, Any]:
        """
        Transfer conversation to human agent.

        Args:
            conversation_id: Conversation ID
            reason: Optional reason for transfer
            create_ticket: Whether to create a ticket (default: True)

        Returns:
            Transfer result with ticket_id if created

        Raises:
            ValueError: If conversation not found
        """
        try:
            logger.info(f"Transferring conversation to human: id={conversation_id}, reason={reason}")

            # Update conversation status
            await self.update_thread_status(conversation_id, "transferred", "manual")

            result = {"conversation_id": conversation_id, "status": "transferred"}

            # Create ticket if requested
            if create_ticket:
                # Get conversation details
                query = """
                    SELECT c.group_id, c.merchant_id, g.title, m.first_name, m.last_name
                    FROM conversations c
                    JOIN groups g ON c.group_id = g.id
                    JOIN merchants m ON c.merchant_id = m.id
                    WHERE c.id = :conversation_id
                """
                conv_result = await self.db.execute(query, {"conversation_id": conversation_id})
                conv_row = conv_result.fetchone()

                if not conv_row:
                    raise ValueError(f"Conversation {conversation_id} not found")

                group_id, merchant_id, group_title, first_name, last_name = conv_row
                merchant_name = f"{first_name or ''} {last_name or ''}".strip() or "Unknown"

                # Generate summary if available
                summary = None
                if self.summary_generator:
                    try:
                        summary = await self.summary_generator.generate_summary(conversation_id)
                    except Exception as e:
                        logger.warning(f"Failed to generate summary: {e}")

                # Create ticket
                ticket_query = """
                    INSERT INTO tickets (
                        conversation_id, status, priority, title, description,
                        created_at, updated_at
                    )
                    VALUES (
                        :conversation_id, 'pending', 'medium', :title, :description,
                        NOW(), NOW()
                    )
                    RETURNING id
                """

                title = f"人工服务请求 - {merchant_name} ({group_title})"
                description = f"商家请求人工服务\n原因: {reason or '未指定'}"
                if summary:
                    description += f"\n\n对话摘要:\n{summary}"

                ticket_result = await self.db.execute(
                    ticket_query,
                    {
                        "conversation_id": conversation_id,
                        "title": title,
                        "description": description
                    }
                )
                await self.db.commit()

                ticket_id = ticket_result.fetchone()[0]
                result["ticket_id"] = ticket_id
                logger.info(f"Created ticket: id={ticket_id}")

            return result

        except Exception as e:
            logger.error(f"Error transferring to human: {e}")
            await self.db.rollback()
            raise

    async def resume_auto_reply(
        self,
        conversation_id: int
    ) -> bool:
        """
        Resume auto-reply mode for a conversation.

        Args:
            conversation_id: Conversation ID

        Returns:
            True if resumed successfully

        Raises:
            ValueError: If conversation not found
        """
        try:
            logger.info(f"Resuming auto-reply: id={conversation_id}")

            # Update to active status with auto mode
            await self.update_thread_status(conversation_id, "active", "auto")

            # Close any pending tickets
            query = """
                UPDATE tickets
                SET status = 'resolved', resolved_at = NOW(), updated_at = NOW()
                WHERE conversation_id = :conversation_id AND status = 'pending'
            """
            await self.db.execute(query, {"conversation_id": conversation_id})
            await self.db.commit()

            logger.info(f"Auto-reply resumed successfully")
            return True

        except Exception as e:
            logger.error(f"Error resuming auto-reply: {e}")
            await self.db.rollback()
            raise

    async def get_conversation_context(
        self,
        conversation_id: int,
        include_private: bool = True,
        limit: int = 20
    ) -> List[Dict[str, Any]]:
        """
        Get conversation context including group and private messages.

        Args:
            conversation_id: Conversation ID
            include_private: Whether to include private chat messages
            limit: Maximum number of messages to retrieve

        Returns:
            List of messages with role, content, timestamp, source

        Raises:
            ValueError: If conversation not found
        """
        try:
            logger.info(f"Getting conversation context: id={conversation_id}, include_private={include_private}")

            # Use thread tracker to get context
            context = await self.thread_tracker.get_thread_context(
                conversation_id,
                include_private=include_private,
                limit=limit
            )

            return context

        except Exception as e:
            logger.error(f"Error getting conversation context: {e}")
            raise

    async def merge_contexts(
        self,
        group_context: List[Dict[str, Any]],
        private_context: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Merge group and private chat contexts chronologically.

        Args:
            group_context: Messages from group chat
            private_context: Messages from private chat

        Returns:
            Merged and sorted message list
        """
        try:
            # Combine and sort by timestamp
            all_messages = group_context + private_context
            all_messages.sort(key=lambda x: x.get("timestamp", ""))

            logger.info(f"Merged contexts: {len(group_context)} group + {len(private_context)} private = {len(all_messages)} total")
            return all_messages

        except Exception as e:
            logger.error(f"Error merging contexts: {e}")
            raise

    async def close_conversation(
        self,
        conversation_id: int,
        reason: Optional[str] = None
    ) -> bool:
        """
        Close a conversation thread.

        Args:
            conversation_id: Conversation ID
            reason: Optional reason for closing

        Returns:
            True if closed successfully

        Raises:
            ValueError: If conversation not found
        """
        try:
            logger.info(f"Closing conversation: id={conversation_id}, reason={reason}")

            # Update status to closed
            await self.update_thread_status(conversation_id, "closed")

            # Close any open tickets
            query = """
                UPDATE tickets
                SET status = 'closed', resolved_at = NOW(), updated_at = NOW()
                WHERE conversation_id = :conversation_id AND status IN ('pending', 'assigned')
            """
            await self.db.execute(query, {"conversation_id": conversation_id})
            await self.db.commit()

            logger.info(f"Conversation closed successfully")
            return True

        except Exception as e:
            logger.error(f"Error closing conversation: {e}")
            await self.db.rollback()
            raise

    async def get_active_conversations(
        self,
        group_id: Optional[int] = None,
        mode: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Get all active conversations, optionally filtered by group or mode.

        Args:
            group_id: Optional group ID filter
            mode: Optional mode filter (auto/manual/hybrid)

        Returns:
            List of active conversation data
        """
        try:
            logger.info(f"Getting active conversations: group_id={group_id}, mode={mode}")

            query = """
                SELECT c.id, c.group_id, c.merchant_id, c.status, c.mode,
                       c.last_message_at, c.created_at, c.updated_at,
                       g.title as group_title,
                       m.first_name, m.last_name, m.username
                FROM conversations c
                JOIN groups g ON c.group_id = g.id
                JOIN merchants m ON c.merchant_id = m.id
                WHERE c.status = 'active'
            """

            params = {}
            if group_id:
                query += " AND c.group_id = :group_id"
                params["group_id"] = group_id

            if mode:
                query += " AND c.mode = :mode"
                params["mode"] = mode

            query += " ORDER BY c.last_message_at DESC NULLS LAST"

            result = await self.db.execute(query, params)
            rows = result.fetchall()

            conversations = []
            for row in rows:
                merchant_name = f"{row[9] or ''} {row[10] or ''}".strip() or row[11] or "Unknown"
                conversations.append({
                    "id": row[0],
                    "group_id": row[1],
                    "merchant_id": row[2],
                    "status": row[3],
                    "mode": row[4],
                    "last_message_at": row[5],
                    "created_at": row[6],
                    "updated_at": row[7],
                    "group_title": row[8],
                    "merchant_name": merchant_name
                })

            logger.info(f"Found {len(conversations)} active conversations")
            return conversations

        except Exception as e:
            logger.error(f"Error getting active conversations: {e}")
            raise
