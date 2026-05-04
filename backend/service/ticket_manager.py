"""
Ticket Manager - 工单管理器
负责创建、认领、关闭工单
"""
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from loguru import logger
from sqlalchemy import select, and_, or_, update
from sqlalchemy.ext.asyncio import AsyncSession


class TicketManager:
    """
    工单管理器

    核心功能：
    1. 创建工单（status='pending', timeout_at=now+5分钟）
    2. 认领工单（客服点击认领）
    3. 关闭工单
    4. 查询工单列表
    """

    def __init__(self, session: AsyncSession):
        """
        初始化工单管理器

        Args:
            session: 数据库会话
        """
        self.session = session
        self.timeout_minutes = 5  # 默认5分钟超时

    async def create_ticket(
        self,
        thread_id: int,
        telegram_user_id: int,
        channel: str = "group"
    ) -> Optional[Dict[str, Any]]:
        """
        创建人工服务工单

        Args:
            thread_id: 对话线程ID
            telegram_user_id: Telegram用户ID
            channel: 渠道类型 (group/private)

        Returns:
            工单信息字典，失败返回None
        """
        try:
            # 检查是否已存在未关闭的工单
            from database.models import ServiceTicket

            stmt = select(ServiceTicket).where(
                and_(
                    ServiceTicket.thread_id == thread_id,
                    ServiceTicket.status.in_(['pending', 'assigned'])
                )
            )
            result = await self.session.execute(stmt)
            existing_ticket = result.scalar_one_or_none()

            if existing_ticket:
                logger.warning(
                    f"Thread {thread_id} already has an active ticket (ID: {existing_ticket.id})"
                )
                return self._ticket_to_dict(existing_ticket)

            # 创建新工单
            timeout_at = datetime.now() + timedelta(minutes=self.timeout_minutes)

            ticket = ServiceTicket(
                thread_id=thread_id,
                telegram_user_id=telegram_user_id,
                channel=channel,
                status='pending',
                timeout_at=timeout_at,
                requested_at=datetime.now()
            )

            self.session.add(ticket)
            await self.session.commit()
            await self.session.refresh(ticket)

            logger.info(
                f"Created ticket {ticket.id} for thread {thread_id}, "
                f"timeout at {timeout_at.strftime('%H:%M:%S')}"
            )

            return self._ticket_to_dict(ticket)

        except Exception as e:
            logger.error(f"Failed to create ticket: {e}")
            await self.session.rollback()
            return None

    async def assign_ticket(
        self,
        ticket_id: int,
        staff_id: int
    ) -> Optional[Dict[str, Any]]:
        """
        认领工单

        Args:
            ticket_id: 工单ID
            staff_id: 客服ID

        Returns:
            更新后的工单信息，失败返回None
        """
        try:
            from database.models import ServiceTicket

            stmt = select(ServiceTicket).where(ServiceTicket.id == ticket_id)
            result = await self.session.execute(stmt)
            ticket = result.scalar_one_or_none()

            if not ticket:
                logger.error(f"Ticket {ticket_id} not found")
                return None

            if ticket.status != 'pending':
                logger.warning(
                    f"Ticket {ticket_id} is not pending (status: {ticket.status})"
                )
                return None

            # 更新工单状态
            ticket.status = 'assigned'
            ticket.assigned_staff_id = staff_id
            ticket.assigned_at = datetime.now()

            await self.session.commit()
            await self.session.refresh(ticket)

            logger.info(f"Ticket {ticket_id} assigned to staff {staff_id}")

            return self._ticket_to_dict(ticket)

        except Exception as e:
            logger.error(f"Failed to assign ticket {ticket_id}: {e}")
            await self.session.rollback()
            return None

    async def close_ticket(
        self,
        ticket_id: int,
        reason: str = "completed"
    ) -> bool:
        """
        关闭工单

        Args:
            ticket_id: 工单ID
            reason: 关闭原因 (completed/timeout/cancelled)

        Returns:
            是否成功关闭
        """
        try:
            from database.models import ServiceTicket

            stmt = select(ServiceTicket).where(ServiceTicket.id == ticket_id)
            result = await self.session.execute(stmt)
            ticket = result.scalar_one_or_none()

            if not ticket:
                logger.error(f"Ticket {ticket_id} not found")
                return False

            # 更新工单状态
            ticket.status = reason
            ticket.closed_at = datetime.now()

            await self.session.commit()

            logger.info(f"Ticket {ticket_id} closed with reason: {reason}")

            return True

        except Exception as e:
            logger.error(f"Failed to close ticket {ticket_id}: {e}")
            await self.session.rollback()
            return False

    async def get_pending_tickets(self) -> List[Dict[str, Any]]:
        """
        获取所有待认领的工单

        Returns:
            工单列表
        """
        try:
            from database.models import ServiceTicket

            stmt = select(ServiceTicket).where(
                ServiceTicket.status == 'pending'
            ).order_by(ServiceTicket.requested_at.asc())

            result = await self.session.execute(stmt)
            tickets = result.scalars().all()

            return [self._ticket_to_dict(ticket) for ticket in tickets]

        except Exception as e:
            logger.error(f"Failed to get pending tickets: {e}")
            return []

    async def get_staff_tickets(self, staff_id: int) -> List[Dict[str, Any]]:
        """
        获取客服的工单列表

        Args:
            staff_id: 客服ID

        Returns:
            工单列表
        """
        try:
            from database.models import ServiceTicket

            stmt = select(ServiceTicket).where(
                and_(
                    ServiceTicket.assigned_staff_id == staff_id,
                    ServiceTicket.status == 'assigned'
                )
            ).order_by(ServiceTicket.assigned_at.desc())

            result = await self.session.execute(stmt)
            tickets = result.scalars().all()

            return [self._ticket_to_dict(ticket) for ticket in tickets]

        except Exception as e:
            logger.error(f"Failed to get staff tickets: {e}")
            return []

    async def get_ticket_by_thread(self, thread_id: int) -> Optional[Dict[str, Any]]:
        """
        根据对话线程ID获取活跃工单

        Args:
            thread_id: 对话线程ID

        Returns:
            工单信息，不存在返回None
        """
        try:
            from database.models import ServiceTicket

            stmt = select(ServiceTicket).where(
                and_(
                    ServiceTicket.thread_id == thread_id,
                    ServiceTicket.status.in_(['pending', 'assigned'])
                )
            ).order_by(ServiceTicket.requested_at.desc())

            result = await self.session.execute(stmt)
            ticket = result.scalar_one_or_none()

            if ticket:
                return self._ticket_to_dict(ticket)
            return None

        except Exception as e:
            logger.error(f"Failed to get ticket by thread {thread_id}: {e}")
            return None

    def _ticket_to_dict(self, ticket) -> Dict[str, Any]:
        """
        将工单对象转换为字典

        Args:
            ticket: ServiceTicket对象

        Returns:
            工单信息字典
        """
        return {
            "id": ticket.id,
            "thread_id": ticket.thread_id,
            "telegram_user_id": ticket.telegram_user_id,
            "channel": ticket.channel,
            "status": ticket.status,
            "assigned_staff_id": ticket.assigned_staff_id,
            "requested_at": ticket.requested_at.isoformat() if ticket.requested_at else None,
            "assigned_at": ticket.assigned_at.isoformat() if ticket.assigned_at else None,
            "timeout_at": ticket.timeout_at.isoformat() if ticket.timeout_at else None,
            "closed_at": ticket.closed_at.isoformat() if ticket.closed_at else None,
            "created_at": ticket.created_at.isoformat() if ticket.created_at else None,
        }
