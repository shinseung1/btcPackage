"""볼린저 밴드 전략 (Phase 2 고도화 예정).

하단 이탈 후 복귀: BUY
상단 이탈 후 복귀: SELL
"""
import logging

import pandas as pd

from app.enums import SignalType
from app.strategies.base import BaseStrategy, Signal
from app.utils.indicators import bollinger_bands

logger = logging.getLogger(__name__)


class BollingerBandStrategy(BaseStrategy):
    """볼린저 밴드 이탈/복귀 전략.

    Args:
        period: 이동평균 기간 (default: 20)
        std_dev: 표준편차 배수 (default: 2.0)
    """

    def __init__(self, period: int = 20, std_dev: float = 2.0) -> None:
        self._period = period
        self._std_dev = std_dev

    @property
    def name(self) -> str:
        return f"Bollinger({self._period},{self._std_dev})"

    def evaluate(self, df: pd.DataFrame) -> Signal:
        min_candles = self._period + 1
        if df.empty or len(df) < min_candles:
            price = float(df["close"].iloc[-1]) if not df.empty else 0.0
            return self._insufficient_data(
                price,
                f"Not enough candles (need {min_candles}, got {len(df)})",
            )

        close = df["close"]
        upper, middle, lower = bollinger_bands(close, self._period, self._std_dev)
        curr_close = float(close.iloc[-1])
        prev_close = float(close.iloc[-2])
        curr_upper, curr_lower = float(upper.iloc[-1]), float(lower.iloc[-1])
        prev_upper, prev_lower = float(upper.iloc[-2]), float(lower.iloc[-2])

        if prev_close < prev_lower and curr_close >= curr_lower:
            # 하단 밴드 이탈 후 복귀 → BUY
            logger.info("[%s] Lower band recovery — price=%.0f", self.name, curr_close)
            return Signal(
                strategy_name=self.name,
                signal_type=SignalType.BUY,
                price=curr_close,
                reason=f"Lower band recovery: {prev_close:.0f} → {curr_close:.0f} (lower={curr_lower:.0f})",
                signal_strength=0.7,
                metadata={"upper": curr_upper, "lower": curr_lower, "middle": float(middle.iloc[-1])},
            )

        elif prev_close > prev_upper and curr_close <= curr_upper:
            # 상단 밴드 이탈 후 복귀 → SELL
            logger.info("[%s] Upper band reversion — price=%.0f", self.name, curr_close)
            return Signal(
                strategy_name=self.name,
                signal_type=SignalType.SELL,
                price=curr_close,
                reason=f"Upper band reversion: {prev_close:.0f} → {curr_close:.0f} (upper={curr_upper:.0f})",
                signal_strength=0.7,
                metadata={"upper": curr_upper, "lower": curr_lower, "middle": float(middle.iloc[-1])},
            )

        return Signal(
            strategy_name=self.name,
            signal_type=SignalType.HOLD,
            price=curr_close,
            reason=f"Within bands: price={curr_close:.0f}, upper={curr_upper:.0f}, lower={curr_lower:.0f}",
            signal_strength=0.0,
            metadata={"upper": curr_upper, "lower": curr_lower, "middle": float(middle.iloc[-1])},
        )
