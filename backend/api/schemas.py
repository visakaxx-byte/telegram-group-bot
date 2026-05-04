"""
API Request/Response Schemas
Pydantic models for API validation and serialization
"""
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, ConfigDict


# ============================================================================
# Base Schemas
# ============================================================================

class BaseResponse(BaseModel):
    """Base response model"""
    success: bool = True
    message: Optional[str] = None


class PaginationParams(BaseModel):
    """Pagination parameters"""
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)


class PaginatedResponse(BaseModel):
    """Paginated response wrapper"""
    total: int
    page: int
    page_size: int
    items: List[Any]


# ============================================================================
# Group Schemas
# ============================================================================

class GroupBase(BaseModel):
    """Group base schema"""
    telegram_group_id: int
    title: str
    description: Optional[str] = None
    invite_link: Optional[str] = None


class GroupCreate(GroupBase):
    """Create group request"""
    pass


class GroupUpdate(BaseModel):
    """Update group request"""
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None


class GroupResponse(GroupBase):
    """Group response"""
    id: int
    member_count: int
    status: str
    bot_is_admin: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class GroupDetailResponse(GroupResponse):
    """Group detail with statistics"""
    active_conversations: int = 0
    pending_tickets: int = 0
    total_messages: int = 0


# ============================================================================
# Merchant Schemas
# ============================================================================

class MerchantBase(BaseModel):
    """Merchant base schema"""
    telegram_user_id: int
    username: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    phone: Optional[str] = None
    language_code: str = "ru"


class MerchantCreate(MerchantBase):
    """Create merchant request"""
    pass


class MerchantResponse(MerchantBase):
    """Merchant response"""
    id: int
    status: str
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class GroupMemberResponse(BaseModel):
    """Group member response"""
    id: int
    merchant: MerchantResponse
    role: str
    joined_at: datetime
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


# ============================================================================
# Message Schemas
# ============================================================================

class MessageBase(BaseModel):
    """Message base schema"""
    content: str
    message_type: str = "text"
    metadata: Optional[Dict[str, Any]] = None


class MessageCreate(MessageBase):
    """Create message request"""
    telegram_message_id: int
    group_id: int
    merchant_id: Optional[int] = None
    conversation_id: Optional[int] = None
    is_bot_message: bool = False
    is_reply: bool = False
    reply_to_message_id: Optional[int] = None


class MessageResponse(MessageBase):
    """Message response"""
    id: int
    telegram_message_id: int
    group_id: int
    merchant_id: Optional[int] = None
    conversation_id: Optional[int] = None
    is_bot_message: bool
    is_reply: bool
    reply_to_message_id: Optional[int] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MessageWithMerchant(MessageResponse):
    """Message with merchant info"""
    merchant: Optional[MerchantResponse] = None


# ============================================================================
# Conversation Schemas
# ============================================================================

class ConversationBase(BaseModel):
    """Conversation base schema"""
    mode: str = "auto"  # auto/manual/hybrid


class ConversationCreate(ConversationBase):
    """Create conversation request"""
    group_id: int
    merchant_id: int


class ConversationUpdate(BaseModel):
    """Update conversation request"""
    mode: Optional[str] = None
    status: Optional[str] = None


class ConversationResponse(ConversationBase):
    """Conversation response"""
    id: int
    group_id: int
    merchant_id: int
    status: str
    message_count: int
    last_message_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ConversationDetailResponse(ConversationResponse):
    """Conversation detail with merchant and recent messages"""
    merchant: MerchantResponse
    recent_messages: List[MessageResponse] = []


# ============================================================================
# Ticket Schemas
# ============================================================================

class TicketBase(BaseModel):
    """Ticket base schema"""
    priority: str = "normal"  # low/normal/high/urgent


class TicketCreate(TicketBase):
    """Create ticket request"""
    conversation_id: int
    trigger_type: str  # manual_request/auto_escalation/timeout
    trigger_message_id: Optional[int] = None


class TicketUpdate(BaseModel):
    """Update ticket request"""
    status: Optional[str] = None
    priority: Optional[str] = None
    notes: Optional[str] = None


class TicketAssign(BaseModel):
    """Assign ticket request"""
    staff_id: int


class TicketResponse(TicketBase):
    """Ticket response"""
    id: int
    conversation_id: int
    trigger_type: str
    trigger_message_id: Optional[int] = None
    status: str
    assigned_to: Optional[int] = None
    notes: Optional[str] = None
    created_at: datetime
    assigned_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class TicketDetailResponse(TicketResponse):
    """Ticket detail with conversation and merchant"""
    conversation: ConversationResponse
    merchant: MerchantResponse
    assigned_staff: Optional["StaffResponse"] = None


# ============================================================================
# Thread Schemas
# ============================================================================

class ThreadResponse(BaseModel):
    """Thread response (conversation with context)"""
    id: int
    group_id: int
    merchant_id: int
    merchant: MerchantResponse
    mode: str
    status: str
    message_count: int
    last_message_at: Optional[datetime] = None
    has_pending_ticket: bool = False
    ticket_id: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)


class ThreadReplyRequest(BaseModel):
    """Thread reply request"""
    content: str
    staff_id: int


class ThreadReplyResponse(BaseResponse):
    """Thread reply response"""
    message_id: int
    telegram_message_id: int


# ============================================================================
# Staff Schemas
# ============================================================================

class StaffBase(BaseModel):
    """Staff base schema"""
    name: str
    telegram_user_id: Optional[int] = None
    role: str = "agent"  # agent/supervisor/admin


class StaffCreate(StaffBase):
    """Create staff request"""
    pass


class StaffUpdate(BaseModel):
    """Update staff request"""
    name: Optional[str] = None
    role: Optional[str] = None
    status: Optional[str] = None


class StaffResponse(StaffBase):
    """Staff response"""
    id: int
    status: str
    active_tickets: int = 0
    total_resolved: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ============================================================================
# Statistics Schemas
# ============================================================================

class OverviewStats(BaseModel):
    """Overview statistics"""
    total_groups: int
    active_groups: int
    total_merchants: int
    active_conversations: int
    pending_tickets: int
    total_messages_today: int
    auto_reply_rate: float
    avg_response_time_minutes: float


class GroupStats(BaseModel):
    """Group statistics"""
    group_id: int
    group_title: str
    member_count: int
    message_count: int
    active_conversations: int
    pending_tickets: int


class TicketStats(BaseModel):
    """Ticket statistics"""
    date: str
    status: str
    priority: str
    count: int
    avg_resolution_minutes: float


class StaffPerformance(BaseModel):
    """Staff performance statistics"""
    staff_id: int
    staff_name: str
    active_tickets: int
    resolved_today: int
    resolved_total: int
    avg_resolution_minutes: float


# ============================================================================
# WebSocket Schemas
# ============================================================================

class WSMessage(BaseModel):
    """WebSocket message"""
    event: str
    data: Dict[str, Any]
    timestamp: datetime = Field(default_factory=datetime.now)


class WSNewMessage(BaseModel):
    """WebSocket new message event"""
    message_id: int
    group_id: int
    merchant_id: Optional[int] = None
    content: str
    is_bot_message: bool
    created_at: datetime


class WSNewTicket(BaseModel):
    """WebSocket new ticket event"""
    ticket_id: int
    conversation_id: int
    merchant_id: int
    merchant_name: str
    priority: str
    trigger_type: str
    created_at: datetime


class WSTicketAssigned(BaseModel):
    """WebSocket ticket assigned event"""
    ticket_id: int
    staff_id: int
    staff_name: str
    assigned_at: datetime


class WSTicketTimeout(BaseModel):
    """WebSocket ticket timeout event"""
    ticket_id: int
    conversation_id: int
    created_at: datetime
    elapsed_minutes: int


class WSThreadUpdated(BaseModel):
    """WebSocket thread updated event"""
    conversation_id: int
    mode: str
    status: str
    last_message_at: datetime
