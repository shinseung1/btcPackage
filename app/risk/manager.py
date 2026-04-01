"""리스크 관리 모듈.

주문 실행 전 안전성 검증:
- 1회 최대 매수 금액
- 일 최대 손실 한도
- 중복 주문 방지
- 포지션 보유 중 추가 진입 제한
"""
import logging
from dataclasses import dataclass, field
from datetime import date
from typing import Optional

from app.enums import SignalType
from app.strategies.base import Signal

logger = logging.getLogger(__name__)


@dataclass
class RiskConfig:
    max_buy_amount: float = 100_000.0
    stop_loss_pct: float = 0.02
    take_profit_pct: float = 0.03
    max_daily_loss: float = 50_000.0
    allow_add_position: bool = False  # 보유 중 추가 진입 허용 여부


@dataclass
class RiskState:
    """리스크 관리 상태 (런타임 추적)"""
    daily_loss: float = 0.0
    daily_loss_date: Optional[date] = None
    has_position: bool = False
    last_signal_type: Optional[SignalType] = None


@dataclass
class RiskCheckResult:
    allowed: bool
    reason: str
    adjusted_amount: float = 0.0


class RiskManager:
    """주문 허용 여부 검증 및 리스크 파라미터 계산"""

    def __init__(self, config: RiskConfig) -> None:
        self._config = config
        self._state = RiskState()

    def check(
        self, signal: Signal, available_cash: float
    ) -> RiskCheckResult:
        """신호에 대해 리스크 검사 수행.

        Args:
            signal: 전략에서 생성된 매매 신호
            available_cash: 현재 사용 가능한 현금

        Returns:
            RiskCheckResult (allowed, reason, adjusted_amount)
        """
        # 일 손실 한도 초기화 (날짜 변경 시)
        today = date.today()
        if self._state.daily_loss_date != today:
            self._state.daily_loss = 0.0
            self._state.daily_loss_date = today

        # HOLD 신호 → 검사 불필요
        if signal.signal_type == SignalType.HOLD:
            return RiskCheckResult(allowed=False, reason="HOLD signal — no action")

        # 일 최대 손실 초과
        if self._state.daily_loss >= self._config.max_daily_loss:
            return RiskCheckResult(
                allowed=False,
                reason=f"Daily loss limit reached: {self._state.daily_loss:.0f} / {self._config.max_daily_loss:.0f}",
            )

        # 매수 신호 검사
        if signal.signal_type == SignalType.BUY:
            if self._state.has_position and not self._config.allow_add_position:
                return RiskCheckResult(
                    allowed=False,
                    reason="Already in position — add position disabled",
                )
            buy_amount = min(self._config.max_buy_amount, available_cash)
            if buy_amount <= 0:
                return RiskCheckResult(
                    allowed=False, reason="Insufficient cash"
                )
            return RiskCheckResult(
                allowed=True,
                reason="Risk check passed",
                adjusted_amount=buy_amount,
            )

        # 매도 신호 검사
        if signal.signal_type == SignalType.SELL:
            if not self._state.has_position:
                return RiskCheckResult(
                    allowed=False, reason="No position to sell"
                )
            return RiskCheckResult(
                allowed=True,
                reason="Risk check passed",
                adjusted_amount=0.0,  # 전량 매도
            )

        return RiskCheckResult(allowed=False, reason="Unknown signal type")

    def on_position_opened(self) -> None:
        self._state.has_position = True

    def on_position_closed(self, realized_pnl: float) -> None:
        self._state.has_position = False
        if realized_pnl < 0:
            self._state.daily_loss += abs(realized_pnl)

    def stop_loss_price(self, entry_price: float) -> float:
        return entry_price * (1 - self._config.stop_loss_pct)

    def take_profit_price(self, entry_price: float) -> float:
        return entry_price * (1 + self._config.take_profit_pct)
