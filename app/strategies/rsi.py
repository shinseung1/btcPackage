"""RSI 기반 과매수/과매도 전략.

RSI < 30: 과매도 → BUY 후보
RSI > 70: 과매수 → SELL 후보
"""
import logging

import pandas as pd

from app.enums import SignalType
from app.strategies.base import BaseStrategy, Signal
from app.utils.indicators import rsi

logger = logging.getLogger(__name__)


class RSIStrategy(BaseStrategy):
    """RSI 과매수/과매도 전략.

    Args:
        period: RSI 계산 기간 (default: 14)
        oversold: 과매도 기준값 (default: 30)
        overbought: 과매수 기준값 (default: 70)
    """

    def __init__(
        self,
        period: int = 14,
        oversold: float = 30.0,
        overbought: float = 70.0,
    ) -> None:
        self._period = period
        self._oversold = oversold
        self._overbought = overbought

    @property
    def name(self) -> str:
        return f"RSI({self._period})"

    def evaluate(self, df: pd.DataFrame) -> Signal:
        min_candles = self._period * 2
        if df.empty or len(df) < min_candles:
            price = float(df["close"].iloc[-1]) if not df.empty else 0.0
            return self._insufficient_data(
                price,
                f"Not enough candles (need {min_candles}, got {len(df)})",
            )

        close = df["close"]
        rsi_series = rsi(close, self._period)
        curr_rsi = float(rsi_series.iloc[-1])
        prev_rsi = float(rsi_series.iloc[-2])
        current_price = float(close.iloc[-1])

        if prev_rsi < self._oversold and curr_rsi >= self._oversold:
            # 과매도 구간에서 반등 → BUY
            strength = (self._oversold - min(prev_rsi, curr_rsi)) / self._oversold
            logger.info(
                "[%s] OVERSOLD recovery — RSI=%.1f→%.1f, price=%.0f",
                self.name, prev_rsi, curr_rsi, current_price,
            )
            return Signal(
                strategy_name=self.name,
                signal_type=SignalType.BUY,
                price=current_price,
                reason=f"RSI oversold recovery: {prev_rsi:.1f} → {curr_rsi:.1f} (threshold={self._oversold})",
                signal_strength=min(strength, 1.0),
                metadata={"rsi": curr_rsi, "prev_rsi": prev_rsi},
            )

        elif prev_rsi > self._overbought and curr_rsi <= self._overbought:
            # 과매수 구간에서 하락 → SELL
            strength = (max(prev_rsi, curr_rsi) - self._overbought) / (100 - self._overbought)
            logger.info(
                "[%s] OVERBOUGHT drop — RSI=%.1f→%.1f, price=%.0f",
                self.name, prev_rsi, curr_rsi, current_price,
            )
            return Signal(
                strategy_name=self.name,
                signal_type=SignalType.SELL,
                price=current_price,
                reason=f"RSI overbought drop: {prev_rsi:.1f} → {curr_rsi:.1f} (threshold={self._overbought})",
                signal_strength=min(strength, 1.0),
                metadata={"rsi": curr_rsi, "prev_rsi": prev_rsi},
            )

        return Signal(
            strategy_name=self.name,
            signal_type=SignalType.HOLD,
            price=current_price,
            reason=f"RSI={curr_rsi:.1f} (oversold<{self._oversold}, overbought>{self._overbought})",
            signal_strength=0.0,
            metadata={"rsi": curr_rsi},
        )
