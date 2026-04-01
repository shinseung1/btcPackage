from enum import Enum


class AppMode(str, Enum):
    """실행 모드"""
    DETECT_ONLY = "DETECT_ONLY"   # 신호 감지만
    PAPER_TRADE = "PAPER_TRADE"   # 모의투자
    LIVE_TRADE = "LIVE_TRADE"     # 실거래


class SignalType(str, Enum):
    """매매 신호 유형"""
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


class OrderSide(str, Enum):
    """주문 방향"""
    BUY = "BUY"
    SELL = "SELL"


class OrderType(str, Enum):
    """주문 유형"""
    MARKET = "MARKET"
    LIMIT = "LIMIT"


class OrderStatus(str, Enum):
    """주문 상태"""
    PENDING = "PENDING"
    FILLED = "FILLED"
    CANCELLED = "CANCELLED"
    FAILED = "FAILED"


class PositionStatus(str, Enum):
    """포지션 상태"""
    OPEN = "OPEN"
    CLOSED = "CLOSED"


class ExchangeId(str, Enum):
    """지원 거래소"""
    UPBIT = "upbit"
    BINANCE = "binance"


class Timeframe(str, Enum):
    """캔들 타임프레임"""
    M1 = "1m"
    M5 = "5m"
    M15 = "15m"
    H1 = "1h"
    H4 = "4h"
    D1 = "1d"
