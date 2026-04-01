"""SQLAlchemy ORM 모델.

테이블 정의: candles, signals, orders, positions, audit_logs
"""
from datetime import datetime

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.sql import func


class Base(DeclarativeBase):
    pass


class CandleModel(Base):
    __tablename__ = "candles"
    __table_args__ = (
        UniqueConstraint("exchange", "symbol", "timeframe", "candle_time", name="uq_candle"),
        Index("ix_candle_symbol_time", "symbol", "timeframe", "candle_time"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    exchange = Column(String(20), nullable=False)
    symbol = Column(String(20), nullable=False)
    timeframe = Column(String(5), nullable=False)
    open = Column(Float, nullable=False)
    high = Column(Float, nullable=False)
    low = Column(Float, nullable=False)
    close = Column(Float, nullable=False)
    volume = Column(Float, nullable=False)
    candle_time = Column(DateTime, nullable=False)
    created_at = Column(DateTime, server_default=func.now())


class SignalModel(Base):
    __tablename__ = "signals"
    __table_args__ = (
        Index("ix_signal_symbol_time", "symbol", "created_at"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    exchange = Column(String(20), nullable=False)
    symbol = Column(String(20), nullable=False)
    strategy_name = Column(String(50), nullable=False)
    signal_type = Column(String(10), nullable=False)   # BUY / SELL / HOLD
    signal_strength = Column(Float, default=0.0)
    price = Column(Float, nullable=False)
    reason = Column(Text)
    created_at = Column(DateTime, server_default=func.now())


class OrderModel(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    exchange = Column(String(20), nullable=False)
    symbol = Column(String(20), nullable=False)
    mode = Column(String(20), nullable=False)          # DETECT_ONLY / PAPER_TRADE / LIVE_TRADE
    side = Column(String(5), nullable=False)           # BUY / SELL
    order_type = Column(String(10), nullable=False)    # MARKET / LIMIT
    quantity = Column(Float, nullable=False)
    price = Column(Float)
    status = Column(String(20), nullable=False)
    exchange_order_id = Column(String(100))
    error_message = Column(Text)
    created_at = Column(DateTime, server_default=func.now())


class PositionModel(Base):
    __tablename__ = "positions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    exchange = Column(String(20), nullable=False)
    symbol = Column(String(20), nullable=False)
    avg_entry_price = Column(Float, nullable=False)
    quantity = Column(Float, nullable=False)
    realized_pnl = Column(Float, default=0.0)
    unrealized_pnl = Column(Float, default=0.0)
    status = Column(String(10), nullable=False)        # OPEN / CLOSED
    opened_at = Column(DateTime, nullable=False)
    closed_at = Column(DateTime)


class AuditLogModel(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_type = Column(String(30), nullable=False)
    message = Column(Text, nullable=False)
    level = Column(String(10), nullable=False, default="INFO")
    created_at = Column(DateTime, server_default=func.now())
