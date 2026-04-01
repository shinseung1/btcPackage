"""모의투자(Paper Wallet) 엔진.

실제 거래소 호출 없이 가상 잔고로 매수/매도를 시뮬레이션.
"""
import logging
from dataclasses import dataclass, field
from datetime import datetime

from app.enums import OrderSide, PositionStatus
from app.utils.time import now_utc

logger = logging.getLogger(__name__)


@dataclass
class PaperPosition:
    symbol: str
    entry_price: float
    quantity: float           # BTC 수량
    opened_at: datetime = field(default_factory=now_utc)
    stop_loss_price: float = 0.0
    take_profit_price: float = 0.0


@dataclass
class TradeRecord:
    side: OrderSide
    symbol: str
    price: float
    quantity: float
    cash_before: float
    cash_after: float
    realized_pnl: float
    timestamp: datetime = field(default_factory=now_utc)


class PaperWallet:
    """가상 잔고 기반 모의투자 실행기"""

    def __init__(
        self,
        initial_cash: float = 1_000_000.0,
        fee_rate: float = 0.0005,  # 0.05% (업비트 기준)
    ) -> None:
        self._cash = initial_cash
        self._fee_rate = fee_rate
        self._position: PaperPosition | None = None
        self._trades: list[TradeRecord] = []

    @property
    def cash(self) -> float:
        return self._cash

    @property
    def position(self) -> PaperPosition | None:
        return self._position

    @property
    def has_position(self) -> bool:
        return self._position is not None

    def buy(
        self,
        symbol: str,
        price: float,
        amount_krw: float,
        stop_loss_price: float = 0.0,
        take_profit_price: float = 0.0,
    ) -> TradeRecord | None:
        """매수 시뮬레이션.

        Args:
            symbol: 심볼
            price: 현재가
            amount_krw: 매수 금액(KRW)
            stop_loss_price: 손절가 (0이면 미설정)
            take_profit_price: 익절가 (0이면 미설정)
        """
        if self.has_position:
            logger.warning("[PaperWallet] Already in position — skipping buy")
            return None
        if amount_krw > self._cash:
            amount_krw = self._cash
        if amount_krw <= 0:
            return None

        fee = amount_krw * self._fee_rate
        actual_amount = amount_krw - fee
        quantity = actual_amount / price
        cash_before = self._cash
        self._cash -= amount_krw

        self._position = PaperPosition(
            symbol=symbol,
            entry_price=price,
            quantity=quantity,
            stop_loss_price=stop_loss_price,
            take_profit_price=take_profit_price,
        )
        record = TradeRecord(
            side=OrderSide.BUY,
            symbol=symbol,
            price=price,
            quantity=quantity,
            cash_before=cash_before,
            cash_after=self._cash,
            realized_pnl=0.0,
        )
        self._trades.append(record)
        logger.info(
            "[PaperWallet] BUY %.6f %s @ %.0f (fee=%.0f, cash=%.0f)",
            quantity, symbol, price, fee, self._cash,
        )
        return record

    def sell(self, symbol: str, price: float) -> TradeRecord | None:
        """매도 시뮬레이션 (전량)"""
        if not self.has_position:
            logger.warning("[PaperWallet] No position to sell")
            return None

        pos = self._position
        proceeds = pos.quantity * price
        fee = proceeds * self._fee_rate
        net_proceeds = proceeds - fee
        realized_pnl = net_proceeds - (pos.quantity * pos.entry_price)
        cash_before = self._cash
        self._cash += net_proceeds
        self._position = None

        record = TradeRecord(
            side=OrderSide.SELL,
            symbol=symbol,
            price=price,
            quantity=pos.quantity,
            cash_before=cash_before,
            cash_after=self._cash,
            realized_pnl=realized_pnl,
        )
        self._trades.append(record)
        logger.info(
            "[PaperWallet] SELL %.6f %s @ %.0f (pnl=%.0f, cash=%.0f)",
            pos.quantity, symbol, price, realized_pnl, self._cash,
        )
        return record

    def check_stop_loss_take_profit(self, current_price: float) -> str | None:
        """손절/익절 조건 확인. 해당 시 'stop_loss' 또는 'take_profit' 반환."""
        if not self.has_position:
            return None
        pos = self._position
        if pos.stop_loss_price > 0 and current_price <= pos.stop_loss_price:
            logger.info(
                "[PaperWallet] STOP LOSS triggered @ %.0f (entry=%.0f)",
                current_price, pos.entry_price,
            )
            return "stop_loss"
        if pos.take_profit_price > 0 and current_price >= pos.take_profit_price:
            logger.info(
                "[PaperWallet] TAKE PROFIT triggered @ %.0f (entry=%.0f)",
                current_price, pos.entry_price,
            )
            return "take_profit"
        return None

    def unrealized_pnl(self, current_price: float) -> float:
        """미실현 손익"""
        if not self.has_position:
            return 0.0
        pos = self._position
        return (current_price - pos.entry_price) * pos.quantity

    def portfolio_value(self, current_price: float) -> float:
        """총 포트폴리오 가치 (현금 + 평가금액)"""
        btc_value = (self._position.quantity * current_price) if self.has_position else 0.0
        return self._cash + btc_value

    def summary(self, current_price: float) -> dict:
        total_pnl = sum(t.realized_pnl for t in self._trades)
        return {
            "cash": self._cash,
            "has_position": self.has_position,
            "portfolio_value": self.portfolio_value(current_price),
            "unrealized_pnl": self.unrealized_pnl(current_price),
            "total_realized_pnl": total_pnl,
            "trade_count": len(self._trades),
        }
