from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from .database import Base

def utcnow():
    return datetime.now(timezone.utc)

class VisitorSession(Base):
    __tablename__ = "visitor_sessions"
    id = Column(Integer, primary_key=True)
    token_hash = Column(String(64), unique=True, index=True, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    numbers = relationship("VirtualNumber", back_populates="session")

class VirtualNumber(Base):
    __tablename__ = "virtual_numbers"
    id = Column(Integer, primary_key=True)
    session_id = Column(Integer, ForeignKey("visitor_sessions.id"), nullable=False, index=True)
    phone_number = Column(String(32), unique=True, nullable=False, index=True)
    country_code = Column(String(8), nullable=False)
    provider_id = Column(String(128), nullable=False)
    status = Column(String(24), default="active", nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    session = relationship("VisitorSession", back_populates="numbers")
    messages = relationship("IncomingMessage", back_populates="number")

class IncomingMessage(Base):
    __tablename__ = "incoming_messages"
    id = Column(Integer, primary_key=True)
    number_id = Column(Integer, ForeignKey("virtual_numbers.id"), nullable=False, index=True)
    provider_message_id = Column(String(128), unique=True, nullable=False)
    sender = Column(String(64), default="")
    body = Column(Text, default="")
    received_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    number = relationship("VirtualNumber", back_populates="messages")
