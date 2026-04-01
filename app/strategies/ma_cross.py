"""이동평균선 크로스오버 전략.

단기 MA가 장기 MA를 상향 돌파: BUY
단기 MA가 장기 MA를 하향 돌파: SELL
"""
import logging

import pandas as pd

from app.enums import SignalType
from app.strategies.base import BaseStrategy, Signal
from app.utils.indicators import sma

logger = logging.getLogger(__name__)


class MACrossStrategy(BaseStrategy):
    """이동평균선 골든크로스 / 데드크로스 전략.

    Args:
        short_period: 단기 이동평균 기간 (default: 5)
        long_period: 장기 이동평균 기간 (default: 20)
    """

    def __init__(self, short_period: int = 5, long_period: int = 20) -> None:
        if short_period >= long_period:
            raise ValueError("short_period must be less than long_period")
        self._short = short_period
        self._long = long_period

    @property
    def name(self) -> str:
        return f"MA_Cross({self._short},{self._long})"

    def evaluate(self, df: pd.DataFrame) -> Signal:
        if df.empty or len(df) < self._long + 1:
            price = float(df["close"].iloc[-1]) if not df.empty else 0.0
            return self._insufficient_data(
                price,
                f"Not enough candles (need {self._long + 1}, got {len(df)})",
            )

        close = df["close"]
        short_ma = sma(close, self._short)
        long_ma = sma(close, self._long)

        # 현재와 직전 값으로 크로스 판단
        prev_short, curr_short = short_ma.iloc[-2], short_ma.iloc[-1]
        prev_long, curr_long = long_ma.iloc[-2], long_ma.iloc[-1]
        current_price = float(close.iloc[-1])

        if prev_short <= prev_long and curr_short > curr_long:
            # 골든크로스: 단기가 장기를 상향 돌파 → BUY
            gap_pct = (curr_short - curr_long) / curr_long * 100
            logger.info(
                "[%s] GOLDEN CROSS detected — price=%.0f, MA%d=%.0f, MA%d=%.0f",
                self.name, current_price, self._short, curr_short, self._long, curr_long,
            )
            return Signal(
                strategy_name=self.name,
                signal_type=SignalType.BUY,
                price=current_price,
                reason=f"Golden cross: MA{self._short}({curr_short:.0f}) crossed above MA{self._long}({curr_long:.0f})",
                signal_strength=min(abs(gap_pct) / 2.0, 1.0),
                metadata={"short_ma": curr_short, "long_ma": curr_long, "gap_pct": gap_pct},
            )

        elif prev_short >= prev_long and curr_short < curr_long:
            # 데드크로스: 단기가 장기를 하향 돌파 → SELL
            gap_pct = (curr_long - curr_short) / curr_long * 100
            logger.info(
                "[%s] DEAD CROSS detected — price=%.0f, MA%d=%.0f, MA%d=%.0f",
                self.name, current_price, self._short, curr_short, self._long, curr_long,
            )
            return Signal(
                strategy_name=self.name,
                signal_type=SignalType.SELL,
                price=current_price,
                reason=f"Dead cross: MA{self._short}({curr_short:.0f}) crossed below MA{self._long}({curr_long:.0f})",
                signal_strength=min(abs(gap_pct) / 2.0, 1.0),
                metadata={"short_ma": curr_short, "long_ma": curr_long, "gap_pct": gap_pct},
            )

        return Signal(
            strategy_name=self.name,
            signal_type=SignalType.HOLD,
            price=current_price,
            reason=f"No cross: MA{self._short}={curr_short:.0f}, MA{self._long}={curr_long:.0f}",
            signal_strength=0.0,
            metadata={"short_ma": curr_short, "long_ma": curr_long},
        )
