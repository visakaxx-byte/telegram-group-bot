"""
API Routes
REST API endpoints for the Telegram Group Bot system
"""
from fastapi import APIRouter, Depends, HTTPException, Query, Path
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, desc
from typing import List, Optional
from datetime import datetime, timedelta

from ..database.models import (
    Group, Merchant, GroupMember, Message, Conversation,
    Ticket, Staff, KnowledgeDoc
)
from .schemas import (
    GroupResponse, GroupDetailResponse, GroupCreate, GroupUpdate,
    MerchantResponse, GroupMemberResponse,
    MessageResponse, MessageWithMerchant,
    ConversationResponse, ConversationDetailResponse, ConversationUpdate,
    TicketResponse, TicketDetailResponse, TicketCreate, TicketUpdate, TicketAssign,
    StaffResponse, StaffCreate, StaffUpdate,
    ThreadResponse, ThreadReplyRequest,
    StatsOverviewResponse,
    PaginatedResponse, BaseResponse
)
from ..database import get_db
from loguru import logger


router = APIRouter(prefix="/api", tags=["api"])


# ============================================================================
# Group Routes
# ============================================================================

@router.get("/groups", response_model=PaginatedResponse)
async def get_groups(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db)
):
    """Get list of groups with pagination"""
    try:
        # Build query
        query = select(Group)
        if status:
            query = query.where(Group.status == status)

        # Count total
        count_query = select(func.count()).select_from(query.subquery())
        total = await db.scalar(count_query)

        # Get paginated results
        query = query.order_by(desc(Group.created_at))
        query = query.offset((page - 1) * page_size).limit(page_size)
        result = await db.execute(query)
        groups = result.scalars().all()

        return PaginatedResponse(
            total=total or 0,
            page=page,
            page_size=page_size,
            items=[GroupResponse.model_validate(g) for g in groups]
        )
    except Exception as e:
        logger.error(f"Failed to get groups: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/groups/{group_id}", response_model=GroupDetailResponse)
async def get_group_detail(
    group_id: int = Path(..., ge=1),
    db: AsyncSession = Depends(get_db)
):
    """Get group details with statistics"""
    try:
        result = await db.execute(select(Group).where(Group.id == group_id))
        group = result.scalar_one_or_none()
        if not group:
            raise HTTPException(status_code=404, detail="Group not found")

        active_convs = await db.scalar(
            select(func.count()).where(
                and_(Conversation.group_id == group_id, Conversation.status == "active")
            )
        )
        pending_tickets = await db.scalar(
            select(func.count()).where(
                and_(
                    Ticket.conversation_id.in_(
                        select(Conversation.id).where(Conversation.group_id == group_id)
                    ),
                    Ticket.status == "pending"
                )
            )
        )
        total_messages = await db.scalar(
            select(func.count()).where(Message.group_id == group_id)
        )

        group_dict = GroupResponse.model_validate(group).model_dump()
        group_dict.update({
            "active_conversations": active_convs or 0,
            "pending_tickets": pending_tickets or 0,
            "total_messages": total_messages or 0
        })
        return GroupDetailResponse(**group_dict)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get group detail: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/groups/{group_id}/members", response_model=PaginatedResponse)
async def get_group_members(
    group_id: int = Path(..., ge=1),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    active_only: bool = Query(True),
    db: AsyncSession = Depends(get_db)
):
    """Get group members list"""
    try:
        query = select(GroupMember).where(GroupMember.group_id == group_id)
        if active_only:
            query = query.where(GroupMember.is_active == True)

        count_query = select(func.count()).select_from(query.subquery())
        total = await db.scalar(count_query)

        query = query.order_by(desc(GroupMember.joined_at))
        query = query.offset((page - 1) * page_size).limit(page_size)
        result = await db.execute(query)
        members = result.scalars().all()

        items = []
        for member in members:
            merchant_result = await db.execute(
                select(Merchant).where(Merchant.id == member.merchant_id)
            )
            merchant = merchant_result.scalar_one_or_none()
            if merchant:
                items.append({
                    "id": member.id,
                    "merchant": MerchantResponse.model_validate(merchant),
                    "role": member.role,
                    "joined_at": member.joined_at,
                    "is_active": member.is_active
                })

        return PaginatedResponse(
            total=total or 0,
            page=page,
            page_size=page_size,
            items=items
        )
    except Exception as e:
        logger.error(f"Failed to get group members: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# Message Routes
# ============================================================================

@router.get("/messages/group/{group_id}", response_model=PaginatedResponse)
async def get_group_messages(
    group_id: int = Path(..., ge=1),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db)
):
    """Get messages from a group"""
    try:
        query = select(Message).where(Message.group_id == group_id)
        count_query = select(func.count()).select_from(query.subquery())
        total = await db.scalar(count_query)

        query = query.order_by(desc(Message.created_at))
        query = query.offset((page - 1) * page_size).limit(page_size)
        result = await db.execute(query)
        messages = result.scalars().all()

        return PaginatedResponse(
            total=total or 0,
            page=page,
            page_size=page_size,
            items=[MessageResponse.model_validate(m) for m in messages]
        )
    except Exception as e:
        logger.error(f"Failed to get group messages: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/messages/private/{user_id}", response_model=PaginatedResponse)
async def get_private_messages(
    user_id: int = Path(..., ge=1),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db)
):
    """Get private messages with a user"""
    try:
        query = select(Message).where(Message.merchant_id == user_id)
        count_query = select(func.count()).select_from(query.subquery())
        total = await db.scalar(count_query)

        query = query.order_by(desc(Message.created_at))
        query = query.offset((page - 1) * page_size).limit(page_size)
        result = await db.execute(query)
        messages = result.scalars().all()

        return PaginatedResponse(
            total=total or 0,
            page=page,
            page_size=page_size,
            items=[MessageResponse.model_validate(m) for m in messages]
        )
    except Exception as e:
        logger.error(f"Failed to get private messages: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# Conversation/Thread Routes
# ============================================================================

@router.get("/threads", response_model=PaginatedResponse)
async def get_threads(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[str] = Query(None),
    mode: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db)
):
    """Get conversation threads"""
    try:
        query = select(Conversation)
        if status:
            query = query.where(Conversation.status == status)
        if mode:
            query = query.where(Conversation.mode == mode)

        count_query = select(func.count()).select_from(query.subquery())
        total = await db.scalar(count_query)

        query = query.order_by(desc(Conversation.last_message_at))
        query = query.offset((page - 1) * page_size).limit(page_size)
        result = await db.execute(query)
        conversations = result.scalars().all()

        return PaginatedResponse(
            total=total or 0,
            page=page,
            page_size=page_size,
            items=[ConversationResponse.model_validate(c) for c in conversations]
        )
    except Exception as e:
        logger.error(f"Failed to get threads: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/threads/{thread_id}/reply", response_model=BaseResponse)
async def reply_to_thread(
    thread_id: int = Path(..., ge=1),
    request: ThreadReplyRequest = None,
    db: AsyncSession = Depends(get_db)
):
    """Send manual reply to a conversation thread"""
    try:
        result = await db.execute(
            select(Conversation).where(Conversation.id == thread_id)
        )
        conversation = result.scalar_one_or_none()
        if not conversation:
            raise HTTPException(status_code=404, detail="Thread not found")

        # TODO: Implement actual message sending via bot
        logger.info(f"Manual reply to thread {thread_id}: {request.content if request else 'No content'}")

        return BaseResponse(success=True, message="Reply sent successfully")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to reply to thread: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# Ticket Routes
# ============================================================================

@router.get("/tickets", response_model=PaginatedResponse)
async def get_tickets(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[str] = Query(None),
    priority: Optional[str] = Query(None),
    assigned_to: Optional[int] = Query(None),
    db: AsyncSession = Depends(get_db)
):
    """Get tickets list"""
    try:
        query = select(Ticket)
        if status:
            query = query.where(Ticket.status == status)
        if priority:
            query = query.where(Ticket.priority == priority)
        if assigned_to:
            query = query.where(Ticket.assigned_to == assigned_to)

        count_query = select(func.count()).select_from(query.subquery())
        total = await db.scalar(count_query)

        query = query.order_by(desc(Ticket.created_at))
        query = query.offset((page - 1) * page_size).limit(page_size)
        result = await db.execute(query)
        tickets = result.scalars().all()

        return PaginatedResponse(
            total=total or 0,
            page=page,
            page_size=page_size,
            items=[TicketResponse.model_validate(t) for t in tickets]
        )
    except Exception as e:
        logger.error(f"Failed to get tickets: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/tickets/{ticket_id}/assign", response_model=BaseResponse)
async def assign_ticket(
    ticket_id: int = Path(..., ge=1),
    request: TicketAssign = None,
    db: AsyncSession = Depends(get_db)
):
    """Assign ticket to staff member"""
    try:
        result = await db.execute(select(Ticket).where(Ticket.id == ticket_id))
        ticket = result.scalar_one_or_none()
        if not ticket:
            raise HTTPException(status_code=404, detail="Ticket not found")

        if request and request.staff_id:
            ticket.assigned_to = request.staff_id
            ticket.status = "assigned"
            await db.commit()

        return BaseResponse(success=True, message="Ticket assigned successfully")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to assign ticket: {e}")
        await db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# Staff Routes
# ============================================================================

@router.get("/staff", response_model=List[StaffResponse])
async def get_staff(
    status: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db)
):
    """Get staff list"""
    try:
        query = select(Staff)
        if status:
            query = query.where(Staff.status == status)

        result = await db.execute(query)
        staff_list = result.scalars().all()

        return [StaffResponse.model_validate(s) for s in staff_list]
    except Exception as e:
        logger.error(f"Failed to get staff: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# Statistics Routes
# ============================================================================

@router.get("/stats/overview", response_model=StatsOverviewResponse)
async def get_stats_overview(db: AsyncSession = Depends(get_db)):
    """Get overview statistics"""
    try:
        total_groups = await db.scalar(select(func.count()).select_from(Group))
        active_groups = await db.scalar(
            select(func.count()).where(Group.status == "active")
        )
        total_merchants = await db.scalar(select(func.count()).select_from(Merchant))
        active_conversations = await db.scalar(
            select(func.count()).where(Conversation.status == "active")
        )
        pending_tickets = await db.scalar(
            select(func.count()).where(Ticket.status == "pending")
        )
        total_messages_today = await db.scalar(
            select(func.count()).where(
                Message.created_at >= datetime.utcnow().replace(hour=0, minute=0, second=0)
            )
        )

        return StatsOverviewResponse(
            total_groups=total_groups or 0,
            active_groups=active_groups or 0,
            total_merchants=total_merchants or 0,
            active_conversations=active_conversations or 0,
            pending_tickets=pending_tickets or 0,
            total_messages_today=total_messages_today or 0
        )
    except Exception as e:
        logger.error(f"Failed to get stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))
