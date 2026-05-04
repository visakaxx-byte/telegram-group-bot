"""
Database models using SQLAlchemy
"""
from datetime import datetime
from sqlalchemy import (
    BigInteger, Boolean, Column, DateTime, ForeignKey, Integer,
    String, Text, ARRAY, JSON, CheckConstraint, UniqueConstraint
)
from sqlalchemy.orm import relationship

from .connection import Base


class Group(Base):
    """Telegram groups"""
    __tablename__ = "groups"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    telegram_group_id = Column(BigInteger, unique=True, nullable=False, index=True)
    title = Column(String(255), nullable=False)
    description = Column(Text)
    invite_link = Column(Text)
    member_count = Column(Integer, default=0)
    status = Column(String(20), default="active", index=True)
    bot_is_admin = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    members = relationship("GroupMember", back_populates="group", cascade="all, delete-orphan")
    messages = relationship("Message", back_populates="group", cascade="all, delete-orphan")
    conversations = relationship("Conversation", back_populates="group", cascade="all, delete-orphan")

    __table_args__ = (
        CheckConstraint("status IN ('active', 'archived', 'deleted')", name="groups_status_check"),
    )


class Merchant(Base):
    """Merchants/customers"""
    __tablename__ = "merchants"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    telegram_user_id = Column(BigInteger, unique=True, nullable=False, index=True)
    username = Column(String(255), index=True)
    first_name = Column(String(255))
    last_name = Column(String(255))
    phone = Column(String(50))
    language_code = Column(String(10), default="ru")
    status = Column(String(20), default="active", index=True)
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    group_memberships = relationship("GroupMember", back_populates="merchant", cascade="all, delete-orphan")
    messages = relationship("Message", back_populates="merchant")
    conversations = relationship("Conversation", back_populates="merchant")
    tickets = relationship("Ticket", back_populates="merchant")

    __table_args__ = (
        CheckConstraint("status IN ('active', 'blocked', 'deleted')", name="merchants_status_check"),
    )


class GroupMember(Base):
    """Group membership"""
    __tablename__ = "group_members"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    group_id = Column(BigInteger, ForeignKey("groups.id", ondelete="CASCADE"), nullable=False, index=True)
    merchant_id = Column(BigInteger, ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(String(20), default="member")
    joined_at = Column(DateTime, default=datetime.utcnow)
    left_at = Column(DateTime)
    is_active = Column(Boolean, default=True, index=True)

    # Relationships
    group = relationship("Group", back_populates="members")
    merchant = relationship("Merchant", back_populates="group_memberships")

    __table_args__ = (
        UniqueConstraint("group_id", "merchant_id", name="uq_group_merchant"),
        CheckConstraint("role IN ('member', 'admin', 'owner')", name="group_members_role_check"),
    )


class Message(Base):
    """Messages"""
    __tablename__ = "messages"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    telegram_message_id = Column(BigInteger, nullable=False)
    group_id = Column(BigInteger, ForeignKey("groups.id", ondelete="CASCADE"), nullable=False, index=True)
    merchant_id = Column(BigInteger, ForeignKey("merchants.id", ondelete="SET NULL"), index=True)
    conversation_id = Column(BigInteger, ForeignKey("conversations.id", ondelete="CASCADE"), index=True)
    content = Column(Text, nullable=False)
    message_type = Column(String(20), default="text")
    is_bot_message = Column(Boolean, default=False)
    is_reply = Column(Boolean, default=False)
    reply_to_message_id = Column(BigInteger)
    metadata = Column(JSON)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    # Relationships
    group = relationship("Group", back_populates="messages")
    merchant = relationship("Merchant", back_populates="messages")
    conversation = relationship("Conversation", back_populates="messages")

    __table_args__ = (
        CheckConstraint("message_type IN ('text', 'photo', 'document', 'sticker', 'video', 'voice')",
                       name="messages_type_check"),
    )


class Conversation(Base):
    """Conversations"""
    __tablename__ = "conversations"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    group_id = Column(BigInteger, ForeignKey("groups.id", ondelete="CASCADE"), nullable=False, index=True)
    merchant_id = Column(BigInteger, ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(String(20), default="active", index=True)
    mode = Column(String(20), default="auto", index=True)
    assigned_to = Column(String(255))
    started_at = Column(DateTime, default=datetime.utcnow)
    last_message_at = Column(DateTime, default=datetime.utcnow)
    ended_at = Column(DateTime)
    message_count = Column(Integer, default=0)
    context = Column(JSON)

    # Relationships
    group = relationship("Group", back_populates="conversations")
    merchant = relationship("Merchant", back_populates="conversations")
    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan")
    tickets = relationship("Ticket", back_populates="conversation")

    __table_args__ = (
        CheckConstraint("status IN ('active', 'paused', 'completed', 'archived')",
                       name="conversations_status_check"),
        CheckConstraint("mode IN ('auto', 'manual', 'hybrid')", name="conversations_mode_check"),
    )


class Ticket(Base):
    """Service tickets"""
    __tablename__ = "tickets"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    conversation_id = Column(BigInteger, ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True)
    merchant_id = Column(BigInteger, ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False, index=True)
    group_id = Column(BigInteger, ForeignKey("groups.id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(String(20), default="pending", index=True)
    priority = Column(String(20), default="normal")
    assigned_to = Column(String(255))
    request_message = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    claimed_at = Column(DateTime)
    resolved_at = Column(DateTime)
    timeout_at = Column(DateTime)

    # Relationships
    conversation = relationship("Conversation", back_populates="tickets")
    merchant = relationship("Merchant", back_populates="tickets")

    __table_args__ = (
        CheckConstraint("status IN ('pending', 'claimed', 'in_progress', 'resolved', 'timeout', 'cancelled')",
                       name="tickets_status_check"),
        CheckConstraint("priority IN ('low', 'normal', 'high', 'urgent')", name="tickets_priority_check"),
    )


class KnowledgeDoc(Base):
    """Knowledge base documents"""
    __tablename__ = "knowledge_docs"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    title = Column(String(255), nullable=False)
    content = Column(Text, nullable=False)
    category = Column(String(100))
    language = Column(String(10), default="zh")
    tags = Column(ARRAY(String))
    status = Column(String(20), default="active")
    version = Column(Integer, default=1)
    created_by = Column(String(255))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        CheckConstraint("status IN ('active', 'archived', 'draft')", name="knowledge_docs_status_check"),
    )


class SystemLog(Base):
    """System logs"""
    __tablename__ = "system_logs"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    level = Column(String(50), nullable=False)
    module = Column(String(100), nullable=False)
    message = Column(Text, nullable=False)
    context = Column(JSON)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    __table_args__ = (
        CheckConstraint("level IN ('DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL')",
                       name="system_logs_level_check"),
    )
