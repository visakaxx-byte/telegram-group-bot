"""
Timeout Checker - 超时检查器
定时任务每分钟检查工单超时情况
"""
from datetime import datetime
from typing import List, Dict, Any, Optional, Callable
from loguru import logger
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession


class TimeoutChecker:
    """
    工单超时检查器

    核心功能：
    1. 每分钟检查一次超时工单
    2. 找到 status='pending' 且 timeout_at < now 的工单
    3. 触发超时处理回调
    4. 更新工单状态为 'timeout'
    """

    def __init__(self, session_factory: Callable):
        """
        初始化超时检查器

        Args:
            session_factory: 数据库会话工厂函数
        """
        self.session_factory = session_factory
        self.timeout_callback: Optional[Callable] = None

    def set_timeout_callback(self, callback: Callable):
        """
        设置超时回调函数

        Args:
            callback: 超时时调用的异步函数
                     签名: async def callback(ticket_info: Dict[str, Any])
        """
        self.timeout_callback = callback
        logger.info("Timeout callback registered")

    async def check_timeout(self) -> List[Dict[str, Any]]:
        """
        检查超时工单

        Returns:
            超时工单列表
        """
        timeout_tickets = []

        try:
            async with self.session_factory() as session:
                from database.models import ServiceTicket

                # 查找超时工单
                now = datetime.now()
                stmt = select(ServiceTicket).where(
                    and_(
                        ServiceTicket.status == 'pending',
                        ServiceTicket.timeout_at < now
                    )
                ).order_by(ServiceTicket.requested_at.asc())

                result = await session.execute(stmt)
                tickets = result.scalars().all()

                if not tickets:
                    return []

                logger.info(f"Found {len(tickets)} timeout tickets")

                # 处理每个超时工单
                for ticket in tickets:
                    ticket_info = {
                        'id': ticket.id,
                        'thread_id': ticket.thread_id,
                        'telegram_user_id': ticket.telegram_user_id,
                        'channel': ticket.channel,
                        'requested_at': ticket.requested_at.isoformat() if ticket.requested_at else None,
                        'timeout_at': ticket.timeout_at.isoformat() if ticket.timeout_at else None,
                    }

                    # 更新工单状态
                    ticket.status = 'timeout'
                    ticket.closed_at = datetime.now()

                    timeout_tickets.append(ticket_info)

                    logger.info(
                        f"Ticket {ticket.id} (thread {ticket.thread_id}) marked as timeout"
                    )

                # 提交数据库更新
                await session.commit()

                # 触发回调（发送超时消息）
                if self.timeout_callback:
                    for ticket_info in timeout_tickets:
                        try:
                            await self.timeout_callback(ticket_info)
                        except Exception as e:
                            logger.error(
                                f"Timeout callback failed for ticket {ticket_info['id']}: {e}"
                            )

        except Exception as e:
            logger.error(f"Failed to check timeout tickets: {e}")

        return timeout_tickets

    async def get_timeout_statistics(self) -> Dict[str, Any]:
        """
        获取超时统计信息

        Returns:
            统计数据字典
        """
        try:
            async with self.session_factory() as session:
                from database.models import ServiceTicket
                from sqlalchemy import func

                # 总超时工单数
                stmt_total = select(func.count(ServiceTicket.id)).where(
                    ServiceTicket.status == 'timeout'
                )
                result = await session.execute(stmt_total)
                total_timeout = result.scalar() or 0

                # 今日超时工单数
                today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
                stmt_today = select(func.count(ServiceTicket.id)).where(
                    and_(
                        ServiceTicket.status == 'timeout',
                        ServiceTicket.closed_at >= today_start
                    )
                )
                result = await session.execute(stmt_today)
                today_timeout = result.scalar() or 0

                # 当前待处理工单数
                stmt_pending = select(func.count(ServiceTicket.id)).where(
                    ServiceTicket.status == 'pending'
                )
                result = await session.execute(stmt_pending)
                pending_count = result.scalar() or 0

                return {
                    'total_timeout': total_timeout,
                    'today_timeout': today_timeout,
                    'pending_count': pending_count,
                    'checked_at': datetime.now().isoformat()
                }

        except Exception as e:
            logger.error(f"Failed to get timeout statistics: {e}")
            return {
                'total_timeout': 0,
                'today_timeout': 0,
                'pending_count': 0,
                'checked_at': datetime.now().isoformat(),
                'error': str(e)
            }

    async def get_pending_tickets_with_time_left(self) -> List[Dict[str, Any]]:
        """
        获取待处理工单及剩余时间

        Returns:
            工单列表，包含剩余时间（秒）
        """
        try:
            async with self.session_factory() as session:
                from database.models import ServiceTicket

                stmt = select(ServiceTicket).where(
                    ServiceTicket.status == 'pending'
                ).order_by(ServiceTicket.timeout_at.asc())

                result = await session.execute(stmt)
                tickets = result.scalars().all()

                now = datetime.now()
                ticket_list = []

                for ticket in tickets:
                    time_left = (ticket.timeout_at - now).total_seconds()
                    ticket_list.append({
                        'id': ticket.id,
                        'thread_id': ticket.thread_id,
                        'telegram_user_id': ticket.telegram_user_id,
                        'channel': ticket.channel,
                        'requested_at': ticket.requested_at.isoformat() if ticket.requested_at else None,
                        'timeout_at': ticket.timeout_at.isoformat() if ticket.timeout_at else None,
                        'time_left_seconds': max(0, int(time_left)),
                        'is_overdue': time_left < 0
                    })

                return ticket_list

        except Exception as e:
            logger.error(f"Failed to get pending tickets with time left: {e}")
            return []
