"""거래소 어댑터 추상 기반 클래스.

모든 거래소 어댑터는 이 인터페이스를 구현해야 한다.
이를 통해 전략/실행 계층은 거래소 종류에 무관하게 동작한다.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from app.enums import OrderSide, OrderType, Timeframe


@dataclass
class Candle:
    """캔들(OHLCV) 데이터"""
    exchange: str
    symbol: str
    timeframe: str
    open: float
    high: float
    low: float
    close: float
    volume: float
    candle_time: datetime


@dataclass
class Ticker:
    """현재가 정보"""
    exchange: str
    symbol: str
    price: float
    volume_24h: float
    timestamp: datetime


@dataclass
class OrderRequest:
    """주문 요청 DTO"""
    symbol: str
    side: OrderSide
    order_type: OrderType
    quantity: float
    price: Optional[float] = None  # 지정가 주문 시 필요


@dataclass
class OrderResult:
    """주문 결과 DTO"""
    exchange_order_id: str
    symbol: str
    side: OrderSide
    order_type: OrderType
    quantity: float
    price: float
    status: str
    raw: dict = field(default_factory=dict)


class BaseExchange(ABC):
    """거래소 어댑터 인터페이스"""

    @property
    @abstractmethod
    def exchange_id(self) -> str: ...

    @abstractmethod
    def get_ticker(self, symbol: str) -> Ticker:
        """현재가 조회"""
        ...

    @abstractmethod
    def get_candles(
        self, symbol: str, timeframe: Timeframe, count: int = 200
    ) -> list[Candle]:
        """캔들 데이터 조회 (최신순 정렬, count개)"""
        ...

    @abstractmethod
    def place_order(self, request: OrderRequest) -> OrderResult:
        """주문 실행 (LIVE_TRADE 모드 전용)"""
        ...

    @abstractmethod
    def get_balance(self) -> dict[str, float]:
        """잔고 조회"""
        ...
